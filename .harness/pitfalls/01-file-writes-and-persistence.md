# Pitfalls 01 — User File Writes, Overwrites & Persistence (`INV-01`)

> Read before modifying any file writer, config persister (`.env`, `data.json`, `state.json`), sync engine, backup/restore tool, or cache serializer.

### `PF-01` — Non-Atomic / Lockless Config & State Writes
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Using `Path.write_text()`, `open(..., "w")`, `NamedTemporaryFile` without `os.fsync()`, or fixed `.tmp` filenames without a cross-process file lock (`.lock`) across all writers of the same file (`.env`, `data.json`, `state.json`, precompiled cache `.cwasm`, `postgresql.conf`).
- **Why It Happens**: Power loss after rename truncates unfsynced files to 0 bytes; two concurrent processes writing a fixed `.tmp` filename corrupt each other's output; one lockless writer calling `write_atomic` that cleans `*.part` deletes another writer's active temp file.
- **Safe Primitive**: One shared `atomic_write(path, data, lock_path=...)` using `file_lock` + `tempfile.mkstemp(dir=path.parent)` + `flush()` + `os.fsync(fd)` + `os.replace()` + `finally: unlink(missing_ok=True)`.
- **Mechanical Sensor**: `PY-FILE-01`.
- **Horizontal Grep**: `rg '\.(write_text|write_bytes)\(|NamedTemporaryFile|open\([^)]*["\']w' src scripts`

### `PF-02` — Unserialized Frontend Store / Mutate-After-Save Clobber
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Calling `await plugin.saveData(snapshot)` before updating in-memory `this.data`, while background tasks asynchronously call `plugin.saveData(this.data)`.
- **Why It Happens**: Background writes persist the stale pre-switch `this.data` on top of the newly written snapshot, reverting settings/folder switches or reintroducing dropped baselines; concurrent `fs.writeFile` on Windows also risks `EBUSY` / partial JSON.
- **Safe Primitive**: Serialize ALL persistence through one Promise-chained `store.update((draft) => ...)` with atomic rollback on write failure.
- **Mechanical Sensor**: `TS-STORE-01`.
- **Horizontal Grep**: `rg '\.saveData\('`

### `PF-03` — Silent Clobber of Legacy / Hand-Edited / Markerless User Files
- **Severity**: `L0 Blocker`
- **Anti-Pattern**: Returning `"none"` (meaning "no edit, safe to overwrite") for an unrecognized/legacy version (`v1`) of a hand-edited user file, or initializing `baseBody = ""` for a markerless user file while skipping unchanged fields with `if (next === prev) continue`.
- **Why It Happens**: Unhandled formats silently fall through to the "no conflict" happy path and wipe custom sections or hand edits.
- **Safe Primitive**: Fail closed (`{ kind: "unsafe" }`) on any edited legacy/ambiguous format; preserve original document content verbatim outside managed markers.
- **Horizontal Grep**: `rg 'kind:\s*"none"|accepted\s*[:=]'`

### `PF-04` — Identity Key Split & Windows Path Collisions
- **Severity**: `L1 Major`
- **Anti-Pattern**: Changing `serverUrl` (e.g. local port fallback) without re-keying account-scoped persisted maps; moving `notesFolder` without resetting sync cursors/known-page sets; using case-sensitive path checks or omitting Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`, multi-dot `CON.v2.pdf`, `>240` char paths).
- **Safe Primitive**: Single normalized path validator enforcing Windows reserved names, length cap, and case-insensitive collision checks; single identity migration helper whenever `(serverUrl, userId)` or root folder changes.
