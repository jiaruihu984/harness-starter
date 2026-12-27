# AGENTS.md — Repository Map & Operating Contract

> **Keep under 80 lines.** Progressive-disclosure map only — enforce rules in paths, types, lints, and hooks, not long prose (`/no-prose`).

## Point-and-Start Rule (New / Blank Repos)
If pointed at this template from another repository, **bootstrap first** (`scripts/bootstrap.{ps1,sh}`, activate `.githooks`, run `/new-project`) so mechanical gates and hooks actually run—never rely on passive reading alone.

## Operating Philosophy (Inverted Trust Pyramid — `@poteto` / Harness Engineering)
1. **Path & Architecture Boundaries** — Directory and filename conventions encode isolation; make the shortest path the safe path.
2. **Mechanical Sensors (Types / Lint / AST / Git Hooks / CI)** — Anything corrected twice becomes a mechanical check (`/correct`).
3. **Review Proof, Not Code** — Never report done from a green build; attach real command output, tests, or live verification artifacts.
4. **Concise Maps & Named Principles** — Steer with `.harness/principles.md` (every cited principle must name the decision it changed).

## Engineering Decision & Subagent Discipline (`.harness/engineering-workflow.md`)
- **Problem Variant First**: Identify the classic CS/systems problem variant & proven pattern before inventing custom logic.
- **Reuse Proven Open-Source First**: Search mature maintained libraries/SDKs before writing non-trivial infra; never reinvent wheels needlessly.
- **Fit-for-Scale Engineering**: Match actual project tier (Personal / Team / High-Scale) — ban BOTH 100k-QPS over-engineering AND brittle toy shortcuts.
- **Modern Mainstream Stack Only**: Verify latest stable versions against live docs/registries; zero obsolete tech (`STACK-OBS-01/02`).
- **Subagent Discipline**: Use subagents for heavy read-only exploration, Author ≠ Reviewer audits, `/swarm`, and `/arena`; isolate parallel writers in separate worktrees/files; require 4-field delegation contracts.

## Self-Explaining Path Isolation (`check_architecture.py` & `check_comments_and_hygiene.py`)
```text
contracts/ (0 I/O) < primitives/ (audited sinks) < domain/ (pure) < store/ < features/<x>/{public.*, internal/} < entrypoints/
```
- `*.client.*`/`client/`/`renderer/` ↔ `*.server.*`/`server/`/`main-process/`: isolated (`ARCH-BOUNDARY-01`); `*.pure.*`/`contracts/`/`domain/`: 0 I/O (`ARCH-PURE-01`).
- Never import another feature's `internal/` (`ARCH-INTERNAL-01`); no `utils`/`helpers`/`misc` (`ARCH-NAME-01`); ≤400 lines/file (`ARCH-SIZE-01`).
- No unlinked `TODO`/`HACK`/`workaround`, bare `# noqa`/`@ts-ignore`/`eslint-disable`, TS `any`, or dead code (`INV-09`); escape hatches expire (`until:YYYY-MM-DD -- <reason>`).

## Progressive Disclosure Map
- **Workflow & Subagent Rules**: `.harness/engineering-workflow.md` | **24 Named Principles**: `.harness/principles.md`
- **Task Playbooks (6)**: `.harness/playbooks/` | **Invariants & Boundaries**: `.harness/invariants.md`, `.harness/boundaries.md`
- **Self-Evolving Pitfalls**: `.harness/pitfalls/01..08`, `.harness/evolution-log.md` | **Strict Configs & Skeletons**: `configs/`, `templates/`

## 4-Stage Acceptance Flow & Commands
1. **Scope** (`/playbook`, `/understand`, `/reframe-spec`) → 2. **Build** (`/tdd`, `/no-comments`, `.githooks/pre-commit`, `verify-<app>`) → 3. **Gate** (`/aicr` ≥85 0 P0/P1 + `scripts/local-gate.{ps1,sh}`) → 4. **CI & Owner** (`ci-gate.yml`, `CODEOWNERS`, `/correct`).
- **Skills** (`.agents/skills/` & `.claude/skills/`): `playbook`, `understand`, `reframe-spec`, `new-project`, `tdd`, `no-comments`, `horizontal-sweep`, `no-prose`, `create-verification-skill`, `blast-radius`, `benchmark-checklist`, `aicr`, `correct`, `evolve-rule`.
- **Hard Ground Rules**: Never read/print/commit `.env` or secrets; never merge on your own unverified verdict.
