# CLAUDE.md

Read `AGENTS.md` and `.harness/engineering-workflow.md` first — they are the canonical operating contract.

## Quick Verification Gate
- Windows: `.\scripts\local-gate.ps1` | Unix: `./scripts/local-gate.sh`
- Git pre-commit/pre-push hooks: `.githooks/` (`git config core.hooksPath .githooks`)
- If pointed at this template from a new repo, run `scripts/bootstrap.{ps1,sh}` FIRST so hooks and sensors actually execute.
- When the user starts from a rough idea ("我想做一个...", "从 0 启动"), automatically lead them through `/kickoff` (MVP cut → OSS & modern stack → vertical slices) before writing production code.

## Non-Negotiable Defaults
1. **Paths enforce isolation**: `contracts < primitives < domain < store < features/<x>/{public,internal} < entrypoints`; isolate `*.client.*`/`*.server.*`/`*.pure.*`; no `utils`/`helpers` files; ≤400 lines/file.
2. **Engineering discipline**: Identify the classic problem variant first; reuse mature open-source before rolling custom infra; match real scale (neither 100k-QPS over-engineering nor brittle shortcuts); verify modern mainstream stack versions (zero obsolete tech).
3. **Subagents**: Offload heavy read-only exploration and Author ≠ Reviewer audits; isolate parallel writers in separate worktrees/files; always pass explicit scope + proof condition.
4. **Build & Clean**: Route via `/playbook`; restate first (`/understand`); fail-first `/tdd`; `/no-comments` before commit; expiring `harness-allow: <RULE> until:YYYY-MM-DD -- <reason>`.
5. **Review Proof, Not Code**: Pass `local-gate` (runs the real app) and get a `/verify-change` verdict from an agent that did not write the code before a PR; graduate recurring bugs via `/correct`.
6. **Zero-Code-Reading Safety**: Never weaken/skip/mock-away failing tests (`TEST-CHEAT-01/02`) and always disclose any test change up front; stop & ask before destructive DB/git/data, external, or bulk paid ops; keep contracts single-source; register new env vars in `.env.example` and ban hardcoded personal paths (`HYG-PATH-01`); never read/print/commit `.env` or secrets; keep `AGENTS.md` ≤80 and `CLAUDE.md` ≤40 lines.
