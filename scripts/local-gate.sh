#!/usr/bin/env bash
# Local Pre-Push Hard Gate (Stage 2 -> Stage 3).
# Run this after `/aicr` and before `git push`. Exits non-zero on any failure.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

TESTS_RAN=0

echo "==> [1/5] Harness integrity check"
python3 harness/checks/check_harness_integrity.py

echo "==> [2/5] Harness sensor self-tests (positive + negative proof)"
python3 harness/checks/selftest.py

echo "==> [3/5] All sensors vs. ratchet baseline (architecture, hygiene, stack, tests, Python, TS)"
python3 harness/checks/ratchet.py --check

echo "==> [4/5] Changed tests to disclose in the PR (reported here, enforced in CI)"
for base in origin/main origin/master; do
  if git rev-parse --verify --quiet "$base" >/dev/null; then
    python3 harness/checks/check_test_changes.py --base "$base" --warn-only \
      || echo "WARN [local-gate]: test-change audit could not run; CI will still enforce it."
    break
  fi
done

echo "==> [5/5] Project lint, typecheck & tests (auto-detected)"
# harness/ ships its own self-tests; keep it out of the project's lint and test runs.
if [ -f pyproject.toml ]; then
  if command -v uv >/dev/null 2>&1; then
    uv run ruff check . --extend-exclude harness
    uv run pytest -q --ignore=harness
  else
    if command -v ruff >/dev/null 2>&1; then
      ruff check . --extend-exclude harness
    fi
    pytest -q --ignore=harness
  fi
  TESTS_RAN=1
fi

for dir in . frontend web obsidian-plugin; do
  if [ -f "$dir/package.json" ]; then
    (cd "$dir" && npm run lint --if-present && npm test --if-present)
    if (cd "$dir" && node -e 'process.exit(JSON.parse(require("fs").readFileSync("package.json", "utf8")).scripts?.test ? 0 : 1)'); then
      TESTS_RAN=1
    fi
  fi
done

echo ""
if [ "$TESTS_RAN" -eq 1 ]; then
  echo "ALL LOCAL GATES PASSED (sensors + project tests). Ready for git push & CI/CD."
else
  echo "WARN [local-gate]: NO PROJECT TESTS RAN (no pyproject.toml, and no package.json with a \`test\` script)."
  echo "Harness sensors passed, but project behavior is UNVERIFIED. Do not report this run as tested."
fi
