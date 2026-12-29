## Summary & Narrow Scope

- **Playbook / Spec**: <!-- bug-fix / feature / refactoring + link to .harness/tasks/<slug>.md or issue -->
- **Touched Invariants**: <!-- e.g., INV-01, INV-08, INV-09 -->
- **Principles Applied** *(name + concrete decision changed)*: <!-- e.g., Boundary Discipline: validated raw JSON once in entrypoints/cli.py -->
- **What Changed**: <!-- 2–3 concise bullets -->

## Zero-Code-Reading Owner Brief (Read This First)

- **Test Integrity Audit**: <!-- `0 existing tests changed` OR one indented line per file, checked by CI: - `path/to/test`: removed `test_name`; reason in plain language -->
- **Irreversible / Paid / External Side Effects**: <!-- `None` OR exact dry-run preview + rollback plan -->
- **Single-Source Contracts & Env Sync**: <!-- Contract source + all synced consumers; `.env.example` & lockfile updated (or `N/A`) -->

## Local AICR Score & Verdict (Stage 2 — Author ≠ Reviewer)

- **AICR Verdict**: `APPROVE` <!-- Must be APPROVE (>=85, 0 P0, 0 P1) before requesting Owner review -->
- **AICR Score**: `__/100` (Correctness `__/25` · Data/Concurrency `__/20` · Security `__/15` · Architecture/Hygiene `__/15` · Proof `__/15` · Spec/Obs `__/10`)
- **Confirmed Findings Resolved**: <!-- List resolved P0/P1 findings or "None" -->
- **Dropped Guesses**: <!-- Count of unverified nitpicks dropped by proof filter -->
- **Horizontal Sibling Sweep**: <!-- Pattern grepped & count of sibling callsites verified -->

## Empirical Verification Evidence (Review Proof, Not Code)

```text
# Paste real local-gate output (exit code 0, architecture/hygiene/invariant checks, tests, or live verify-<app> proof)
```

- [ ] Failing reproduction test/command proven RED before fix (for bug fixes)
- [ ] Real behavior verified (CLI/API/UI artifact or read-back state — not "compiles only")
- [ ] `/no-comments` & deslop pass completed (zero workaround comments, bare suppressions, or dead code)
- [ ] `scripts/local-gate.{ps1,sh}` passed locally

## Self-Evolving Rule Graduation (If Applicable)

- [ ] Recurring mistake class graduated via `/correct` or `/evolve-rule` (Architecture > Type/Lint > Test)
- [ ] `.harness/invariants.md` & `.harness/evolution-log.md` updated (or `N/A — no recurring bug class`)

## Module Owner Acceptance Checklist (Stage 4)

- [ ] Path isolation & layer DAG match `.harness/boundaries.md`
- [ ] Any `harness-allow` carries concrete `-- <reason>` and unexpired `until:YYYY-MM-DD`
- [ ] Narrow, cleanly revertible PR safe for rollout
