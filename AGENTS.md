# AGENTS.md — Repository Map & Operating Contract

> **Keep under 80 lines.** Progressive-disclosure map only — enforce rules in paths, types, lints, and hooks, not long prose (`/no-prose`).

## Operating Philosophy (Inverted Trust Pyramid — `@poteto` / Harness Engineering)
1. **Path & Architecture Boundaries** — Directory and filename conventions encode isolation; make the shortest path the safe path.
2. **Mechanical Sensors (Types / Lint / AST / Git Hooks / CI)** — Anything corrected twice becomes a mechanical check (`/correct`).
3. **Review Proof, Not Code** — Never report done from a green build; attach real command output, tests, or live verification artifacts.
4. **Concise Rules & Named Principles** — Steer with `.harness/principles.md` (every cited principle must name the decision it changed).

## Self-Explaining Path Isolation (Enforced by `check_architecture.py`)
```text
contracts/ (pure schemas, 0 I/O) < primitives/ (only audited sinks) < domain/ (pure logic)
< store/ (adapters) < features/<x>/{public.*, internal/} (private!) < entrypoints/ (thin boundaries)
```
- `*.client.*` / `client/` / `renderer/` ↔ `*.server.*` / `server/` / `main-process/`: strictly isolated (`ARCH-BOUNDARY-01`).
- `*.pure.*` / `*_pure.py` / `contracts/` / `domain/`: zero I/O or adapters (`ARCH-PURE-01`).
- Never import another feature's `internal/` (`ARCH-INTERNAL-01`); no `utils`/`helpers`/`misc` files (`ARCH-NAME-01`); ≤400 lines/file (`ARCH-SIZE-01`).
- No unlinked `TODO`/`HACK`/`workaround`, bare `# noqa`/`@ts-ignore`/`eslint-disable`, TS `any`, or dead commented code (`INV-09`).
- Escape hatches MUST expire: `harness-allow: <RULE> until:YYYY-MM-DD -- <reason>` (`HYG-EXP-01`).

## Progressive Disclosure Map
- **Named Steering Principles (24)**: `.harness/principles.md`
- **Task Playbooks (6)**: `.harness/playbooks/` (`bug-fix`, `feature`, `refactoring`, `investigation`, `opening-a-pr`, `autonomous-run`)
- **Rule ↔ Enforcer Ledger**: `.harness/invariants.md` & `.harness/boundaries.md`
- **Self-Evolving Pitfall Catalog**: `.harness/pitfalls/` (`01`..`08`) & `.harness/evolution-log.md`
- **Strict Stack Configs & Skeletons**: `configs/` (`ruff`, `pyright`, `eslint`, `tsconfig`) & `templates/`

## 4-Stage Acceptance Flow
1. **Understand & Scope** (`/playbook`, `/understand`, `/reframe-spec`) — Restate first; prototype open questions; slice narrow PRs.
2. **Build & Self-Verify** (`/tdd`, `/no-comments`, `verify-<app>`) — Fail-first repro; isolated worktrees for parallel work; `pre-commit` hook enforced.
3. **Local AICR & Hard Gate** (`/aicr`, `/blast-radius`, `scripts/local-gate.*`) — Independent proof-filtered score ≥85, 0 P0/P1, exit 0.
4. **CI/CD & Module Owner** — Push narrow PR with proof bundle; graduate recurring bugs via `/correct` or `/evolve-rule`.

## Verification Commands (Run Before Push)
- Windows: `.\scripts\local-gate.ps1` | macOS/Linux: `./scripts/local-gate.sh`
- Git hooks (auto-enabled by `bootstrap`): `git config core.hooksPath .githooks`

## Core Skills (`.agents/skills/` & `.claude/skills/`)
- **Route & Design**: `playbook`, `understand`, `reframe-spec`, `new-project`
- **Build & Clean**: `tdd`, `no-comments`, `horizontal-sweep`, `no-prose`
- **Verify & Review**: `create-verification-skill`, `blast-radius`, `benchmark-checklist`, `aicr`
- **Self-Evolve**: `correct`, `evolve-rule`

## Non-Negotiable Ground Rules
- Never read, print, or commit `.env` or secret material.
- Never merge on your own unverified verdict; author ≠ reviewer wherever possible.
