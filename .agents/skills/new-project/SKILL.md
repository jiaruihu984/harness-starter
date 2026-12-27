---
name: new-project
description: Day-1 stack bootstrapper inspired by @poteto. Sets up self-explaining path isolation, activates git hooks and strict lint/type configs, researches the top 5-10 AI failure modes for this exact stack, encodes them as mechanical lint rules, and generates a project `verify-<app>` skill.
---

# New Project Day-1 Harness Setup

Build the safety fence on Day 1 BEFORE writing feature code so every future agent naturally lands on the right path.

## Step 1 — Verify Modern Stack, Scale Tier & Open-Source Reuse
1. Read `.harness/engineering-workflow.md` and declare the project's actual **scale tier** (Personal/CLI vs Team Single-Node vs High-Scale Multi-Tenant). Reject both over-engineering and sloppy toy shortcuts.
2. **Verify current mainstream stack versions live** (official docs / registries — never rely on stale training-data defaults). Ban deprecated tech (`check_stack_freshness.py` — `STACK-OBS-01/02`).
3. Prefer mature, actively maintained open-source libraries / official SDKs for non-trivial infrastructure instead of reinventing wheels.
4. Organize source code so **directory and file names encode boundaries**:
   - `contracts/` (pure schemas & branded types, zero I/O)
   - `primitives/` (single audited sinks: atomic file I/O, pinned DB, safe HTML, disposable async scope)
   - `domain/` (pure business rules & state machines, zero I/O/UI)
   - `store/` (persistence & external adapters)
   - `features/<name>/{public.*, internal/}` (vertical slices; external callers touch ONLY `public.*`)
   - `entrypoints/` (thin HTTP/CLI/UI boundaries; use `*.server.*` / `*.client.*` where runtimes split)
3. Enable strict stack configs from `configs/` (`ruff.toml`, `pyrightconfig.json`, `eslint.config.mjs`, `tsconfig.strict.json`) and verify `git config core.hooksPath .githooks` is active.

## Step 2 — Encode Stack-Specific AI Failure Modes (Top 5–10 Rules)
For the chosen stack (e.g., Next.js, FastAPI, React, Electron, SQLAlchemy, Prisma):
1. List the **5–10 mistakes AI agents make most often** in this stack (e.g., `useEffect` data-fetching loops, unawaited promises, naive `datetime.now()`, raw `innerHTML`, ORM N+1 queries, main/renderer leaks, missing auth guards).
2. Encode as many as possible **mechanically** into:
   - `harness/config.json` (`architecture`, `python`, `typescript`, `hygiene`)
   - `ruff.toml` (`TID251` banned-api with custom remediation text) or `eslint.config.mjs` (`no-restricted-imports` / `no-restricted-syntax`)
   - `harness/checks/` AST sensors
3. Record each rule and its exact mechanical sensor in `.harness/invariants.md`.
4. **Prove every new check fails** on a small negative fixture before keeping it.

## Step 3 — Generate the Live Verification Skill
Run the `create-verification-skill` workflow to generate `.agents/skills/verify-<app>/` + `features/` map and prove it end-to-end once.

## Step 4 — Verify Baseline Green
Run `scripts/local-gate.ps1` (or `scripts/local-gate.sh`) and confirm exit code `0` before writing the first feature PR.
