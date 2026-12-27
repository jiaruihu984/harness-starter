# Architecture Boundaries & Safe-API Routing Table

Customize `harness/config.json` to match your project's module names. The mechanical checkers read `harness/config.json` directly so architecture boundaries stay enforced in CI.

## 1. Layered Dependency DAG (No Upward / Cross-Cutting Imports)

```text
contracts / schemas  (pure data types, zero I/O, zero domain logic)
        ^
domain / core        (pure state machines, planners, parsers, validators)
        ^
store / adapters     (DB SQL, atomic file I/O, HTTP/LLM clients — no domain/service imports)
        ^
application / flows  (orchestration, transactions, durable workflows)
        ^
service / ui         (HTTP routes, CLI entrypoints, frontend views & controllers)
```

- **Hard rule**: Lower layers MUST NEVER import upper layers (e.g., `store` must never import `service` or `domain` privacy orchestration; pass data/predicates down or put shared primitives in `contracts`/`store`).

## 2. Banned Raw APIs → Single Safe Primitive

Do NOT scatter ad-hoc implementations. Route all calls through one audited primitive:

| Concern | Banned Raw Call (Flagged by AST Sensor) | Single Safe Primitive (Use Instead) |
|---|---|---|
| Python DB checkout | `pool.connection()` inside transaction-aware services | `pinned.connection(pool)` / `pinned.snapshot(pool)` / `pinned.transaction(pool)` |
| Python file overwrite | `Path.write_text()`, `Path.write_bytes()`, `open(..., "w")` on user/state files | `atomic_write(path, data, lock_path=...)` (`mkstemp` + `fsync` + `os.replace`) |
| Python subprocess | `subprocess.*(..., shell=True)`, `os.system()`, `cmd.exe /c` string concat | `subprocess.run([exe, *args], shell=False, timeout=...)` |
| Python HTTP requests | `httpx.*` / `requests.*` / `urllib.request.urlopen` without `timeout=` | Shared HTTP client with explicit `(connect, read)` timeout & SSRF guard |
| Python broad catch | `except Exception:` in workflow / transaction code without re-raising framework/cancel errors | Catch specific domain errors, or explicitly re-raise `Cancel/FrameworkException` first |
| TS HTML / Markdown | `.innerHTML =`, `.outerHTML =`, `insertAdjacentHTML`, raw `MarkdownRenderer.render` | `renderSafeMarkdown(...)` (detached doc + DOMPurify + remote-media strip) or `textContent` |
| TS persistent store | Direct `plugin.saveData(...)` from scattered modules | Serialized `store.update(mutator)` queue |
| TS notifications / timers | Raw global `ewNotice(...)` / `new Notice(...)` or untracked `setInterval(...)` | `scope.notice(...)` / `scope.setInterval(...)` bound to `AccountScope` / `ViewScope` |

## 3. Escape Hatch Protocol

If a low-level module legitimately implements one of the safe primitives above:
- Add its path to `allowed_paths` in `harness/config.json`, **OR**
- Annotate the exact line with `# harness-allow: <RULE_ID> -- <concrete reason>` (Python) or `// harness-allow: <RULE_ID> -- <concrete reason>` (TypeScript).
- Bare suppressions without `-- <reason>` are rejected by the sensor.
