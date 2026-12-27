#!/usr/bin/env bash
# Local Pre-Push Hard Gate (Stage 2 -> Stage 3).
# Run this after `/aicr` and before `git push`. Exits non-zero on any failure.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "==> [1/5] Harness integrity check"
python3 harness/checks/check_harness_integrity.py

echo "==> [2/5] Harness sensor self-tests"
python3 harness/checks/selftest.py

echo "==> [3/5] Python AST invariant checks"
python3 harness/checks/check_python_invariants.py

echo "==> [4/5] TypeScript/JS structural invariant checks"
node harness/checks/check_ts_invariants.mjs

echo "==> [5/5] Project lint & tests (auto-detected)"
if [ -f pyproject.toml ]; then
  if command -v uv >/dev/null 2>&1; then
    uv run ruff check .
    uv run pytest -q
  else
    pytest -q
  fi
fi

for dir in . frontend web obsidian-plugin; do
  if [ -f "$dir/package.json" ]; then
    (cd "$dir" && npm test --if-present)
  fi
done

echo ""
echo "ALL LOCAL GATES PASSED. Ready for git push & CI/CD."
