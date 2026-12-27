# Playbook: Bug Fix

Triggered for defects, regressions, unexpected behavior, or broken invariants.

1. **Restate first (do not lead with guesses)**: State the observed symptom, expected behavior, and scope in plain language (`/understand`).
2. **Reproduce before editing**: Produce a deterministic failing test (`/tdd`) or failing real command/script against the current code. If the bug no longer reproduces on `main`, stop and report evidence.
3. **Trace to root cause** (*Fix Root Causes*): Inspect code (`/how`) and commit history (`/why`) until the underlying cause is confirmed. If 2+ fix attempts fail, invoke *Attack the Premise*.
4. **Minimal root-cause fix** (*Laziness Protocol*): Change the smallest scope needed. Never patch symptoms with defensive guards or silent `except: pass`.
5. **Horizontal sweep**: Run `/horizontal-sweep` for the same bug class across the entire repo (never fix only one callsite).
6. **Clean & prove** (*Prove It Works*): Run `/no-comments` on the diff, rerun the original repro (must now pass), and run `scripts/local-gate.*`.
7. **Encode the lesson** (*Encode Lessons in Structure*): If this bug class happened before or can recur easily, run `/evolve-rule` or `/correct` to add a lint/type/test sensor in the same or immediate follow-up PR.
