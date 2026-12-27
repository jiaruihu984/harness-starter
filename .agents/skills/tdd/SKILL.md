---
name: tdd
description: Test-Driven Development workflow for agents. Writes the smallest failing behavior test (or executable repro command) FIRST, verifies it fails for the intended reason, implements the minimal fix, and reruns to prove green.
---

# TDD (Fail First, Then Fix)

"A check you have never seen fail proves nothing."

## Steps
1. **Choose the sharpest executable check**:
   - If a cheap, mock-free local behavior test exists, write the **smallest test** that exercises the public contract (*Test Behavior, Not Implementation*).
   - If unit-testing requires brittle mocks of everything under test, say so plainly and use the closest **real executable command/integration check** instead.
2. **Prove RED first**:
   - Run the new test/check BEFORE changing product code.
   - Verify it fails **for the exact intended reason** (not a syntax error, import error, or unrelated setup crash). Record the failing output.
3. **Implement minimal GREEN fix** (*Laziness Protocol*):
   - Write the smallest root-cause fix inside the proper architectural boundary.
   - Do not weaken assertions, mock away the buggy path, or leave workaround comments.
4. **Prove GREEN + No Regressions**:
   - Re-run the new test (must pass) AND run the surrounding test suite + `scripts/local-gate.*`.
5. **Report Proof**:
   - Show: (a) failing command + failure snippet before fix, (b) passing command + output after fix.
