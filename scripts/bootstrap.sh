#!/usr/bin/env bash
# Install harness-starter non-destructively into an existing or new repository.
# Usage: ./scripts/bootstrap.sh <target-dir> [--scaffold python|ts|fullstack] [--upgrade|--force]
# --upgrade replaces the harness's own code and keeps your settings, map, memory and rules. Commit first.
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <target-dir> [--scaffold python|ts|fullstack] [--upgrade|--force]" >&2
  exit 2
fi

SRC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="$1"
shift
mkdir -p "$TARGET_DIR"
DST_ROOT="$(cd "$TARGET_DIR" && pwd)"

FORCE=0
UPGRADE=0
OUTDATED=0
SCAFFOLD="none"
while [ $# -gt 0 ]; do
  case "$1" in
    --force) FORCE=1; shift ;;
    --upgrade) UPGRADE=1; shift ;;
    --scaffold) SCAFFOLD="${2:-none}"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

ITEMS=(
  ".gitignore"
  "AGENTS.md"
  "CLAUDE.md"
  ".cursor/rules/harness.mdc"
  ".githooks"
  ".harness"
  ".agents/skills"
  ".claude/skills"
  ".claude/settings.json"
  "configs"
  "harness"
  "scripts/local-gate.ps1"
  "scripts/local-gate.sh"
  "scripts/worktree.ps1"
  "scripts/worktree.sh"
  ".github/CODEOWNERS"
  ".github/PULL_REQUEST_TEMPLATE.md"
  ".github/workflows/ci-gate.yml"
  ".github/workflows/live-verify.yml"
  ".github/workflows/pr-evidence.yml"
)

COPIED=0
SKIPPED=0

# Code the harness owns, as opposed to settings and knowledge that belong to the project.
is_machinery() {
  case "$1" in
    harness/config.json) return 1 ;;
    harness/*|.githooks/*|scripts/*|.agents/skills/*|.claude/skills/*|.github/workflows/*|.harness/playbooks/*|.harness/templates/*) return 0 ;;
    *) return 1 ;;
  esac
}

copy_file() {
  local src="$1"
  local dst_rel="$2"
  local dst="$DST_ROOT/$dst_rel"
  if [ -e "$dst" ] && [ "$FORCE" -ne 1 ] && ! { [ "$UPGRADE" -eq 1 ] && is_machinery "$dst_rel"; }; then
    if is_machinery "$dst_rel" && ! cmp -s "$src" "$dst"; then OUTDATED=$((OUTDATED + 1)); fi
    echo "  [skip] $dst_rel (already exists; pass --force to overwrite)"
    SKIPPED=$((SKIPPED + 1))
    return
  fi
  mkdir -p "$(dirname "$dst")"
  cp "$src" "$dst"
  echo "  [copy] $dst_rel"
  COPIED=$((COPIED + 1))
}

copy_tree() {
  local src_base="$1"
  local dst_prefix="$2"
  # This repository's own proof, plans and verdicts say nothing about the project.
  while IFS= read -r -d '' file; do
    local sub_rel="${file#"$src_base/"}"
    local dst_rel="$sub_rel"
    if [ -n "$dst_prefix" ]; then
      dst_rel="$dst_prefix/$sub_rel"
    fi
    copy_file "$file" "$dst_rel"
  done < <(find "$src_base" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -path '*/.harness/evidence/*' ! -path '*/.harness/tasks/*' ! -path '*/.harness/verdicts/*' -print0 | sort -z)
}

echo "Bootstrapping harness into $DST_ROOT (scaffold=$SCAFFOLD) ..."
for item in "${ITEMS[@]}"; do
  if [ -d "$SRC_ROOT/$item" ]; then
    copy_tree "$SRC_ROOT/$item" "$item"
  elif [ -f "$SRC_ROOT/$item" ]; then
    copy_file "$SRC_ROOT/$item" "$item"
  fi
done

if [ "$SCAFFOLD" = "python" ] || [ "$SCAFFOLD" = "fullstack" ]; then
  copy_tree "$SRC_ROOT/templates/python-skeleton" ""
  copy_file "$SRC_ROOT/configs/ruff.toml" "ruff.toml"
  copy_file "$SRC_ROOT/configs/pyrightconfig.json" "pyrightconfig.json"
fi
if [ "$SCAFFOLD" = "ts" ] || [ "$SCAFFOLD" = "fullstack" ]; then
  copy_tree "$SRC_ROOT/templates/ts-skeleton" "web"
  copy_file "$SRC_ROOT/configs/eslint.config.mjs" "web/eslint.config.mjs"
  copy_file "$SRC_ROOT/configs/tsconfig.strict.json" "web/tsconfig.json"
fi

chmod +x "$DST_ROOT/scripts/local-gate.sh" "$DST_ROOT/scripts/worktree.sh" "$DST_ROOT/.githooks/pre-commit" "$DST_ROOT/.githooks/pre-push" 2>/dev/null || true

if [ -d "$DST_ROOT/.git" ]; then
  git -C "$DST_ROOT" config core.hooksPath .githooks
  echo "  [hook] Activated git core.hooksPath = .githooks"
fi

if [ "$UPGRADE" -eq 1 ]; then
  PY=python3
  command -v python3 >/dev/null 2>&1 || PY=python
  "$PY" "$SRC_ROOT/harness/checks/merge_hooks.py" --project "$DST_ROOT"
fi

if ! grep -q "danger_guard.mjs" "$DST_ROOT/.claude/settings.json" || ! grep -q "stop_gate_hook.py" "$DST_ROOT/.claude/settings.json"; then
  echo "  [ACTION] .claude/settings.json already existed, so the live hooks (dangerous-command guard, edit check, stop gate) are NOT all active."
  echo "           Run: python3 \"$SRC_ROOT/harness/checks/merge_hooks.py\" --project \"$DST_ROOT\" (keeps what is already there), then start a new session."
fi

if [ "$OUTDATED" -gt 0 ]; then
  echo "  [ACTION] $OUTDATED harness file(s) differ from this version and were kept, so the OLD gates are still active."
  echo "           Commit your work, then run this again with --upgrade."
fi
if [ "$UPGRADE" -eq 1 ]; then
  echo "  [ACTION] Settings were kept. Merge what is new in $SRC_ROOT/harness/config.json (scanned roots, live_verify, allowed_paths)"
  echo "           and in AGENTS.md and CLAUDE.md, then accept old violations once: python3 harness/checks/ratchet.py --record --allow-increase"
fi

echo ""
echo "Done: $COPIED file(s) copied, $SKIPPED skipped."
echo "Next steps:"
echo "  1. Edit harness/config.json (set your source roots & layer rules)."
echo "  2. Edit .github/CODEOWNERS (assign module owners)."
echo "  3. TS scaffold only: (cd web && npm install)."
echo "  4. Existing codebase only: python3 harness/checks/ratchet.py --record --allow-increase (accept current debt once)."
echo "  5. Run /create-verification-skill so the gate can launch the app (product code cannot be pushed without it)."
echo "  6. Run ./scripts/local-gate.sh to verify everything is green."
echo "  7. Run /new-project on Day 1 to add stack-specific lints and generate verify-<app>."
