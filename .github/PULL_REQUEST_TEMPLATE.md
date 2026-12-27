## Summary & Spec

- **Spec / Task**: <!-- Link to .harness/tasks/<slug>.md or issue -->
- **Touched Invariants**: <!-- e.g., INV-01, INV-02, INV-04 -->
- **What Changed**: <!-- 2–3 concise bullets -->

## Local AICR Score & Verdict (Stage 2)

- **AICR Verdict**: `APPROVE` <!-- Must be APPROVE (>=85, 0 L0, 0 unaddressed L1) before requesting Owner review -->
- **AICR Score**: `__/100` (Correctness `__/35` · Security `__/25` · Architecture `__/25` · Verification `__/15`)
- **Horizontal Sibling Sweep**: <!-- Pattern grepped & count of sibling callsites verified -->

## Empirical Verification Evidence (Stage 2 → Stage 3)

```text
# Paste real local-gate output (exit code 0, test counts, AST checks)
```

- [ ] Failing reproduction test written before fix (for bug fixes)
- [ ] Adversarial cases verified (conflict retry / error-then-retry / mid-`await` abort / hostile input)
- [ ] `scripts/local-gate.{ps1,sh}` passed locally

## Self-Evolving Rule Graduation (If Applicable)

- [ ] Added/updated pitfall card in `.harness/pitfalls/` (or `N/A — no recurring bug class`)
- [ ] Graduated mechanical check / contract test in `harness/checks/` or `tests/`
- [ ] Logged evolution in `.harness/evolution-log.md`

## Module Owner Acceptance Checklist (Stage 4)

- [ ] Architecture & boundaries match `.harness/boundaries.md`
- [ ] No unverified `harness-allow` suppressions
- [ ] Safe for rollout & rollback (backward compatible with existing data/files)
