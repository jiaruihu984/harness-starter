# Self-Explaining Path Isolation & Safe-API Routing

**Core Rule (`@poteto` / Dune Architecture)**: *"The codebase is the agent's largest prompt."* Do not rely on prose to explain boundaries—encode runtime, trust, privacy, and encapsulation boundaries directly into **directory and file names**, then block violations mechanically via `harness/checks/check_architecture.py` and `configs/`.

## 1. Self-Explaining Directory DAG (Enforced by `ARCH-LAYER-01`)

```text
src/<app>/
├── contracts/          # Rank 0: Pure schemas, discriminated unions, branded IDs (ZERO I/O)
├── primitives/         # Rank 1: Single audited low-level sinks (atomic_io, pinned_db, safe-markdown, async-scope)
├── domain/             # Rank 2: Pure state machines & business rules (ZERO I/O, ZERO UI)
├── store/              # Rank 3: DB SQL, file/HTTP/LLM adapters (calls contracts + primitives)
├── features/           # Rank 4: Autonomous vertical business slices
│   └── <feature>/
│       ├── public.*    #   ONLY public import surface for other features / entrypoints
│       └── internal/   #   Private implementation (cross-feature imports BLOCKED by ARCH-INTERNAL-01)
└── entrypoints/        # Rank 5: Thin HTTP routes, CLI parsers, UI views (validate once at boundary)
```

- **Hard DAG Rule**: Lower-rank directories MUST NEVER import higher-rank directories (`contracts < primitives < domain < store < features < entrypoints`).
- **No Junk Drawers (`ARCH-NAME-01`)**: Never create `utils.*`, `helpers.*`, `common.*`, `misc.*`, `temp.*`, or `stuff.*`. Put code in its real domain layer or `features/<name>/internal/`.
- **No God-Files (`ARCH-SIZE-01`)**: Keep source files ≤ 400 lines (`harness/config.json: architecture.max_source_lines`).

## 2. Path & Filename Suffix Isolation (Enforced by `ARCH-BOUNDARY-01` & `ARCH-PURE-01`)

| Path / Suffix | Self-Explaining Meaning | Mechanically Blocked Imports |
|---|---|---|
| `*/features/<X>/internal/*` or `_internal/*` | Private to feature `<X>` | Any import from outside `features/<X>/` (`ARCH-INTERNAL-01`) |
| `client/`, `renderer/`, `ui/`, `*.client.*`, `*_client.py` | Untrusted / browser / renderer runtime | `server/`, `*.server.*`, `main-process/`, `store/`, `node:fs`, `node:child_process`, DB drivers (`ARCH-BOUNDARY-01`) |
| `server/`, `main-process/`, `*.server.*`, `*_server.py` | Privileged server / main process | `client/`, `*.client.*`, `renderer/`, `react-dom`, `obsidian` (`ARCH-BOUNDARY-01`) |
| `contracts/`, `domain/`, `*.pure.*`, `*_pure.py` | Pure deterministic logic | `os`, `subprocess`, `pathlib`, `httpx`, `requests`, `sqlalchemy`, `sqlite3`, `node:fs`, `store/`, `entrypoints/` (`ARCH-PURE-01`) |
| `primitives/*` | Audited dangerous-API quarantine | Only `primitives/` (or explicit `allowed_paths`) may call raw banned sinks below |

## 3. Banned Raw APIs → Single Safe Primitive in `primitives/`

| Concern | Banned Raw Call (Blocked by Sensor) | Single Safe Primitive (Use Instead) |
|---|---|---|
| Python DB checkout | `pool.connection()` outside pinned helper (`PY-DB-01`) | `primitives/pinned_db.py` (`pinned.connection/snapshot/transaction`) |
| Python file overwrite | `write_text`, `write_bytes`, `open(..., "w")` (`PY-FILE-01`) | `primitives/atomic_io.py` (`mkstemp` + `fsync` + `os.replace`) |
| Python subprocess | `shell=True`, `os.system()`, `cmd.exe /c` (`PY-SEC-01`) | `subprocess.run([exe, *args], shell=False, timeout=...)` |
| Python HTTP / time | `httpx`/`requests` without `timeout=` (`PY-NET-01`), naive `datetime.now()` (`PY-TIME-01`) | Shared HTTP primitive with timeout; `datetime.now(timezone.utc)` |
| Python broad catch | Bare `except:` or silent `except Exception: pass` (`PY-ERR-01`) | Catch specific domain errors; re-raise cancel/workflow errors |
| TS HTML / Markdown | `.innerHTML =`, `insertAdjacentHTML`, raw `MarkdownRenderer` (`TS-XSS-01/02`) | `primitives/safe-markdown.ts` or `textContent` |
| TS persistence / async | Scattered `.saveData()` (`TS-STORE-01`), untracked `setInterval` (`TS-ASYNC-01`), global `Notice` (`TS-UI-01`) | `primitives/serialized-store.ts` / `primitives/async-scope.ts` |
| TS types & logging | `JSON.parse(...) as T` (`TS-TYPE-01`), `as any` (`HYG-ANY-01`), `console.log` (`TS-LOG-01`) | `unknown` + boundary schema parse; structured logger |

## 4. Expiring Escape Hatch Protocol (Enforced by `HYG-EXP-01`)

Temporary exceptions are allowed ONLY inline with a concrete reason AND an expiry date:
- Python: `# harness-allow: <RULE_ID> until:YYYY-MM-DD -- <concrete reason>`
- TypeScript: `// harness-allow: <RULE_ID> until:YYYY-MM-DD -- <concrete reason>`
- Missing reasons, missing expiry dates, or expired dates automatically fail `pre-commit` and CI.
