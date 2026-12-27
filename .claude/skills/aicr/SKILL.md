---
name: aicr
description: Big-tech style AI Code Review (AICR) + @poteto Interrogate empirical proof filter. Scores a diff across 6 weighted dimensions (0-100), separates Confirmed Proof Findings from Dropped unverified guesses, and emits a strict APPROVE / CONDITIONAL / BLOCK verdict.
---

# AICR — AI Code Review & Adversarial Interrogation Gate

Run this review on every non-trivial diff BEFORE pushing to CI and requesting module owner sign-off.

**Author ≠ Reviewer Rule**: Whenever possible, run `/aicr` in a fresh read-only review context (or subagent) rather than rubber-stamping your own edits in the same context window.

## Step 1 — Gather Diff & Context
1. Inspect the full changed diff (`git diff main...HEAD`, plus unstaged changes if reviewing locally).
2. Read `.harness/invariants.md`, `.harness/boundaries.md`, `.harness/principles.md`, and relevant `.harness/pitfalls/*.md` for touched subsystems.
3. Run `scripts/local-gate.ps1` (or `scripts/local-gate.sh`). Any mechanical check failure is an automatic **P0** blocker.

## Step 2 — Adversarial Interrogation & Proof Filter (Anti-Nitpick Rule)
For every suspected defect, try to **prove it against the real code** (failing test, repro script, concrete trace, or command output):
- **Confirmed Finding**: Backed by exact `file:line`, pitfall/invariant ID, concrete failure mechanism, and reproducible proof (or indisputable static/trace proof).
- **Dropped**: Style nitpicks, speculative "might break in the future" guesses, or claims that fail when checked against the code. List count + brief reason under `Dropped` so the human can still inspect or override.

## Step 3 — Score 6 Dimensions (Total = 100 pts)

| Dimension | Weight | What Earns Full Marks | Automatic Deductions |
|---|---|---|---|
| **1. Correctness & Edge Cases** | 25 | Logic matches contract; null/empty/unicode/concurrency/retry edges handled; idempotent where required. | Wrong business logic (-15 to -25); unhandled edge (-5 to -10). |
| **2. Data Safety & Concurrency** | 20 | Atomic locked writes (`INV-01`), pinned DB pool (`INV-02`), safe undo/rollback, zero leaked scopes/timers (`INV-06`). | Non-atomic user write or pool deadlock risk (-20, **P0**); timer/stream leak (-10). |
| **3. Security & Privacy Isolation** | 15 | Auth/opt-out matrix intact (`INV-03`), untrusted input sanitized, no shell injection (`INV-04`), no secrets/PII leaks. | Auth/privacy bypass or XSS/cmd injection (-15, **P0**). |
| **4. Architecture, Paths & Fit-for-Scale Hygiene** | 15 | Respects path isolation (`internal/`, `client`/`server`, `*.pure.*`, `primitives/`), reuses proven OSS without reinventing wheels, matches real project scale (neither over-engineered nor sloppy), uses modern mainstream stack (`STACK-OBS-01/02`), zero slop comments/dead code. | Cross-layer/internal breach (-10); obsolete dependency or reinvented fragile wheel (-5 to -10); workaround comments/unjustified suppressions (-5 to -10). |
| **5. Verification, Test Integrity & Proof** | 15 | Real behavior tests + live execution proof (`Review Proof, Not Code`); zero weakened/skipped/tautological/mocked-away tests (`TEST-CHEAT-01/02`); single-source contracts & `.env.example` synced; horizontal sweep performed for bugfixes. | Any undisclosed test weakening/skipping/core-mocking (-15, **P0**); "compiles only" with no behavior proof (-10 to -15); skipped horizontal sweep (-5). |
| **6. Spec Alignment & Observability** | 10 | Matches goal/spec with zero silent drift; failures surface cleanly with structured context (never swallowed `INV-05`). | Silent `except: pass` or swallowed error (-10, **P0**); scope creep (-5). |

## Step 4 — Severity Rules & Merge Gate Verdict
- **P0 (Blocker)**: Data loss/corruption, deadlock, auth/privacy leak, XSS/injection, swallowed fatal error, or broken `local-gate`. Any P0 ⇒ **`BLOCK`**.
- **P1 (Major)**: Real behavior bug, race condition, path-boundary leak, or missing proof on high-risk logic. Any unresolved P1 ⇒ **`BLOCK`** (or **`CONDITIONAL`** only with explicit owner waiver).
- **P2 (Minor)**: Concrete maintainability or test-coverage improvement.

**Verdict Thresholds**:
- **`APPROVE`**: Score **≥ 85**, **0 P0**, **0 P1**, and `local-gate` exits `0`.
- **`CONDITIONAL`**: Score **75–84**, **0 P0**, with explicit owner-accepted P1/P2 follow-ups.
- **`BLOCK`**: Score **< 75**, OR any **P0**, OR `local-gate` fails.

## Required Output Format (Zero-Code-Reading Owner Brief)
1. **Verdict**: `APPROVE` | `CONDITIONAL` | `BLOCK` + **Score: XX / 100** + 6-row dimension breakdown table.
2. **Test Integrity Audit** *(MUST appear near the top)*: State `0 existing tests modified/weakened/skipped/deleted` OR list every touched test file, exact assertion change, and whether it is justified (any unexplained weakening = **P0 `BLOCK`**).
3. **Irreversible / Contract / Env Risk Check**: List any destructive DB/git/external/paid side effects (`None` or exact dry-run/rollback plan), single-source contract consumers updated, and `.env.example`/lockfile changes.
4. **Confirmed Findings** (`[P0|P1|P2] file:line — Rule/Pitfall — Proof command/trace — Concrete fix`). Say `No confirmed findings` if clean.
5. **Dropped** (count of dismissed guesses/nitpicks and why).
6. **Evolution Check**: Did this review reveal a recurring mistake class? If yes, recommend `/correct` or `/evolve-rule`.
