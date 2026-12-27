---
name: aicr
description: Big-tech-grade local AI Code Review (AICR) agent with a 100-point Critique Rubric, multi-pass adversarial verification, >=80% confidence noise-suppression gate, horizontal sibling sweep, and local MR self-healing loop. Run before pushing any MR/PR or when auditing a diff.
---

# AICR — Big-Tech Scored Local Code Review & MR Self-Healing

Synthesizes **Anthropic Code Review** (multi-pass adversarial verification + confidence >= 80% gate), **Google Critique** (4-dimension 100-point rubric + L0/L1/L2 severity), **ByteDance Shift-Left** (local pre-push MR self-healing), and **Alibaba Kitta** (repo-local pitfall retrieval + sibling sweep).

## Hard Ground Rules

1. **Read live source, never diff hunks alone**: Always inspect surrounding functions, callers, and upstream validators before confirming a bug.
2. **Never read `.env` or secrets**.
3. **Zero noise**: Never report formatting/lint issues already checked by Ruff/ESLint/tsc, nor speculative "could theoretically happen" claims without a concrete execution path.
4. **Empirical gate**: A review is NEVER `APPROVE` unless `scripts/local-gate.{ps1,sh}` actually ran and exited 0 on the final commit.

---

## Step 1 — Gather Diff & Repo Context

1. Collect the MR diff against the base branch (e.g., `git diff origin/main...HEAD` or staged + unstaged changes if reviewing pre-commit).
2. Read:
   - `AGENTS.md`
   - `.harness/invariants.md`
   - `.harness/boundaries.md`
   - Every `.harness/pitfalls/*.md` file matching the touched domains (persistence, DB/locks, auth/privacy, parsers/XSS, undo/workflows, async UI, LLM/eval).
3. Run the deterministic local gate first (`scripts/local-gate.ps1` or `scripts/local-gate.sh`). Any mechanical check failure is an immediate **L0 Blocker**.

---

## Step 2 — Multi-Angle Discovery (4 Dimensions, 100 Points)

Evaluate the diff across 4 weighted dimensions (start at 100, deduct only for verified findings with Confidence >= 80):

| Dimension | Max | Focus Checklist |
|---|---:|---|
| **A. Correctness & Edge Cases** | **35** | Logic bugs, concurrency/race conditions, retry/rollback/undo state corruption, null/empty/DST/Windows path edge cases, silent data loss, regressions introduced by the fix itself |
| **B. Security & Privacy Isolation** | **25** | Auth/admin guards, cross-tenant IDOR, opt-out privacy/forget isolation & single-snapshot TOCTOU, `\x00`/zip-bomb/SSRF/XSS/raw HTML/shell injection, secret handling |
| **C. Architecture & Invariants** | **25** | Compliance with `.harness/invariants.md` & `.harness/boundaries.md` (no nested `pool.connection()`, lock-order DAG, no I/O inside tx/locks, single safe primitives, layer DAG, sibling consistency) |
| **D. Verification & Maintainability** | **15** | Failing-repro + adversarial/fault-injection tests (conflict retry, error-then-retry, mid-`await` abort/unmount), backward compatibility with historical stored data, minimal complexity, no slop/dead code |

### Severity Rubric & Deductions

| Level | Label | Deduction | Definition |
|---|---|---:|---|
| **L0** | **Blocker** | `-20` (+ Hard `BLOCK`) | Data loss/silent overwrite, deadlock/pool exhaustion, security/privacy leak, crash/OOM on valid input, CI/gate failure, regression breaking existing invariant |
| **L1** | **Major** | `-8` | Real functional bug on edge/retry/concurrent path, boundary violation, missing adversarial test for risky change, unguarded async/resource leak, incomplete sibling fix |
| **L2** | **Nitpick / Info** | `-2` (non-blocking) | Concrete readability/maintainability improvement or minor hardening; never blocks merge |

---

## Step 3 — Adversarial Verification & Confidence Gate (Anti-False-Positive Filter)

For EVERY candidate finding from Step 2, run a skeptical verification pass before keeping it:

1. **Execution-Path Proof**: Trace callers and upstream validation. Can the bug actually trigger at runtime? If blocked upstream, discard it.
2. **Scope Bucketing**: Tag each finding as `[NEW_IN_MR]` (introduced or left incomplete by this diff) vs `[PRE_EXISTING_SIBLING]` (same bug class found in an untouched sibling file).
3. **Horizontal Sibling Sweep**: If this MR fixes a bug (e.g., missing field in undo, missing `\x00` strip, missing guard), `grep` the repository for sibling callsites of the same pattern! Missing siblings are `[L1 Major]` unless trivial.
4. **Assign Confidence Score (0–100)**:
   - `90–100`: Directly proven in live source with concrete trigger path (or reproduced via test/runtime).
   - `80–89`: Strong structural proof in live source with minor environmental preconditions.
   - `< 80`: Unverified assumption, style preference, or unreachable edge case → **SUPPRESS (do not report or deduct)**.

---

## Step 4 — Verdict Matrix & Local MR Self-Healing Loop

| Verdict | Criteria | Required Action |
|---|---|---|
| **`BLOCK`** | Any confirmed `L0` (confidence >= 80), OR `Score < 70`, OR `local-gate` failed | Must fix locally before push |
| **`REQUEST_CHANGES`** | `Score 70–84`, OR any unaddressed `L1` (confidence >= 80) | Fix locally (or document explicit Owner waiver) before push |
| **`APPROVE`** | `0 L0`, `0 unaddressed L1`, `Score >= 85`, AND `local-gate` exited 0 | Ready to push to CI/CD & request Module Owner sign-off |

**Local Self-Healing Loop (ByteDance Shift-Left)**:
- When invoked during local development (not read-only review mode), if Verdict is `BLOCK` or `REQUEST_CHANGES`:
  1. Fix every confirmed `L0` and `L1` finding (including sibling callsites found in the sweep).
  2. Add at least one adversarial/regression test per confirmed `L0`/`L1` that fails before the fix and passes after.
  3. Re-run `scripts/local-gate.{ps1,sh}` and re-score the updated diff.
  4. Repeat until Verdict is **`APPROVE`** (max 3 local loops; escalate to the user if an architectural ambiguity blocks resolution).

---

## Step 5 — Required Output Format (Paste-Ready for PR/MR)

Output a concise report matching `.harness/templates/mr-evidence.md`:

1. **Verdict & Score**: `APPROVE | REQUEST_CHANGES | BLOCK` — `XX/100` (`A: __/35`, `B: __/25`, `C: __/25`, `D: __/15`).
2. **Findings Table** (only Confidence >= 80): `ID | Severity | Confidence | Scope | File:Line | Trigger & Fix`.
3. **Horizontal Sibling Sweep Summary**: pattern grepped, count of siblings checked, clean vs updated.
4. **Empirical Gate Evidence**: exact command(s) run, exit codes, and test summary.
5. **Rule Graduation Candidates**: for each confirmed `L0`/`L1`, propose whether to invoke `/evolve-rule` (pitfall entry + AST check or contract test).
