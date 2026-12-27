---
name: reframe-spec
description: Reframe vague feature requests by identifying the canonical CS/systems problem variant, checking mature open-source reuse, verifying fit-for-scale & modern stack choices, and distilling a 1-page executable Spec before writing code.
---

# Reframe & Spec (`/reframe-spec`)

Prevent "Vibe Coding" drift by locking down domain terminology, canonical solution patterns, scale-fit architecture, and objective acceptance criteria **before** editing code.

## Procedure

### 1. Reframe & Decision Pre-Flight (Do Not Code Yet)
1. Read `AGENTS.md`, `.harness/engineering-workflow.md`, `.harness/invariants.md`, and `.harness/boundaries.md`.
2. **Identify the Canonical Problem Variant**: Translate the request into the classic CS/systems problem it belongs to (e.g., optimistic concurrency / CAS, idempotency + lease, finite state machine, cursor-based stream resume, atomic rename) and recall proven industry solutions before inventing ad-hoc logic.
3. **Reuse Open-Source First**: Check whether a mature, actively maintained open-source library or official SDK already solves the non-trivial parts. Only propose custom implementation if trivial (<50 lines) or libraries fail a hard constraint.
4. **Fit-for-Scale & Modern Stack Check**:
   - Explicitly declare the project's actual scale tier (**Personal/CLI** vs **Single-Node Team** vs **High-Scale Multi-Tenant**).
   - Reject **over-engineering** (e.g., distributed queues/microservices for a personal app) AND reject **sloppy shortcuts** (regex parsers, brittle hacks, obsolete frameworks).
   - Verify any newly proposed framework/library is the current stable mainstream choice (zero deprecated tech).
5. Ask **at most 3–5 high-leverage clarifying questions** covering ONLY genuine ambiguities (scope/non-goals, data migration, failure/retry UX, affected invariants). Skip anything already clear from the codebase.

### 2. Distill a 1-Page Spec (`.harness/tasks/<slug>.md`)
Write a concise spec using `.harness/templates/feature-spec.md` (**under 1 page**):
- **Problem Variant & Reuse Decision**: 2–3 lines naming the canonical pattern, reused OSS libraries (or why custom), scale tier, and stack freshness check.
- **Mandatory Failure / Retry / Concurrency Matrix**:
  1. Concurrent conflict / retry,
  2. Transient error followed by user retry,
  3. Account switch / unmount / cancellation mid-operation,
  4. Boundary/malformed inputs (`\x00`, empty, max size, Windows paths).
- **Mandatory Objective Acceptance Criteria**: exact commands, negative tests, and target `/aicr` threshold (`APPROVE` ≥ 85, `0 P0`, `0 P1`).

### 3. Clean Handoff
- Confirm approval of the 1-page spec, execute cleanly (in a fresh context if the interview was long), and delete/archive `.harness/tasks/<slug>.md` once merged (`/no-prose`).
