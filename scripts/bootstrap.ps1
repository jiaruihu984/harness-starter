#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Install harness-starter non-destructively into an existing repository.
  Existing files are preserved unless -Force is specified.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Target,
    [switch]$Force
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$srcRoot = Split-Path -Parent $PSScriptRoot
$dstRoot = (Resolve-Path $Target).Path

$items = @(
    "AGENTS.md",
    "CLAUDE.md",
    ".cursor/rules/harness.mdc",
    ".harness",
    ".agents/skills",
    ".claude/skills",
    "harness",
    "scripts/local-gate.ps1",
    "scripts/local-gate.sh",
    ".github/CODEOWNERS",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/workflows/ci-gate.yml"
)

$copied = 0
$skipped = 0

function Copy-Safe([string]$rel) {
    $src = Join-Path $srcRoot $rel
    $dst = Join-Path $dstRoot $rel
    if (Test-Path $src -PathType Container) {
        Get-ChildItem -Path $src -Recurse -File | Where-Object {
            $_.FullName -notmatch '(^|[\\/])__pycache__([\\/]|$)' -and $_.Extension -ne '.pyc'
        } | ForEach-Object {
            $subRel = $_.FullName.Substring($srcRoot.Length + 1)
            Copy-Safe $subRel
        }
        return
    }
    if ((Test-Path $dst) -and -not $Force) {
        Write-Host "  [skip] $rel (already exists; pass -Force to overwrite)" -ForegroundColor Yellow
        $script:skipped++
        return
    }
    $parent = Split-Path -Parent $dst
    if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Copy-Item -Path $src -Destination $dst -Force
    Write-Host "  [copy] $rel" -ForegroundColor Green
    $script:copied++
}

Write-Host "Bootstrapping harness into $dstRoot ..." -ForegroundColor Cyan
foreach ($item in $items) { Copy-Safe $item }
Write-Host "`nDone: $copied file(s) copied, $skipped skipped." -ForegroundColor Cyan
Write-Host "Next steps:"
Write-Host "  1. Edit harness/config.json (set your source roots & layer rules)."
Write-Host "  2. Edit .github/CODEOWNERS (assign module owners)."
Write-Host "  3. Run .\scripts\local-gate.ps1 to verify everything is green."
