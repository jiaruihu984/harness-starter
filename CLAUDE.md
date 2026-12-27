# CLAUDE.md

Read `AGENTS.md` first — it is the canonical repository map and operating contract.

## Quick Verification Gate
- Windows: `.\scripts\local-gate.ps1`
- Unix: `./scripts/local-gate.sh`
- Git pre-commit/pre-push hooks: `.githooks/` (`git config core.hooksPath .githooks`)

## Non-Negotiable Defaults (`@poteto` + Harness Engineering)
1. **Paths enforce isolation**: `contracts < primitives < domain < store < features/<x>/{public,internal} < entrypoints`; keep `*.client.*` / `*.server.*` / `*.pure.*` separated; no `utils`/`helpers` files; ≤400 lines/file.
2. **Route via `/playbook`**: Restate goals first (`/understand`); write failing repro before fixing (`/tdd`); run `/horizontal-sweep` on bugfixes.
3. **Clean before commit**: Run `/no-comments` (no workaround comments, bare suppressions, TS `any`, or dead code); escape hatches require `until:YYYY-MM-DD -- <reason>`.
4. **Review Proof, Not Code**: Run `/aicr` (independent proof-filtered review, `APPROVE` ≥85, 0 P0/P1) and pass `local-gate` before pushing narrow PRs.
5. **Encode repeated lessons in structure**: Fix recurring bug classes at Architecture > Type/Lint > Test via `/correct` or `/evolve-rule`.
6. Never read, print, or commit `.env` or secrets; keep `AGENTS.md` ≤80 lines and `CLAUDE.md` ≤40 lines.
