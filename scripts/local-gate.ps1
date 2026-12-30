#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Local Verification Gate with Fast Inner-Loop (`-Fast`) & Full Pre-Push modes.
  -Fast: <10s checks scoped to changed files + diff-discipline (run after every edit slice).
  Default: full pre-push gate (integrity, selftests, ratchet, diff-discipline, test-change disclosure, project tests).
#>
param(
    [switch]$Fast
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    if ($Fast) {
        Write-Host "==> [FAST INNER-LOOP GATE]" -ForegroundColor Cyan
        $changed = @(git status --porcelain 2>$null | ForEach-Object {
            if ($_.Length -ge 4) { $_.Substring(3).Trim().Split(" -> ")[-1].Replace('\', '/') }
        } | Where-Object { $_ -and (Test-Path $_ -PathType Leaf) })

        $prodChanged = @($changed | Where-Object {
            $_ -notmatch '^(harness|templates|configs|\.harness)/' -and
            $_ -notmatch '(^|/)tests/' -and
            $_ -notmatch '\.(test|spec)\.' -and
            $_ -notmatch '(^|/)test_[^/]+\.py$'
        })
        $testChanged = @($changed | Where-Object {
            $_ -notmatch '^(harness|templates)/' -and
            ($_ -match '(^|/)tests/' -or $_ -match '\.(test|spec)\.' -or $_ -match '(^|/)test_[^/]+\.py$')
        })

        if ($prodChanged.Count -eq 0 -and $testChanged.Count -eq 0) {
            python harness/checks/check_harness_integrity.py
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } else {
            if ($prodChanged.Count -gt 0) {
                Write-Host "Checking $($prodChanged.Count) changed prod file(s)..." -ForegroundColor Cyan
                python harness/checks/check_architecture.py --roots @prodChanged
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                python harness/checks/check_comments_and_hygiene.py --roots @prodChanged
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                python harness/checks/check_stack_freshness.py --roots @prodChanged
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                $pyChanged = @($prodChanged | Where-Object { $_ -like "*.py" })
                if ($pyChanged.Count -gt 0) {
                    python harness/checks/check_python_invariants.py --roots @pyChanged
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                }
                $tsChanged = @($prodChanged | Where-Object { $_ -match '\.(ts|tsx|js|jsx|mjs|cjs)$' })
                if ($tsChanged.Count -gt 0) {
                    node harness/checks/check_ts_invariants.mjs --roots @tsChanged
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                }
            }
            if ($testChanged.Count -gt 0) {
                python harness/checks/check_test_integrity.py --roots @testChanged
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            }
        }
        python harness/checks/check_diff_discipline.py
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        if (Test-Path ".harness") { Set-Content -Path ".harness/.last-gate-ok" -Value (Get-Date -Format "o") }
        Write-Host "`nFAST GATE PASSED." -ForegroundColor Green
        exit 0
    }

    $testsRan = $false

    Write-Host "==> [1/6] Harness integrity check" -ForegroundColor Cyan
    python harness/checks/check_harness_integrity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [2/6] Harness sensor self-tests (positive + negative proof)" -ForegroundColor Cyan
    python harness/checks/selftest.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [3/6] All sensors vs. ratchet baseline (architecture, hygiene, stack, tests, Python, TS)" -ForegroundColor Cyan
    python harness/checks/ratchet.py --check
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [4/6] Diff discipline & local Test-Diff Audit (prod-needs-test, assertion weakening, narrow PR)" -ForegroundColor Cyan
    python harness/checks/check_diff_discipline.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "==> [5/6] Changed tests to disclose in the PR (reported here, enforced in CI)" -ForegroundColor Cyan
    foreach ($base in @("origin/main", "origin/master")) {
        git rev-parse --verify --quiet $base | Out-Null
        if ($LASTEXITCODE -eq 0) {
            python harness/checks/check_test_changes.py --base $base --warn-only
            if ($LASTEXITCODE -ne 0) { Write-Host "WARN [local-gate]: test-change audit could not run; CI will still enforce it." -ForegroundColor Yellow }
            break
        }
    }

    Write-Host "==> [6/6] Project lint, typecheck & tests (auto-detected)" -ForegroundColor Cyan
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

    if (Test-Path ".harness") { Set-Content -Path ".harness/.last-gate-ok" -Value (Get-Date -Format "o") }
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
