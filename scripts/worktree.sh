#!/usr/bin/env bash
# Clean Git Worktree Lifecycle Manager (macOS / Linux)
# Usage:
#   ./scripts/worktree.sh new <name> [base]
#   ./scripts/worktree.sh audit
#   ./scripts/worktree.sh cleanup
set -euo pipefail

ACTION="${1:-}"
if [ -z "$ACTION" ]; then
  echo "Usage: $0 <new|audit|cleanup> [name] [base]" >&2
  exit 2
fi

REPO_ROOT="$(git rev-parse --show-toplevel)"
WT_ROOT="$REPO_ROOT/.worktrees"

case "$ACTION" in
  new)
    NAME="${2:-}"
    BASE="${3:-HEAD}"
    if [ -z "$NAME" ]; then
      echo "Usage: $0 new <name> [base]" >&2
      exit 2
    fi
    mkdir -p "$WT_ROOT"
    WT_PATH="$WT_ROOT/$NAME"
    BRANCH="wt/$NAME"
    git -C "$REPO_ROOT" worktree add -b "$BRANCH" "$WT_PATH" "$BASE"
    if [ -f "$REPO_ROOT/.claude/settings.json" ] && [ ! -f "$WT_PATH/.claude/settings.json" ]; then
      mkdir -p "$WT_PATH/.claude"
      cp "$REPO_ROOT/.claude/settings.json" "$WT_PATH/.claude/settings.json"
      echo "  [copy] .claude/settings.json into worktree"
    fi
    for sub in . web frontend obsidian-plugin; do
      if [ -d "$REPO_ROOT/$sub/node_modules" ] && [ -d "$WT_PATH/$sub" ] && [ ! -e "$WT_PATH/$sub/node_modules" ]; then
        ln -s "$REPO_ROOT/$sub/node_modules" "$WT_PATH/$sub/node_modules"
        echo "  [link] $sub/node_modules -> main worktree symlink"
      fi
    done
    if [ -d "$WT_PATH/.githooks" ]; then
      git -C "$WT_PATH" config core.hooksPath .githooks
    fi
    echo "OK [worktree]: created $WT_PATH on branch $BRANCH"
    ;;
  audit|cleanup)
    echo "Worktree Audit ($REPO_ROOT):"
    SAFE=()
    while IFS= read -r wt_path; do
      [ -z "$wt_path" ] && continue
      if [ "$wt_path" = "$REPO_ROOT" ]; then
        echo "  [MAIN]    $wt_path"
        continue
      fi
      if [ ! -d "$wt_path" ]; then
        echo "  [MISSING] $wt_path (will be pruned)"
        SAFE+=("$wt_path")
        continue
      fi
      DIRTY="$(git -C "$wt_path" status --porcelain 2>/dev/null || true)"
      BR="$(git -C "$wt_path" rev-parse --abbrev-ref HEAD 2>/dev/null || echo HEAD)"
      MERGED=0
      if [ "$BR" != "HEAD" ] && git -C "$REPO_ROOT" branch --merged HEAD | sed 's/^[*+ ]*//' | grep -qx "$BR"; then
        MERGED=1
      fi
      if [ -n "$DIRTY" ]; then
        echo "  [DIRTY]   $wt_path ($BR) — uncommitted changes; HOLD for human"
      elif [ "$MERGED" -eq 1 ] || [ "$BR" = "HEAD" ]; then
        echo "  [SAFE]    $wt_path ($BR) — clean & merged"
        SAFE+=("$wt_path")
      else
        echo "  [OPEN]    $wt_path ($BR) — clean but unmerged; HOLD"
      fi
    done < <(git -C "$REPO_ROOT" worktree list --porcelain | awk '/^worktree /{sub(/^worktree /,""); print}')

    if [ "$ACTION" = "cleanup" ]; then
      for target in "${SAFE[@]:-}"; do
        [ -z "$target" ] && continue
        if [ -d "$target" ]; then
          for sub in . web frontend obsidian-plugin; do
            if [ -L "$target/$sub/node_modules" ]; then
              rm -f "$target/$sub/node_modules"
            fi
          done
          git -C "$REPO_ROOT" worktree remove "$target" || echo "  [LOCKED] Could not remove $target"
        fi
      done
      git -C "$REPO_ROOT" worktree prune
      echo "OK [worktree]: cleanup & prune complete."
    fi
    ;;
  *)
    echo "Unknown action: $ACTION (expected new|audit|cleanup)" >&2
    exit 2
    ;;
esac
