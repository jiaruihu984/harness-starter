---
name: correct
description: Mine recurring agent mistakes from git history, reverts, PR comments, and workaround comments, then make each mistake class structurally impossible (Architecture > Types/Lint > Behavior Test > Doc) and prove the new check fails on a real past bug.
---

# Correct (Fix the Environment, Not the Prompt)

Assume every future contributor is an agent that reads only a few files, copies the nearest existing pattern, and takes the shortest path that compiles. Design the repository so a locally obvious edit is globally right.

## Step 1 — Discover Mistake Classes
Inspect:
- Recent `git log` commits and `revert` commits
- Review comments / AICR findings / `.harness/pitfalls/`
- Workaround comments and `harness-allow` / `noqa` / `eslint-disable` suppressions

Group recurring issues into **mistake classes**. A pattern counts as a class once it has occurred **twice** (or once for a P0 data-loss/security failure).

## Step 2 — Escalate to the Highest Enforceable Level
For each class, pick the **highest** level that works (and explain why any higher level was infeasible):
1. **Architecture / Path Boundary (Strongest)**: Give each state one owner and each task one supported primitive in `primitives/`. Hide internals under `features/<name>/internal/`. Delete legacy APIs immediately after migrating callers.
2. **Type System / Strict Lint / CI Check**: Make illegal states unrepresentable, or add a lint rule in `configs/` or `harness/checks/` whose error message **names the exact replacement file/function**. For large legacy backlogs, enforce on changed/new code (ratchet) so the count never grows.
3. **Behavior Test**: Add a regression or fuzz test that fails when behavior breaks and survives internal refactors.
4. **Doc / Rule (Weakest — Last Resort)**: Only for genuine judgment calls that cannot be checked mechanically.

## Step 3 — Prove Each Check Fails on Reality
- Every newly added lint, architecture rule, or test MUST be demonstrated **failing** on a real past bug (or faithful negative fixture) BEFORE claiming it works.
- Any temporary exception MUST live inline with an expiry date and reason:
  `# harness-allow: <RULE_ID> until:YYYY-MM-DD -- <concrete reason>`

## Step 4 — Update the Enforcement Ledger
- Update `.harness/invariants.md` so every rule is paired with its exact mechanical sensor.
- If a rule already existed in `.harness/invariants.md` with no sensor and happened again, upgrade it to Level 1–3 in the same PR.
- Delete any prose rule once its mistake class is structurally impossible.

## Required Output
For each mistake class: **Evidence** (commits/files) | **Level Chosen (1–4)** | **Why Higher Level Didn't Apply** | **Proof of Failure on Negative Case**.
