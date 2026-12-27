---
name: horizontal-sweep
description: Perform a repo-wide horizontal audit organized by bug class / invariant (rather than per-module browsing), enumerating every callsite of a risky surface and outputting a Coverage Matrix plus 100% live-source-verified findings.
---

# Horizontal Sweep (`/horizontal-sweep`)

Module-by-module reviews miss sibling bugs scattered across the codebase. A horizontal sweep picks **1–3 cross-cutting bug classes** and exhaustively enumerates every callsite across the entire repository.

## Standard Sweep Classes (from `.harness/invariants.md`)

1. **User File Writes & Persistence** (`INV-01`): grep all `write_text`, `write_bytes`, `open(..., "w")`, `replace`, `unlink`, `saveData`, `vault.modify/create/rename/trash` — check atomicity, locks, `fsync`, conflict/hand-edit protection, and Windows paths.
2. **DB Pool, Locks & I/O-in-Tx** (`INV-02`): grep all `.connection(`, `transaction`, `xact_lock`, `FOR UPDATE`, `after_commit`, `on_commit` — check nested checkouts, lock-order DAG inversions, LLM/HTTP/GPU/browser I/O inside transactions, and callbacks running before connection release.
3. **Privacy / Auth / Forget Isolation** (`INV-03`): enumerate ALL HTTP routes, SSE streams, exports, and background miners — verify opt-out guards, single `REPEATABLE READ` snapshots, provenance completeness, and undo safety.
4. **Untrusted Input, Parsers & XSS** (`INV-04`): enumerate ALL parsers/fetchers/tools and ALL HTML/Markdown/shell sinks — check `\x00` stripping, decompression bounds, `renderSafeMarkdown`, and `shell=False`.
5. **State Machine, Undo & Workflow Determinism** (`INV-05`): enumerate ALL record mutations (`model_copy`), `undo()` handlers, and durable workflow bodies — check metadata restoration, historical row compatibility, step isolation, and `except Exception:` re-raising.
6. **Frontend Async Scopes & Streams** (`INV-06`): enumerate ALL `await` boundaries, SSE/HTTP clients, timers, listeners, modals, and `dispose()` methods — check account-switch/unmount guards, terminal-frame `abort()`, `AggregateError` handling, and shared-state cleanup.

## Execution Rules

1. **Strictly read-only** during discovery; **never read `.env`**.
2. Start with exhaustive `rg` / `git grep` to build a complete **Coverage Matrix** (Surface / Callsites / Verdict `Clean | Defect`).
3. Verify EVERY finding directly in live source with exact `file:line`, concrete trigger path, actual vs expected impact, and minimal fix.
4. Suppress speculative or unverified claims (Confidence >= 80 required).
5. End with a prioritized fix wave plan and `/evolve-rule` graduation recommendations.
