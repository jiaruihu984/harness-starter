# Feature Spec: <Title>

> Keep under 1 page. Delete or archive after the PR merges (`/no-prose`).

- **Owner**: `@<module-owner>`
- **Status**: `DRAFT | APPROVED | IMPLEMENTING | VERIFIED`
- **Touched Invariants**: `INV-01`, `INV-02`, ... (check `.harness/invariants.md`)

## 1. Problem Statement & Domain Framing

- What user or system problem does this solve? (Use exact domain terms; no vague hand-waving.)

## 2. Scope & Explicit Non-Goals (Out of Scope)

- **In scope**:
  - ...
- **Out of scope** (do NOT touch):
  - ...

## 3. Architecture & State Transitions

- Affected modules & boundaries (must respect `.harness/boundaries.md`):
- Data model / migration / backward compatibility with historical rows:
- Single safe primitives used (files, locks, snapshots, scopes):

## 4. Failure, Retry & Concurrency Matrix

| Failure / Edge Scenario | Expected Behavior |
|---|---|
| Concurrent conflict / retry | |
| Transient network / 5xx error + user retries | |
| Account switch / view unmount mid-`await` | |
| Malformed / boundary input (`\x00`, empty, Windows path, max size) | |

## 5. Objective Acceptance Criteria (Empirical Proof Required)

- [ ] Failing reproduction / contract test written first and turned green.
- [ ] All adversarial cases in Section 4 covered by automated tests.
- [ ] `scripts/local-gate.{ps1,sh}` passes with 0 errors.
- [ ] `/verify-change` by an agent that did not write the code: `PASS` or `PASS+NOTES`.
- [ ] Sibling callsites across the repo checked (if fixing a bug class).
