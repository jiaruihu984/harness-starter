# Playbook: Opening a Narrow PR

Triggered when preparing completed work for review, CI, and owner sign-off.

1. **Isolate workspace** (*Separate Before Serializing Shared State*): Ensure work is on a dedicated branch/worktree cleanly rebased on the target base.
2. **Keep the PR narrow**: One cohesive responsibility, small ordered atomic commits. If the diff mixes refactor + feature + unrelated cleanup, split it.
3. **Clean the diff**:
   - Run `/no-comments` to eliminate narrating comments, workaround sermons, and unjustified suppressions.
   - Remove dead compatibility paths, debug logs, and unrelated edits (deslop).
4. **Run mandatory local gate**: Execute `scripts/local-gate.ps1` / `scripts/local-gate.sh` and confirm exit code 0.
5. **Independent review & proof bundle**:
   - Run `/aicr` with empirical proof (and `/blast-radius` if the change touches shared primitives/contracts/auth/persistence).
   - Fill `.github/PULL_REQUEST_TEMPLATE.md` with **Review Proof, Not Code**: exact commands, outputs, before/after evidence, and AICR verdict.
6. **Wait for CI + Owner**: Address CI/review feedback skeptically—fix proven bugs, disprove false positives with evidence, never merge on your own unverified verdict.
