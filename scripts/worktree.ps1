#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Clean Git Worktree Lifecycle Manager (Windows PowerShell 5.1 compatible).
  Solves two real multi-agent pain points:
    1. Worktrees missing untracked dependencies (`node_modules`, `.claude/settings.json`) causing false test failures.
    2. Zombie worktrees piling up and staying locked by background processes.

.EXAMPLE
  .\scripts\worktree.ps1 -Action new -Name fix-html-sanitizer -Base main
  .\scripts\worktree.ps1 -Action audit
  .\scripts\worktree.ps1 -Action cleanup
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("new", "audit", "cleanup")]
    [string]$Action,
    [string]$Name = "",
    [string]$Base = "HEAD",
    [string]$Dir = ".worktrees"
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (git rev-parse --show-toplevel).Trim()
if (-not $repoRoot) { throw "Not inside a git repository." }
$wtRoot = Join-Path $repoRoot $Dir

function Get-WorktreeList {
    $lines = git -C $repoRoot worktree list --porcelain
    $items = @()
    $cur = @{}
    foreach ($line in $lines) {
        if ([string]::IsNullOrWhiteSpace($line)) {
            if ($cur.Count -gt 0) { $items += [pscustomobject]$cur; $cur = @{} }
            continue
        }
        $parts = $line -split ' ', 2
        $cur[$parts[0]] = if ($parts.Count -gt 1) { $parts[1] } else { $true }
    }
    if ($cur.Count -gt 0) { $items += [pscustomobject]$cur }
    return $items
}

function Link-NodeModules([string]$srcDir, [string]$dstDir) {
    foreach ($sub in @(".", "web", "frontend", "obsidian-plugin")) {
        $srcNm = Join-Path (Join-Path $srcDir $sub) "node_modules"
        $dstParent = Join-Path $dstDir $sub
        $dstNm = Join-Path $dstParent "node_modules"
        if ((Test-Path $srcNm) -and (Test-Path $dstParent) -and -not (Test-Path $dstNm)) {
            New-Item -ItemType Junction -Path $dstNm -Target $srcNm | Out-Null
            Write-Host "  [link] $sub/node_modules -> main worktree junction" -ForegroundColor Cyan
        }
    }
}

if ($Action -eq "new") {
    if (-not $Name) { throw "Specify -Name <worktree-name>." }
    if (-not (Test-Path $wtRoot)) { New-Item -ItemType Directory -Force -Path $wtRoot | Out-Null }
    $wtPath = Join-Path $wtRoot $Name
    $branch = "wt/$Name"
    git -C $repoRoot worktree add -b $branch $wtPath $Base
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    # Copy untracked .claude/settings.json if present only in main working tree
    $srcClaude = Join-Path $repoRoot ".claude\settings.json"
    $dstClaude = Join-Path $wtPath ".claude\settings.json"
    if ((Test-Path $srcClaude) -and -not (Test-Path $dstClaude)) {
        $p = Split-Path -Parent $dstClaude
        if (-not (Test-Path $p)) { New-Item -ItemType Directory -Force -Path $p | Out-Null }
        Copy-Item -Force $srcClaude $dstClaude
        Write-Host "  [copy] .claude/settings.json into worktree" -ForegroundColor Green
    }

    Link-NodeModules $repoRoot $wtPath
    if (Test-Path (Join-Path $wtPath ".githooks")) {
        git -C $wtPath config core.hooksPath .githooks
    }
    Write-Host "OK [worktree]: created $wtPath on branch $branch" -ForegroundColor Green
    exit 0
}

$wts = @(Get-WorktreeList)
$mainNorm = [System.IO.Path]::GetFullPath($repoRoot).ToLowerInvariant()
$safeToPrune = @()

Write-Host "Worktree Audit ($repoRoot):" -ForegroundColor Cyan
foreach ($wt in $wts) {
    $p = $wt.worktree
    $norm = [System.IO.Path]::GetFullPath($p).ToLowerInvariant()
    if ($norm -eq $mainNorm) {
        Write-Host "  [MAIN]    $p" -ForegroundColor Gray
        continue
    }
    if (-not (Test-Path $p)) {
        Write-Host "  [MISSING] $p (will be pruned)" -ForegroundColor Yellow
        $safeToPrune += $p
        continue
    }
    $dirty = git -C $p status --porcelain 2>$null
    $br = if ($wt.PSObject.Properties['branch']) { ($wt.branch -replace '^refs/heads/', '') } else { "(detached)" }
    $merged = $false
    if ($br -ne "(detached)") {
        $mList = git -C $repoRoot branch --merged HEAD 2>$null | ForEach-Object { $_.Trim().TrimStart('*', '+').Trim() }
        if ($mList -contains $br) { $merged = $true }
    }
    if ($dirty) {
        Write-Host "  [DIRTY]   $p ($br) — uncommitted changes; HOLD for human" -ForegroundColor Red
    } elseif ($merged -or $br -eq "(detached)") {
        Write-Host "  [SAFE]    $p ($br) — clean & merged" -ForegroundColor Green
        $safeToPrune += $p
    } else {
        Write-Host "  [OPEN]    $p ($br) — clean but unmerged; HOLD" -ForegroundColor Yellow
    }
}

# Detect orphaned folders under .worktrees not tracked by git worktree list
if (Test-Path $wtRoot) {
    $known = @($wts | ForEach-Object { [System.IO.Path]::GetFullPath($_.worktree).ToLowerInvariant() })
    Get-ChildItem -Path $wtRoot -Directory | ForEach-Object {
        $cand = [System.IO.Path]::GetFullPath($_.FullName).ToLowerInvariant()
        if ($known -notcontains $cand) {
            Write-Host "  [ORPHAN]  $($_.FullName) — not registered in git; safe to inspect/delete" -ForegroundColor Magenta
        }
    }
}

if ($Action -eq "cleanup") {
    foreach ($target in $safeToPrune) {
        Write-Host "Removing safe worktree: $target ..." -ForegroundColor Cyan
        if (Test-Path $target) {
            # Remove junction links first so git worktree remove doesn't traverse into main node_modules
            foreach ($sub in @(".", "web", "frontend", "obsidian-plugin")) {
                $nm = Join-Path (Join-Path $target $sub) "node_modules"
                if (Test-Path $nm) {
                    $item = Get-Item $nm -Force
                    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                        cmd /c rmdir "$nm" 2>$null | Out-Null
                    }
                }
            }
            git -C $repoRoot worktree remove $target
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [LOCKED] Could not remove $target (held open by a terminal, watcher, or IDE). Close processes using it and retry." -ForegroundColor Red
            }
        }
    }
    git -C $repoRoot worktree prune
    Write-Host "OK [worktree]: cleanup & prune complete." -ForegroundColor Green
}
