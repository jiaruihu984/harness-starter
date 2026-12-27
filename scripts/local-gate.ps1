#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Local Pre-Push Hard Gate (Stage 2 -> Stage 3).
  Run this after `/aicr` and before `git push`. Exits non-zero on any invariant, path-isolation, hygiene, or test failure.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    Write-Host "==> [1/9] Harness integrity check" -ForegroundColor Cyan
    python harness/checks/check_harness_integrity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [2/9] Harness sensor self-tests (positive + negative proof)" -ForegroundColor Cyan
    python harness/checks/selftest.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [3/9] Path-based architecture & boundary isolation" -ForegroundColor Cyan
    python harness/checks/check_architecture.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [4/9] Comments, suppressions, hardcoded paths & expiry hygiene" -ForegroundColor Cyan
    python harness/checks/check_comments_and_hygiene.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [5/9] Stack freshness (obsolete deps & legacy configs)" -ForegroundColor Cyan
    python harness/checks/check_stack_freshness.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [6/9] Test integrity (anti-skip / anti-tautology)" -ForegroundColor Cyan
    python harness/checks/check_test_integrity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [7/9] Python AST invariant checks" -ForegroundColor Cyan
    python harness/checks/check_python_invariants.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [8/9] TypeScript/JS structural invariant checks" -ForegroundColor Cyan
    node harness/checks/check_ts_invariants.mjs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [9/9] Project lint, typecheck & tests (auto-detected)" -ForegroundColor Cyan
    if (Test-Path "pyproject.toml") {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            uv run ruff check .
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            uv run pytest -q
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } else {
            if (Get-Command ruff -ErrorAction SilentlyContinue) {
                ruff check .
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            }
            pytest -q
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
    }
    foreach ($dir in @(".", "frontend", "web", "obsidian-plugin")) {
        $pkg = Join-Path $dir "package.json"
        if (Test-Path $pkg) {
            Push-Location $dir
            try {
                npm run lint --if-present
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                npm test --if-present
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            } finally { Pop-Location }
        }
    }

    Write-Host "`nALL LOCAL GATES PASSED. Ready for git push & CI/CD." -ForegroundColor Green
} finally {
    Pop-Location
}
