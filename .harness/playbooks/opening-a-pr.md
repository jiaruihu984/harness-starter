# Playbook: Opening a Narrow PR

Triggered when preparing completed work for review, CI, and owner sign-off.

1. **Isolate workspace** (*Separate Before Serializing Shared State*): Ensure work is on a dedicated branch/worktree up to date with the target base.
2. **Keep the PR narrow**: One cohesive responsibility, small ordered atomic commits. If the diff mixes refactor + feature + unrelated cleanup, split it.
3. **Clean the diff**:
   - Run `/no-comments` to eliminate narrating comments, workaround sermons, and unjustified suppressions.
   - Remove dead compatibility paths, debug logs, and unrelated edits (deslop).
4. **Run mandatory local gate**: Execute `scripts/local-gate.ps1` / `scripts/local-gate.sh` and confirm exit code 0.
5. **Independent verdict**: Run `/verify-change` and paste its **Live Verdict** section into `.github/PULL_REQUEST_TEMPLATE.md`. For risky code (auth, data, concurrency), run `/aicr` and `/blast-radius` first.
6. **Follow up**: Use `/pr-followup` until it is ready. The owner decides the merge.
