---
name: blast-radius
description: Analyze what a small or risky change could break beyond the diff, identify the single core fact that makes it safe, and climb the 5-rung empirical proof ladder by running real code instead of writing plausible essays.
---

# Blast Radius (Prove Safety by Running Code)

Do NOT just list grep callers—any agent can grep in one second. Find what grep misses (wire formats, JSON payloads, DB columns, teardown ordering, microtasks, downstream caches, cross-language readers, feature flags) and **prove the safety claim by executing code**.

## The 5-Rung Proof Ladder
Push every safety claim as far down this ladder as is cheap, and explicitly report which rung you reached:
1. **Assertion only** ("should be fine") — *worthless on its own*.
2. **Source pointer** (`file:line` in our code or the pinned dependency's actual source).
3. **Trace walkthrough** (step-by-step proof that the bad path is unreachable).
4. **Executed script/test** (a small script importing the real module/library that fails loudly if the assumption is false).
5. **Reproduced in the running app** (live end-to-end verification).

## Steps
1. **Read the entire diff + implicit contract changes** (symbols added/changed/deleted, error types, return timing, side effects).
2. **Identify the ONE core fact the change's safety depends on** (e.g., *"the migration only drops rows with `status='expired'` and never locks active tenant rows"*). Focus effort here instead of padding a list of hypotheticals.
3. **Look past grep**: Check pinned library source, serialization schemas, DB constraints, lifecycle/disposal order, and callers three hops downstream.
4. **Prove the core fact**: Write and run the smallest script or test (Rung 4 or 5) against the real code and paste exact command + output. If you cannot prove it, mark it `UNPROVEN`.

## Required Output
- **What Changed** (including non-obvious behavioral shifts)
- **The One Safety Fact** (statement + Rung reached [1–5] + command/output proof, or `UNPROVEN`)
- **Confirmed Risks** (`file:line`, likelihood, impact, repro/check)
- **Cleared Areas** (what you checked and why it is safe)
- **Cheapest Pre-Merge Gate** (the exact test or script to run before merging)
