---
name: weed
description: Legacy code weeding workflow inspired by @poteto's Gyoza routine ("stop the bleeding, then pull weeds"). Clears 5-10 legacy anti-pattern sites per narrow PR and ratchets `.harness/ratchet-baseline.json` downward so deleted bad patterns never grow back.
---

# Weed (Stop the Bleeding → Pull the Weeds)

"Agents copy whatever bad example lives nearby. One broken timer turned into 183 copies in five weeks."

## Two-Step Discipline (Never Mix With Feature Work)
1. **Step 1 — Stop the Bleeding First**:
   - Before cleaning old sites, ensure the lint/architecture rule is active so NO new copies can enter.
   - On legacy repos with existing debt, record the current ceiling once:
     `python harness/checks/ratchet.py --record --allow-increase` (first adoption only, report the count to the owner; hooks, `local-gate`, and CI then block only NEW debt)
2. **Step 2 — Pull a Small Batch of Weeds (5–10 Sites Per Narrow PR)**:
   - Pick ONE rule class from `.harness/ratchet-baseline.json` (or a targeted grep for a deprecated helper/workaround).
   - Replace **5–10 callsites** cleanly with the canonical safe primitive in `primitives/` or the modern API. Do NOT fix 200 files in one giant unreviewable PR.
   - Delete any obsolete helper/comment once its last caller is gone (*Migrate Callers Then Delete Legacy APIs*).
3. **Step 3 — Tighten the Ratchet Downward**:
   - Re-run `python harness/checks/ratchet.py --record` so the baseline strictly shrinks in the same PR (it refuses to raise any count).
   - Verify with tests + `scripts/local-gate.*` and report: `removed X sites, Y remaining`.
