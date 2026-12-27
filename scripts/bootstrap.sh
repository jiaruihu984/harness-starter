#!/usr/bin/env bash
# Install harness-starter non-destructively into an existing repository.
# Usage: ./scripts/bootstrap.sh <target-dir> [--force]
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <target-dir> [--force]" >&2
  exit 2
fi

SRC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DST_ROOT="$(cd "$1" && pwd)"
FORCE=0
if [ "${2:-}" = "--force" ]; then
  FORCE=1
fi

ITEMS=(
  "AGENTS.md"
  "CLAUDE.md"
  ".cursor/rules/harness.mdc"
  ".harness"
  ".agents/skills"
  ".claude/skills"
  "harness"
  "scripts/local-gate.ps1"
  "scripts/local-gate.sh"
  ".github/CODEOWNERS"
  ".github/PULL_REQUEST_TEMPLATE.md"
  ".github/workflows/ci-gate.yml"
)

COPIED=0
SKIPPED=0

copy_file() {
  local rel="$1"
  local src="$SRC_ROOT/$rel"
  local dst="$DST_ROOT/$rel"
  if [ -e "$dst" ] && [ "$FORCE" -ne 1 ]; then
    echo "  [skip] $rel (already exists; pass --force to overwrite)"
    SKIPPED=$((SKIPPED + 1))
    return
  fi
  mkdir -p "$(dirname "$dst")"
  cp "$src" "$dst"
  echo "  [copy] $rel"
  COPIED=$((COPIED + 1))
}

echo "Bootstrapping harness into $DST_ROOT ..."
for item in "${ITEMS[@]}"; do
  if [ -d "$SRC_ROOT/$item" ]; then
    while IFS= read -r -d '' file; do
      rel="${file#"$SRC_ROOT/"}"
      copy_file "$rel"
    done < <(find "$SRC_ROOT/$item" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' -print0 | sort -z)
  elif [ -f "$SRC_ROOT/$item" ]; then
    copy_file "$item"
  fi
done

chmod +x "$DST_ROOT/scripts/local-gate.sh" 2>/dev/null || true
echo ""
echo "Done: $COPIED file(s) copied, $SKIPPED skipped."
echo "Next steps:"
echo "  1. Edit harness/config.json (set your source roots & layer rules)."
echo "  2. Edit .github/CODEOWNERS (assign module owners)."
echo "  3. Run ./scripts/local-gate.sh to verify everything is green."
