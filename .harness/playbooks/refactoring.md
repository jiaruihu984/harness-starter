# Playbook: Refactoring & Migration

Triggered for structural cleanup, boundary realignment, or API/storage migrations with **zero intended behavior change**.

1. **Pin current behavior first**: Record concrete baseline outputs, snapshots, or behavior tests BEFORE moving a single line (*Test Behavior, Not Implementation*). Do NOT silently "fix bugs along the way" during a pure refactor—mix fixes in separate narrow PRs.
2. **Design target paths**: Ensure the target layout enforces isolation by path (`contracts/`, `primitives/`, `domain/`, `store/`, `features/<x>/{public,internal}/`, `entrypoints/`).
3. **Migrate callers and delete legacy APIs in one wave** (*Migrate Callers Then Delete Legacy APIs*): Never leave deprecated old helpers around for future agents to copy. Verify zero remaining callers via repo-wide search.
4. **Prove byte/behavior parity**: Re-run the pinned baseline checks and show before/after equivalence.
5. **Clean & gate**: Run `/no-comments`, `scripts/local-gate.*`, and `/verify-change` (plus `/blast-radius` if touching shared core modules).
