---
name: evolve-rule
description: Graduate a real bug, production incident, or L0/L1 AICR finding into the self-evolving harness: run a sibling sweep, record a pitfall card, and add a permanent mechanical sensor (AST check or invariant test) so the bug class can never recur.
---

# Evolve Rule (`/evolve-rule`)

Implements the core **Inverted Trust Pyramid** rule: *never stop at fixing one line or adding a prose warning—turn every recurring bug class into a mechanical fence.*

## Procedure

### 1. Classify & Sweep Siblings First
1. Identify the **root bug class** (map to `.harness/pitfalls/01..07` or create a new numbered pitfall file if truly distinct).
2. Construct a concrete `rg` / `git grep` pattern for the anti-pattern and scan the **entire repository** for sibling callsites.
3. Produce a brief Coverage Matrix (`file:line` → `clean` vs `affected`) and fix (or file follow-ups for) every affected sibling.

### 2. Choose the Highest-Leverage Mechanical Enforcement
Walk down the trust pyramid and pick the **highest** feasible enforcement layer:
1. **Architecture / Single Safe Primitive** (best): Refactor so the dangerous raw API is hidden behind one safe helper.
2. **AST / Static Sensor** (`harness/checks/check_python_invariants.py` or `check_ts_invariants.mjs`): Add a rule with an **actionable remediation error message** telling future agents exact safe code to write, plus a positive + negative fixture in `harness/checks/selftest.py`.
3. **Contract / Property / Fuzz Test** (`tests/` or `harness/checks/test_templates/`): E.g., `max_size=1` pool test, route-policy inventory test, `\x00`/zip-bomb parser fuzz test, or `apply -> undo` round-trip test.
4. **Prose Pitfall Card Only** (last resort — only when static/test detection is genuinely infeasible): Record under `.harness/pitfalls/` and integrate into `aicr` review checklist.

### 3. Update the Harness Workspace
1. Add or update the pitfall entry in `.harness/pitfalls/<file>.md` using `.harness/templates/pitfall-entry.md` (include the `Horizontal Grep Pattern`).
2. If a new constitutional invariant or banned API was introduced, update `.harness/invariants.md` and `.harness/boundaries.md` (1 line each; keep them short!).
3. Append one row to `.harness/evolution-log.md` recording date, origin, bug class, sensor ID, and status (`MECHANICAL_ENFORCED` or `PITFALL_RECORDED`).
4. Run `scripts/local-gate.{ps1,sh}` and `python harness/checks/selftest.py` to prove the new fence catches the bad pattern and passes on the fixed repo.
