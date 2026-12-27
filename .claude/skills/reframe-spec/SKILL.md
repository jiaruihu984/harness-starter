---
name: reframe-spec
description: Reframe vague feature requests via sharp domain interviewing and distill a 1-page executable Spec before writing code (inspired by @poteto pstack /reframe + /to-spec). Use before any non-trivial feature, refactor, or architecture change.
---

# Reframe & Spec (`/reframe-spec`)

Prevent "Vibe Coding" drift by locking down domain terminology, boundaries, failure modes, and objective acceptance criteria **before** editing code.

## Procedure

### 1. Reframe & Interview (Do Not Code Yet)
1. Read `AGENTS.md`, `.harness/invariants.md`, `.harness/boundaries.md`, and the relevant code entrypoints to ground yourself in existing terminology.
2. Translate the user's request into exact engineering/domain concepts (e.g., instead of "make sync safer", specify "optimistic concurrency + per-item exponential backoff cursor + atomic write").
3. Ask **at most 3–5 high-leverage clarifying questions** covering ONLY genuine ambiguities:
   - Exact scope & explicit **Out of Scope** items;
   - Data migration / backward compatibility with existing persisted rows/files;
   - Concurrency, retry, cancellation, or error-handling UX;
   - Which invariants in `.harness/invariants.md` are affected.
   *(Skip questions whose answers are already clear in the codebase.)*

### 2. Distill a 1-Page Spec (`.harness/tasks/<slug>.md`)
Once aligned, write a concise spec using `.harness/templates/feature-spec.md`:
- Keep it **under 1 page** (tight tables and bullets, zero fluff).
- **Mandatory Failure / Retry / Concurrency Matrix**: explicitly specify behavior for:
  1. Concurrent conflict / retry,
  2. Transient error followed by user retry,
  3. Account switch / unmount / cancellation mid-operation,
  4. Boundary/malformed inputs (`\x00`, empty, max size, Windows paths).
- **Mandatory Objective Acceptance Criteria**: exact commands, negative tests, and target `/aicr` threshold (`>= 85`, `0 L0`).

### 3. Clean Handoff
- Ask the user to approve the 1-page spec (or confirm adjustments).
- Recommend executing the approved spec in a fresh/clean context window if the interview was long, and deleting/archiving `.harness/tasks/<slug>.md` once merged (`/no-prose`).
