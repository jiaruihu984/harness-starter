#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Install harness-starter non-destructively into an existing or new repository.
  Existing files are preserved unless -Force is specified.
  -Upgrade replaces the harness's own code and keeps your settings, map, memory and rules. Commit first.
  Optional -Scaffold python|ts|fullstack materializes self-explaining directory skeletons + strict lint configs.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Target,
    [ValidateSet("none", "python", "ts", "fullstack")]
    [string]$Scaffold = "none",
    [switch]$Upgrade,
    [switch]$Force
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$srcRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path $Target)) { New-Item -ItemType Directory -Force -Path $Target | Out-Null }
$dstRoot = (Resolve-Path $Target).Path

$items = @(
    ".gitignore",
    "AGENTS.md",
    "CLAUDE.md",
    ".cursor/rules/harness.mdc",
    ".githooks",
    ".harness",
    ".agents/skills",
    ".claude/skills",
    ".claude/settings.json",
    "configs",
    "harness",
    "scripts/local-gate.ps1",
    "scripts/local-gate.sh",
    "scripts/worktree.ps1",
    "scripts/worktree.sh",
    ".github/CODEOWNERS",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/workflows/ci-gate.yml",
    ".github/workflows/live-verify.yml",
    ".github/workflows/pr-evidence.yml"
)

$copied = 0
$skipped = 0
$outdated = 0

# Code the harness owns, as opposed to settings and knowledge that belong to the project.
function Test-Machinery([string]$rel) {
    $path = $rel -replace '\\', '/'
    return ($path -ne 'harness/config.json') -and
        ($path -match '^(harness|\.githooks|scripts|\.agents/skills|\.claude/skills|\.github/workflows|\.harness/playbooks|\.harness/templates)/')
}

function Copy-FileSafe([string]$srcFile, [string]$dstRel) {
    $dst = Join-Path $dstRoot $dstRel
    if ((Test-Path $dst) -and -not $Force -and -not ($Upgrade -and (Test-Machinery $dstRel))) {
        if ((Test-Machinery $dstRel) -and (Get-FileHash $srcFile).Hash -ne (Get-FileHash $dst).Hash) { $script:outdated++ }
        Write-Host "  [skip] $dstRel (already exists; pass -Force to overwrite)" -ForegroundColor Yellow
        $script:skipped++
        return
    }
    $parent = Split-Path -Parent $dst
    if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Copy-Item -Path $srcFile -Destination $dst -Force
    Write-Host "  [copy] $dstRel" -ForegroundColor Green
    $script:copied++
}

function Copy-TreeSafe([string]$srcBase, [string]$dstPrefix = "") {
    if (Test-Path $srcBase -PathType Container) {
        Get-ChildItem -Path $srcBase -Recurse -File | Where-Object {
            $_.FullName -notmatch '(^|[\\/])__pycache__([\\/]|$)' -and
            $_.Extension -ne '.pyc' -and
            # This repository's own proof, plans and verdicts say nothing about the project.
            $_.FullName -notmatch '[\\/]\.harness[\\/](evidence|tasks|verdicts)[\\/]'
        } | ForEach-Object {
            $subRel = $_.FullName.Substring($srcBase.Length + 1)
            $dstRel = if ($dstPrefix) { Join-Path $dstPrefix $subRel } else { $subRel }
            Copy-FileSafe $_.FullName $dstRel
        }
    } elseif (Test-Path $srcBase -PathType Leaf) {
        Copy-FileSafe $srcBase $dstPrefix
    }
}

Write-Host "Bootstrapping harness into $dstRoot (scaffold=$Scaffold) ..." -ForegroundColor Cyan
foreach ($item in $items) {
    $fullSrc = Join-Path $srcRoot $item
    if (Test-Path $fullSrc -PathType Container) {
        Copy-TreeSafe $fullSrc $item
    } elseif (Test-Path $fullSrc -PathType Leaf) {
        Copy-FileSafe $fullSrc $item
    }
}

if ($Scaffold -eq "python" -or $Scaffold -eq "fullstack") {
    Copy-TreeSafe (Join-Path $srcRoot "templates/python-skeleton") ""
    Copy-FileSafe (Join-Path $srcRoot "configs/ruff.toml") "ruff.toml"
    Copy-FileSafe (Join-Path $srcRoot "configs/pyrightconfig.json") "pyrightconfig.json"
}
if ($Scaffold -eq "ts" -or $Scaffold -eq "fullstack") {
    $tsDest = if ($Scaffold -eq "fullstack") { "web" } else { "web" }
    Copy-TreeSafe (Join-Path $srcRoot "templates/ts-skeleton") $tsDest
    Copy-FileSafe (Join-Path $srcRoot "configs/eslint.config.mjs") (Join-Path $tsDest "eslint.config.mjs")
    Copy-FileSafe (Join-Path $srcRoot "configs/tsconfig.strict.json") (Join-Path $tsDest "tsconfig.json")
}

# Activate physical git hooks automatically when inside a git repo
if (Test-Path (Join-Path $dstRoot ".git")) {
    git -C $dstRoot config core.hooksPath .githooks
    Write-Host "  [hook] Activated git core.hooksPath = .githooks" -ForegroundColor Cyan
}

if ($Upgrade) {
    python (Join-Path $srcRoot "harness/checks/merge_hooks.py") --project $dstRoot
}

$settingsText = Get-Content -Raw (Join-Path $dstRoot ".claude/settings.json")
if (-not ($settingsText.Contains("danger_guard.mjs") -and $settingsText.Contains("stop_gate_hook.py"))) {
    Write-Host "  [ACTION] .claude/settings.json already existed, so the live hooks (dangerous-command guard, edit check, stop gate) are NOT all active." -ForegroundColor Yellow
    Write-Host "           Run: python `"$srcRoot/harness/checks/merge_hooks.py`" --project `"$dstRoot`" (keeps what is already there), then start a new session." -ForegroundColor Yellow
}

if ($outdated -gt 0) {
    Write-Host "  [ACTION] $outdated harness file(s) differ from this version and were kept, so the OLD gates are still active." -ForegroundColor Yellow
    Write-Host "           Commit your work, then run this again with -Upgrade." -ForegroundColor Yellow
}
if ($Upgrade) {
    Write-Host "  [ACTION] Settings were kept. Merge what is new in $srcRoot/harness/config.json (scanned roots, live_verify, allowed_paths)" -ForegroundColor Yellow
    Write-Host "           and in AGENTS.md and CLAUDE.md, then accept old violations once: python harness/checks/ratchet.py --record --allow-increase" -ForegroundColor Yellow
}

Write-Host "`nDone: $copied file(s) copied, $skipped skipped." -ForegroundColor Cyan
Write-Host "Next steps:"
Write-Host "  1. Edit harness/config.json (set your source roots & layer rules)."
Write-Host "  2. Edit .github/CODEOWNERS (assign module owners)."
Write-Host "  3. TS scaffold only: cd web; npm install."
Write-Host "  4. Existing codebase only: python harness/checks/ratchet.py --record --allow-increase (accept current debt once)."
Write-Host "  5. Run /create-verification-skill so the gate can launch the app (product code cannot be pushed without it)."
Write-Host "  6. Run .\scripts\local-gate.ps1 to verify everything is green."
Write-Host "  7. Run /new-project on Day 1 to add stack-specific lints and generate verify-<app>."
