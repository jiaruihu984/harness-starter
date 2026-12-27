# CLAUDE.md

Read `AGENTS.md` first — it is the canonical map for this repository.

## Quick Verification Gate

- Windows: `.\scripts\local-gate.ps1`
- Unix: `./scripts/local-gate.sh`
- Integrity + AST checks:
  - `python harness/checks/check_harness_integrity.py`
  - `python harness/checks/check_python_invariants.py`
  - `node harness/checks/check_ts_invariants.mjs`

## Workflow Defaults

1. Non-trivial tasks start with `/reframe-spec` (align scope & acceptance criteria before editing).
2. Bug fixes require a failing reproduction test first + a sibling-callsite grep across the repo.
3. Before pushing any MR/PR, run `/aicr` (local big-tech scored review) and pass `local-gate`.
4. Every confirmed L0/L1 bug graduates via `/evolve-rule` into `.harness/pitfalls/` and a mechanical check.
5. Never read or commit `.env` or secret material; keep `AGENTS.md` and `CLAUDE.md` minimal.
