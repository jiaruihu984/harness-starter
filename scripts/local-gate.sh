#!/usr/bin/env bash
# Local Pre-Push Hard Gate (Stage 2 -> Stage 3).
# Run this after `/aicr` and before `git push`. Exits non-zero on any failure.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "==> [1/9] Harness integrity check"
python3 harness/checks/check_harness_integrity.py

echo "==> [2/9] Harness sensor self-tests (positive + negative proof)"
python3 harness/checks/selftest.py

echo "==> [3/9] Path-based architecture & boundary isolation"
python3 harness/checks/check_architecture.py

echo "==> [4/9] Comments, suppressions, hardcoded paths & expiry hygiene"
python3 harness/checks/check_comments_and_hygiene.py

echo "==> [5/9] Stack freshness (obsolete deps & legacy configs)"
python3 harness/checks/check_stack_freshness.py

echo "==> [6/9] Test integrity (anti-skip / anti-tautology)"
python3 harness/checks/check_test_integrity.py

echo "==> [7/9] Python AST invariant checks"
python3 harness/checks/check_python_invariants.py

echo "==> [8/9] TypeScript/JS structural invariant checks"
node harness/checks/check_ts_invariants.mjs

echo "==> [9/9] Project lint, typecheck & tests (auto-detected)"
if [ -f pyproject.toml ]; then
  if command -v uv >/dev/null 2>&1; then
    uv run ruff check .
    uv run pytest -q
  else
    if command -v ruff >/dev/null 2>&1; then
      ruff check .
    fi
    pytest -q
  fi
fi

for dir in . frontend web obsidian-plugin; do
  if [ -f "$dir/package.json" ]; then
    (cd "$dir" && npm run lint --if-present && npm test --if-present)
  fi
done

echo ""
echo "ALL LOCAL GATES PASSED. Ready for git push & CI/CD."
