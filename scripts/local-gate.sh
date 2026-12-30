#!/usr/bin/env bash
# Local Verification Gate with Fast Inner-Loop (`--fast`) & Full Pre-Push modes.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ "${1:-}" = "--fast" ]; then
  echo "==> [FAST INNER-LOOP GATE]"
  PROD_CHANGED=()
  TEST_CHANGED=()
  while IFS= read -r line; do
    [ ${#line} -lt 4 ] && continue
    rel="${line:3}"
    rel="${rel##* -> }"
    [ -f "$rel" ] || continue
    case "$rel" in
      harness/*|templates/*|configs/*|.harness/*) continue ;;
    esac
    case "$rel" in
      tests/*|*/tests/*|*.test.*|*.spec.*|test_*.py|*/test_*.py) TEST_CHANGED+=("$rel") ;;
      *) PROD_CHANGED+=("$rel") ;;
    esac
  done < <(git status --porcelain 2>/dev/null || true)

  if [ ${#PROD_CHANGED[@]} -eq 0 ] && [ ${#TEST_CHANGED[@]} -eq 0 ]; then
    python3 harness/checks/check_harness_integrity.py
  else
    if [ ${#PROD_CHANGED[@]} -gt 0 ]; then
      echo "Checking ${#PROD_CHANGED[@]} changed prod file(s)..."
      python3 harness/checks/check_architecture.py --roots "${PROD_CHANGED[@]}"
      python3 harness/checks/check_comments_and_hygiene.py --roots "${PROD_CHANGED[@]}"
      python3 harness/checks/check_stack_freshness.py --roots "${PROD_CHANGED[@]}"
      PY_CHANGED=()
      TS_CHANGED=()
      for f in "${PROD_CHANGED[@]}"; do
        case "$f" in
          *.py) PY_CHANGED+=("$f") ;;
          *.ts|*.tsx|*.js|*.jsx|*.mjs|*.cjs) TS_CHANGED+=("$f") ;;
        esac
      done
      [ ${#PY_CHANGED[@]} -gt 0 ] && python3 harness/checks/check_python_invariants.py --roots "${PY_CHANGED[@]}"
      [ ${#TS_CHANGED[@]} -gt 0 ] && node harness/checks/check_ts_invariants.mjs --roots "${TS_CHANGED[@]}"
    fi
    if [ ${#TEST_CHANGED[@]} -gt 0 ]; then
      python3 harness/checks/check_test_integrity.py --roots "${TEST_CHANGED[@]}"
    fi
  fi
  python3 harness/checks/check_diff_discipline.py
  [ -d .harness ] && date -u +"%Y-%m-%dT%H:%M:%SZ" > .harness/.last-gate-ok
  echo ""
  echo "FAST GATE PASSED."
  exit 0
fi

TESTS_RAN=0

echo "==> [1/6] Harness integrity check"
python3 harness/checks/check_harness_integrity.py

echo "==> [2/6] Harness sensor self-tests (positive + negative proof)"
python3 harness/checks/selftest.py

echo "==> [3/6] All sensors vs. ratchet baseline (architecture, hygiene, stack, tests, Python, TS)"
python3 harness/checks/ratchet.py --check

echo "==> [4/6] Diff discipline & local Test-Diff Audit (prod-needs-test, assertion weakening, narrow PR)"
python3 harness/checks/check_diff_discipline.py

echo "==> [5/6] Changed tests to disclose in the PR (reported here, enforced in CI)"
for base in origin/main origin/master; do
  if git rev-parse --verify --quiet "$base" >/dev/null; then
    python3 harness/checks/check_test_changes.py --base "$base" --warn-only \
      || echo "WARN [local-gate]: test-change audit could not run; CI will still enforce it."
    break
  fi
done

echo "==> [6/6] Project lint, typecheck & tests (auto-detected)"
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

[ -d .harness ] && date -u +"%Y-%m-%dT%H:%M:%SZ" > .harness/.last-gate-ok
echo ""
if [ "$TESTS_RAN" -eq 1 ]; then
  echo "ALL LOCAL GATES PASSED (sensors + project tests). Ready for git push & CI/CD."
else
  echo "WARN [local-gate]: NO PROJECT TESTS RAN (no pyproject.toml, and no package.json with a \`test\` script)."
  echo "Harness sensors passed, but project behavior is UNVERIFIED. Do not report this run as tested."
fi
