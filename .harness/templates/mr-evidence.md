# MR Evidence Report

- **Branch / Commit**: `<branch>` (`<short-sha>`)
- **Spec**: `.harness/tasks/<slug>.md` (or `N/A — small bug fix`)
- **Live Verdict**: `PASS | PASS+NOTES | FAIL` (paste the `/verify-change` section)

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
