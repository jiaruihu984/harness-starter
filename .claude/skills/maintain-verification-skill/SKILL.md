---
name: maintain-verification-skill
description: Keep the project's verify-<app> skill and feature map true by checking every mapped feature against the source and the running app. Use on a daily or weekly schedule, after a feature is added, renamed or removed, when LIVE-VERIFY-02 fails, or when the owner says "检查一下验证清单", "更新功能地图".
---

# Maintain Verification Skill

A stale map makes agents "prove" features that no longer exist. Edit only `verify-<app>/` (both skill folders) and `live_verify` in `harness/config.json`. Product code is off limits here.

1. **Index**: run `python3 harness/checks/check_live_verify.py`. It lists unlisted, missing and dead entries.
2. **Source pass**: for each feature file, read its `Source` paths and correct entry points, steps and expected proof. Then look the other way: list routes, commands and screens in the source, and add a file for every user-facing one the map misses.
3. **Live pass**: launch the app once and drive **every** mapped feature, not a sample. Save proof.
4. **Sort each mismatch**:
   - The map is wrong → fix the map.
   - The launch, driver or doctor step is broken → fix the verification skill.
   - The app is wrong → **report it as a product bug**. Never edit the map so that a broken feature passes.
5. **End with one word**: `clean` (nothing to change), `changed` (list what), or `blocked` (what stopped the live pass). Commit map fixes on their own branch.

No schedule yet? Offer the owner a daily run once. `.github/workflows/live-verify.yml` already runs the app every day and fails when it breaks, but only an agent running this skill can discover new features.
