# Pitfalls 05 — State Machines, Undo & Durable Workflows (`INV-05`)

> Read before adding fields to event-sourced records, writing `undo()` handlers, or editing durable workflow (`@DBOS.workflow` / Temporal / etc.) bodies.

### `PF-16` — Partial-Write Undo & Replay Dropping Metadata Fields
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Adding a field (`whole_write`, `page_write`, `hand_edit`, `feedback`, `summary_card`, `changed`) to a state record and updating only 1–2 write sites while forgetting sibling writers, partial-write `undo()` handlers, or event-log replay migration for historical events.
- **Why It Happens**: Stale metadata permanently locks subsequent undos (`written.job_id != expected`), resurrects obsolete UI followups, or breaks on pre-upgrade event replay when schema hash invalidates snapshots.
- **Safe Primitive**: Centralize state transitions in one helper; enforce an automated round-trip property test (`execute -> undo == before` on all metadata fields) across every registered executor, plus a backward-compat fixture test with pre-upgrade historical `undo` payloads.
- **Mechanical Sensor**: `harness/checks/test_templates/test_roundtrip_undo.py`.

### `PF-17` — Broad `except Exception:` Swallowing Workflow Framework Exceptions
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Catching `except Exception:` inside a durable workflow body or helper called from a workflow without first re-raising framework exceptions (e.g. `DBOSException` / `DBOSUnexpectedStepError`, which inherits from `Exception`, NOT `BaseException`!).
- **Why It Happens**: Replay divergence errors get silently converted into business `"failed"` status or `"SUCCESS"` workflow returns, corrupting persistent records and masking nondeterminism bugs.
- **Safe Primitive**: Re-raise framework/cancellation exceptions explicitly before any broad `except Exception:`, and wrap ALL external DB/time/random/I/O reads inside durable steps.
- **Mechanical Sensor**: `PY-ERR-01`.

### `PF-18` — Missing Domain Error Conversion (`@refuses`) & Mis-Scoped Attach Failures
- **Severity**: `L1 Major`
- **Anti-Pattern**: Running `model_validate` or `repo.commit` outside the executor's refusal boundary (leaking raw `WikiConflict`/`ValidationError`/`KeyError` as HTTP 500 and leaving ledger rows stuck in `approved`); marking an already-running workflow `failed` when a second client's idempotent attach enqueue hits a transient error.
- **Safe Primitive**: Decorate every executor method uniformly; only mark a run failed on enqueue error when the caller actually created it (`created=True`) or verified it is not active.
