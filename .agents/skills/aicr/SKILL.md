---
name: aicr
description: Optional bug hunt through a diff that reports only defects proven by running code. Use for risky changes such as auth, data loss, concurrency, payments or security, or when the owner asks for a code review. It gives no score and never replaces /verify-change.
---

# AICR: Proof-Only Code Review

Reading code cannot show that a feature works. `/verify-change` decides that. This review finds the bugs a user session would miss: races, lost data, leaked access, rare inputs.

Run it in a fresh context that did not write the diff.

1. Read the diff, then the `.harness/invariants.md` rows and `.harness/pitfalls/` files for the areas it touches.
2. Look for: lost or corrupted data, races and retries, auth and privacy leaks, injection, swallowed errors, tests weakened or mocked until they pass, irreversible steps without a dry run.
3. **Prove each suspicion**: a failing test, a reproduction script, or a command whose output shows the failure. No proof means it is dropped. Style and "might break someday" are not findings.
4. Report:
   - **Findings**: `file:line`, what goes wrong for the user, the command that proves it, the smallest fix.
   - **Dropped**: a count and one line of why.
   - **Changed tests**: every existing test that was edited or removed, and whether the reason holds.

Fix proven findings before `/verify-change`, since a code change voids the verdict. If the same kind of bug has now appeared twice, use `/correct`.
