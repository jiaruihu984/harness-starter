---
name: create-verification-skill
description: Interview the repository and generate a project-local `verify-<app>` skill plus `features/` Feature Map and composable verification CLI guidance so coding agents can prove UI/API/CLI changes live without using humans as debug proxies.
---

# Create Project Verification Skill

Verification is the #1 bottleneck in AI-assisted engineering. Build a repeatable local verification skill so every agent can launch, drive, capture proof, and clean up the real app autonomously.

## Step 1 — Interview the Repository First (Ask Human Only What Code Can't Answer)
Discover directly from repo files:
- How the app/service builds, seeds test data, and launches locally (including whether two instances can run side by side on separate ports/dirs).
- What user-facing surfaces exist (CLI commands, HTTP/RPC endpoints, Web/Desktop UI routes).
- What driver fits best: existing test harness → HTTP/CLI control script → headless browser / CDP / Playwright.
- What artifacts count as indisputable proof (JSON output, read-back DB/file state, screenshot/video, zero console/server errors).

## Step 2 — Generate `.agents/skills/verify-<app>/` (and mirror to `.claude/skills/`)
Create:
1. **`SKILL.md`** with five mandatory executable sections:
   - **Launch**: Exact one-command startup with isolated port/temp data dir and seeded fixture.
   - **Doctor**: Fast readiness/health check confirming the app is actually up and talking to the right test target.
   - **Drive**: How to exercise features (prefer a thin, composable **control CLI** with `--dry-run`, `--help`, JSON output, and actionable errors over throwaway click scripts — *Build the Lever*).
   - **Evidence**: Exact paths/format where logs, screenshots, diffs, or read-back values are saved.
   - **Cleanup**: How to shut down processes and delete scratch state **without deleting captured proof artifacts**.
2. **`features/` Feature Map** (using `.harness/templates/feature-map.md`):
   - `features/README.md` index of all major user-facing features.
   - One `<feature>.md` per feature (`Source`, `Entry`, `Drive`, `Expected Proof`, `Cleanup`).
3. **One gate command**: a script in `verify/` that launches the app, drives the core features, checks the results, writes proof into `$HARNESS_EVIDENCE_DIR`, cleans up, and exits non-zero on any failure. Put it in `harness/config.json` as `live_verify.command`. The full gate, pre-push and CI run it, and refuse product code without it (`LIVE-VERIFY-01`).

## Step 3 — End-to-End Self-Proof (Mandatory Before Handoff)
Before delivering the new skill, execute it end-to-end ONCE:
1. Run **Launch** → **Doctor** → **Drive** one feature → save **Evidence** → run **Cleanup**.
2. Confirm the evidence file still exists and is readable AFTER cleanup.
3. Break the app on purpose once and confirm the gate command fails. A check never seen failing proves nothing.
4. If any step fails, fix the verification skill before handing it over. Never ship an untested verification skill.

## Layer 4+ — Exploratory UI Fuzzing (Playwright / Bombadil Mindset)
For web or desktop UIs, fixed happy-path scripts miss weird user sequences. Add an optional **autonomous exploration pass** (Playwright/CDP monkey-walk: random valid clicks, rapid double-submits, browser back/forward, mid-flight reload, viewport resize, offline/500 fault injection) asserting universal invariants:
- Zero uncaught page errors or console errors;
- Zero blank screens, infinite spinners, or broken layouts;
- Core persisted state survives hard page reload.

## Layer 5 — When to Escalate to Formal / State-Space Verification (TLA+ / Property Testing)
Example tests rarely hit rare interleavings. ONLY when building **high-cost stateful protocols** (concurrent job leases, distributed locks, retry/dedupe queues, offline sync, multi-step undo/rollback, financial ledgers):
- Add property-based fuzzing (`hypothesis` / `fast-check`) or a small TLA+ state model checking the core invariant (e.g., *"a job never runs twice simultaneously"*).
- **Mandatory Validity Proof**: First demonstrate the check **failing** on a deliberately broken variant of the logic (*"a check you've never seen fail proves nothing"*).

## Ongoing Maintenance
Use `/maintain-verification-skill` whenever a feature changes, and on a schedule.
