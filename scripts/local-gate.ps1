#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Local Pre-Push Hard Gate (Stage 2 -> Stage 3).
  Run this after `/aicr` and before `git push`. Exits non-zero on any invariant or test failure.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    Write-Host "==> [1/5] Harness integrity check" -ForegroundColor Cyan
    python harness/checks/check_harness_integrity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [2/5] Harness sensor self-tests" -ForegroundColor Cyan
    python harness/checks/selftest.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [3/5] Python AST invariant checks" -ForegroundColor Cyan
    python harness/checks/check_python_invariants.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [4/5] TypeScript/JS structural invariant checks" -ForegroundColor Cyan
    node harness/checks/check_ts_invariants.mjs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [5/5] Project lint & tests (auto-detected)" -ForegroundColor Cyan
    if (Test-Path "pyproject.toml") {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            uv run ruff check .
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            uv run pytest -q
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } else {
            pytest -q
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
    }
    foreach ($dir in @(".", "frontend", "web", "obsidian-plugin")) {
        $pkg = Join-Path $dir "package.json"
        if (Test-Path $pkg) {
            Push-Location $dir
            try {
                npm test --if-present
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            } finally { Pop-Location }
        }
    }

    Write-Host "`nALL LOCAL GATES PASSED. Ready for git push & CI/CD." -ForegroundColor Green
} finally {
    Pop-Location
}
