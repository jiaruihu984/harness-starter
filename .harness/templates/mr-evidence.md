# MR Evidence & Local AICR Report

- **Branch / Commit**: `<branch>` (`<short-sha>`)
- **Spec**: `.harness/tasks/<slug>.md` (or `N/A — small bug fix`)
- **Local AICR Verdict**: `APPROVE | REQUEST_CHANGES | BLOCK`
- **Local AICR Score**: `<score>/100` (Correctness `__/35` · Security `__/25` · Architecture `__/25` · Verification `__/15`)
- **Confirmed Findings Remaining**: `L0: 0` · `L1: 0` · `L2: <n>`

## Mechanical Gate Proof

```text
$ ./scripts/local-gate.sh (or .\scripts\local-gate.ps1)
[paste real summary exit status & test counts]
```

## Adversarial & Fault-Injection Verification

- [ ] Concurrent / retry / conflict path verified: `<test name>`
- [ ] Error-then-retry / rollback / undo path verified: `<test name>`
- [ ] Sibling callsite sweep completed (`N` siblings checked, `M` updated)

## Rule Evolution (If a Bug Was Fixed)

- **Pitfall Updated**: `.harness/pitfalls/<file>.md` (or `None — one-off typo`)
- **New Mechanical Check / Regression Test**: `<path>`
