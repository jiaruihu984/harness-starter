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
    $testsRan = $false

    Write-Host "==> [1/5] Harness integrity check" -ForegroundColor Cyan
    python harness/checks/check_harness_integrity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [2/5] Harness sensor self-tests (positive + negative proof)" -ForegroundColor Cyan
    python harness/checks/selftest.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [3/5] All sensors vs. ratchet baseline (architecture, hygiene, stack, tests, Python, TS)" -ForegroundColor Cyan
    python harness/checks/ratchet.py --check
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [4/5] Changed tests to disclose in the PR (reported here, enforced in CI)" -ForegroundColor Cyan
    foreach ($base in @("origin/main", "origin/master")) {
        git rev-parse --verify --quiet $base | Out-Null
        if ($LASTEXITCODE -eq 0) {
            python harness/checks/check_test_changes.py --base $base --warn-only
            if ($LASTEXITCODE -ne 0) { Write-Host "WARN [local-gate]: test-change audit could not run; CI will still enforce it." -ForegroundColor Yellow }
            break
        }
    }

    Write-Host "==> [5/5] Project lint, typecheck & tests (auto-detected)" -ForegroundColor Cyan
    # harness/ ships its own self-tests; keep it out of the project's lint and test runs.
    if (Test-Path "pyproject.toml") {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            uv run ruff check . --extend-exclude harness
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            uv run pytest -q --ignore=harness
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } else {
            if (Get-Command ruff -ErrorAction SilentlyContinue) {
                ruff check . --extend-exclude harness
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            }
            pytest -q --ignore=harness
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
        $testsRan = $true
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
                node -e "process.exit(JSON.parse(require('fs').readFileSync('package.json', 'utf8')).scripts?.test ? 0 : 1)"
                if ($LASTEXITCODE -eq 0) { $testsRan = $true }
            } finally { Pop-Location }
        }
    }

    if ($testsRan) {
        Write-Host "`nALL LOCAL GATES PASSED (sensors + project tests). Ready for git push & CI/CD." -ForegroundColor Green
    } else {
        Write-Host "`nWARN [local-gate]: NO PROJECT TESTS RAN (no pyproject.toml, and no package.json with a 'test' script)." -ForegroundColor Yellow
        Write-Host "Harness sensors passed, but project behavior is UNVERIFIED. Do not report this run as tested." -ForegroundColor Yellow
    }
    exit 0
} finally {
    Pop-Location
}
