# Pitfalls 02 — DB Connection Pools, Transactions & Lock Ordering (`INV-02`)

> Read before modifying any DB transaction, repository, advisory lock, background worker, or executor.

### `PF-05` — Nested `pool.connection()` Self-Deadlock
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Holding Conn #1 in `with pinned.transaction(pool):` (or `wiki_transaction` / `user_writer`) and calling a helper that opens raw `with pool.connection():` (Conn #2), or holding `pinned.transaction(pool)` when a downstream repo checks `wiki_is_pinned(pool)` and falls back to raw `pool.connection()`.
- **Why It Happens**: Under `max_size` concurrent writers, every thread holds Conn #1 and blocks forever waiting for Conn #2 (`PoolTimeout`).
- **Safe Primitive**: Always use `pinned.connection(pool)` inside transaction-aware services; enforce `max_size=1` in integration tests so any nested checkout fails immediately.
- **Mechanical Sensor**: `PY-DB-01`, `harness/checks/test_templates/test_db_single_conn_pool.py`.
- **Horizontal Grep**: `rg '\.connection\(' src/`

### `PF-06` — Long I/O Inside Transactions or Advisory Locks
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Calling LLMs, HTTP endpoints, `embed_query`/`embed_documents` (GPU lock), headless browsers (`Playwright`), or subprocesses while holding a DB connection, open transaction, or advisory lock — OR catching `Conflict` inside a lazy transaction and retrying the LLM call without first closing/releasing the opened transaction and lock.
- **Why It Happens**: Savepoint rollback in Postgres does **not** release `pg_advisory_xact_lock`; holding connections across 10–60s network/GPU calls starves the entire pool and freezes user writes.
- **Safe Primitive**: Strict 3-phase pattern: `(1) short read snapshot -> close conn` → `(2) external I/O with zero DB locks` → `(3) short optimistic-locked commit (release tx fully before any retry)`.
- **Mechanical Sensor**: `PY-NET-01`.

### `PF-07` — Cross-Layer & AB-BA Lock-Order Inversions
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Acquiring Postgres advisory/row locks and then acquiring an in-process Python `RLock` (while another thread holds that `RLock` and commits to Postgres — undetectable by Postgres!), or acquiring locks in inverse order across two flows (e.g. `A -> B` vs `B -> A`).
- **Why It Happens**: Postgres deadlock detector cannot see in-process mutexes; inconsistent lock orders cause permanent hangs under load.
- **Safe Primitive**: Document one strict global lock DAG (`memory < wiki < session < action < settings`); never acquire in-process locks while holding a DB transaction; defer callbacks to `after_commit` **after** returning the DB connection to the pool (`run_callbacks` outside `with pool.connection():`).
- **Horizontal Grep**: `rg 'xact_lock|try_xact_lock|FOR UPDATE|FOR SHARE|after_commit|on_commit' src/`

### `PF-08` — Swallowing SQL Errors Inside an Outer Transaction Without a Savepoint
- **Severity**: `L1 Major`
- **Anti-Pattern**: Wrapping a best-effort SQL write inside `try: ... except Exception: log.exception(...)` when an outer Postgres transaction is active, without `with savepoint():`.
- **Why It Happens**: Postgres puts the connection into `InFailedSqlTransaction`; swallowing the error lets execution continue and causes the outer commit to fail/roll back the entire operation.
- **Safe Primitive**: Move best-effort side effects into `after_commit`, or explicitly wrap in `with conn.transaction():` (savepoint).
