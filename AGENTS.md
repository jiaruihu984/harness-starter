# AGENTS.md — Repository Map & Operating Contract

> **Keep this file under 80 lines.** It is a progressive-disclosure map, not a prose dump.
> Rules that can be enforced mechanically live in `harness/checks/` and tests, never as long warnings here.

## Operating Philosophy (Inverted Trust Pyramid)

1. **Codebase & Single-Path APIs** — Make the shortest path the safe path. Eliminate duplicate ways to do risky operations.
2. **Mechanical Sensors (Lint / AST / Types / Invariant Tests / CI)** — Every recurring bug class must graduate into an automated check with an actionable error message.
3. **Empirical Verification** — Never claim "fixed" without running the local gate and showing real command output, negative/fault-injection test proof, or artifacts.
4. **Concise Specs & Rules** — Read only what the task needs; prune stale specs and prose regularly (`/no-prose`).

## Progressive Disclosure Map

- **Constitutional Invariants**: `.harness/invariants.md` (every rule maps to a mechanical check ID)
- **Layer & Safe-API Boundaries**: `.harness/boundaries.md` (dependency DAG + banned raw APIs → safe primitives)
- **Self-Evolving Pitfall Catalog**: `.harness/pitfalls/` (read the matching bug-class file before touching persistence, DB locks, auth/privacy, parsers, undo/workflows, async UI, or LLM loops)
- **Active Task Specs**: `.harness/tasks/` (archive or delete once merged)
- **Rule Evolution Ledger**: `.harness/evolution-log.md`

## Mandatory 4-Stage Acceptance Workflow

```text
1. Reframe & Spec (/reframe-spec)   -> Lock scope, boundaries, and objective acceptance criteria
2. Implement + Adversarial Tests    -> Write failing repro first; test retry/abort/concurrency paths
3. Local AICR + Gate (/aicr)        -> Score MR (must pass >=85, 0 L0, 0 unaddressed L1) + run local gate
4. CI/CD + Module Owner Review      -> Push clean MR with evidence; graduate new bugs via /evolve-rule
```

## Commands (Run Before Any Push)

- **Windows (PowerShell)**: `.\scripts\local-gate.ps1`
- **macOS / Linux**: `./scripts/local-gate.sh`
- **Harness Checks Only**:
  - `python harness/checks/check_harness_integrity.py`
  - `python harness/checks/check_python_invariants.py`
  - `node harness/checks/check_ts_invariants.mjs`

## Available Skills (`.agents/skills/` & `.claude/skills/`)

| Skill | When to Invoke |
|---|---|
| `reframe-spec` | Before non-trivial features or refactors: interview, align domain terms, produce short spec |
| `aicr` | Before pushing any MR/PR: big-tech scored multi-pass code review + local self-healing loop |
| `evolve-rule` | After fixing any real bug or review finding: sibling sweep + pitfall card + mechanical sensor |
| `horizontal-sweep` | Before milestones or when a bug class recurs: repo-wide sweep by invariant with coverage matrix |
| `no-prose` | Periodically: remove stale specs, misleading comments, dead workarounds, and redundant prose |

## Non-Negotiable Ground Rules

- Never read, print, or commit `.env` files or secrets.
- Never silence a structural check with `harness-allow` without a concrete justification comment.
- When fixing a bug, always `grep` sibling callsites across the repository before closing the task.
