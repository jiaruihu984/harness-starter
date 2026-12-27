# Pitfalls 06 — Frontend Async Scopes, Streams & Lifecycle (`INV-06`)

> Read before modifying any controller, view, modal, watcher, SSE/HTTP transport, or desktop tray helper.

### `PF-19` — Post-`await` Account-Switch & View-Dispose Leaks
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Checking `sameAccount()` before `await`, or forgetting to re-check inside `.catch()` / `setTimeout` / `onBuild` / `openPageRow` / `assistantSend` callbacks; calling `leave()` on dispose while skipping `watchers`-owned SSE streams; leaving `Sortable` / listeners / `.ew-layer` DOM nodes alive on close.
- **Safe Primitive**: Bind every async call, timer, SSE stream, and toast to an explicit `AccountScope` / `ViewScope` (`AbortController` + generation token); `dispose()` aborts ALL streams unconditionally and silences all scoped callbacks.
- **Mechanical Sensor**: `TS-UI-01`, `TS-ASYNC-01`, `harness/checks/test_templates/async_scope.test.ts`.

### `PF-20` — Destructive Pre-Commit Token Deletion & Unmount-Induced Shared-State Lock
- **Severity**: `L0 Blocker`
- **Anti-Pattern**:
  1. Deleting a modal confirmation ticket (`this.limited.delete(slug)`) **before** `await api.putFile(...)` succeeds — any transient 5xx breaks Retry permanently.
  2. Returning early on block unmount (`if (stopped) return;`) **before** clearing `answering = false` / `sending = null` on a **session-scoped shared state map** — locking the UI permanently for the whole session.
- **Safe Primitive**: Mutate/consume confirmation tickets only on terminal success/conflict (not before network I/O); separate `sameAccount` (data-state cleanup ALWAYS runs) from `!viewUnmounted` (DOM repaint only).

### `PF-21` — Node 20+ `AggregateError`, SSE Stalls & Single-Item Cursor Stalls
- **Severity**: `L0 Blocker`
- **Anti-Pattern**:
  1. Checking `reason?.syscall === "connect"` without handling Node 20+/Electron `AggregateError` (`syscall: undefined`, sub-errors in `reason.errors`) — breaks `localhost` offline detection and auto-resend!
  2. Destroying idle SSE sockets with plain `new Error("stream stalled")` instead of `DOMException(..., "TimeoutError")`, or forgetting to `abort()` SSE sockets on terminal `done`/`error`/malformed frames.
  3. Holding back a global sync cursor (`feed.seq`) indefinitely because 1 single item failed/is edited → infinite polling & API hammering loop.
- **Safe Primitive**: Recursively unwrap `AggregateError.errors`; classify idle timeouts via `DOMException("TimeoutError")`; always `stop.abort()` on terminal frames; isolate stuck items into a persisted per-item exponential-backoff queue so the global cursor advances.
