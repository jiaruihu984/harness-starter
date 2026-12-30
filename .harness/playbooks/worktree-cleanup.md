# Playbook: Worktree Lifecycle & Zombie Cleanup

Triggered when isolating parallel tasks (`scripts/worktree.{ps1,sh} new`) or cleaning up accumulated temporary worktrees.

## Rules
1. **Always bootstrap dependencies when creating a worktree**: Use `scripts/worktree.{ps1,sh} new <name>` so untracked `.claude/settings.json` and `node_modules` links are ready immediately—never report a false test failure because a temp worktree lacked dependencies.
2. **Audit before deleting**: Run `scripts/worktree.{ps1,sh} audit` to classify every worktree:
   - `[SAFE]` (clean & merged) → safe to prune automatically.
   - `[DIRTY]` (uncommitted edits) or `[OPEN]` (unmerged commits) → **PAUSE and ask the user** before deleting.
   - `[LOCKED]` (Windows file lock held by an open shell/watcher/IDE) → report the exact path so processes holding it can be closed.
3. **Never leave zombie worktrees behind**: Run `scripts/worktree.{ps1,sh} cleanup` right after a PR merges or a gate run finishes.
