---
name: evolve-rule
description: Turn a discovered bug, PR review comment, or production incident into permanent structural protection (Pitfall entry + Mechanical Lint/Path/Test Sensor + Evolution Log), escalating up @poteto's 4-level trust hierarchy.
---

# Evolve Rule (Encode Lessons in Structure)

"Never pay for the same mistake twice. If you repeat an instruction a second time, encode it in structure—not more prose."

## Escalation Ladder (Pick the Highest Level That Works)
1. **Architecture / Path Boundary**: Make the mistake impossible via `primitives/`, `features/<x>/internal/`, `*.pure.*`, or deleting legacy APIs.
2. **Type System / Strict Lint / AST Check**: Block it at compile or pre-commit time (`configs/`, `harness/checks/`) with an error message naming the exact safe replacement.
3. **Behavior / Fuzz / Property Test**: Add a regression test under `tests/` (see `harness/checks/test_templates/`) that fails loudly when the invariant breaks.
4. **Prose Rule (Last Resort)**: Only for pure human judgment calls; track it in `.harness/invariants.md` with `Sensor: NONE (escalate on repeat)`.

## Mandatory Steps
1. **Classify & Deduplicate**: Search `.harness/pitfalls/*.md` and `.harness/invariants.md`. Update an existing pitfall if this is a variant; otherwise create a new `PF-XX` entry using `.harness/templates/pitfall-entry.md`.
2. **Horizontal Sweep**: Run `/horizontal-sweep` to verify whether the same bug class hides anywhere else in the repo.
3. **Build & Prove the Sensor**:
   - Implement the Level 1–3 structural guard.
   - **Prove it fails** on a minimal negative fixture reproducing the bug (add to `harness/checks/selftest.py` or `tests/`).
   - Confirm any temporary escape hatch uses an expiry date: `harness-allow: <RULE_ID> until:YYYY-MM-DD -- <reason>`.
4. **Update Ledgers**:
   - Pair the invariant with its exact sensor in `.harness/invariants.md`.
   - Append one dated row to `.harness/evolution-log.md`.
   - Keep `AGENTS.md` ≤ 80 lines and `CLAUDE.md` ≤ 40 lines (never bloat entry docs!).
5. **Verify**: Run `scripts/local-gate.ps1` / `scripts/local-gate.sh` and confirm green.
