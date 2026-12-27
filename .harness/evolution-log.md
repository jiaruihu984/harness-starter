# Rule Evolution Ledger

> Every real bug or L0/L1 AICR finding follows this lifecycle:
> `REPORTED` → `SIBLING_SWEPT` → `PITFALL_RECORDED` → `MECHANICAL_ENFORCED` (or `PRUNED` when obsolete).
> Never leave a recurring lesson trapped as unverified prose.

| Date | Rule / Pitfall ID | Origin (Bug / MR) | Bug Class | Enforcement Graduated To | Status |
|---|---|---|---|---|---|
| 2026-12-27 | `INV-01` / `PY-FILE-01` / `TS-STORE-01` | Seeded from 4-round production audit | User file overwrite & lockless `.env`/`data.json` writes | `harness/checks/check_python_invariants.py`, `check_ts_invariants.mjs` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-02` / `PY-DB-01` | Seeded from 4-round production audit | Nested `pool.connection()` self-deadlocks & lock-order inversions | `check_python_invariants.py`, `test_templates/test_db_single_conn_pool.py` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-03` | Seeded from 4-round production audit | Opt-in privacy/forget endpoint & split-snapshot TOCTOU leaks | `test_templates/test_route_policy_matrix.py`, `aicr` rubric | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-04` / `PY-SEC-01` / `TS-XSS-01..02` | Seeded from 4-round production audit | `\x00` NUL bytes, LZMA zip-bomb, 0-click HTML/remote-media XSS, `cmd.exe` injection | `check_python_invariants.py`, `check_ts_invariants.mjs`, `test_templates/test_parser_fuzz_invariants.py` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-05` / `PY-ERR-01` | Seeded from 4-round production audit | Partial-write undo field loss & broad `except Exception:` swallowing framework errors | `check_python_invariants.py`, `test_templates/test_roundtrip_undo.py` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-06` / `TS-UI-01` / `TS-ASYNC-01` | Seeded from 4-round production audit | Post-`await` account-switch leaks, SSE stall/leak, shared-state lock on unmount | `check_ts_invariants.mjs`, `test_templates/async_scope.test.ts` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-07` | Seeded from 4-round production audit | Base64 token inflation, active-turn `echo` strip, θ-dependent eval targets | `.harness/pitfalls/07-llm-multimodal-and-eval-integrity.md`, `aicr` rubric | `PITFALL_RECORDED` |
| 2026-12-27 | `INV-08` / `ARCH-*` | Harness v2 (`@poteto` path isolation) | Cross-feature `internal/` leaks, `client`/`server` & `*.pure.*` leaks, junk-drawer `utils` & >400-line god-files | `harness/checks/check_architecture.py`, `configs/eslint.config.mjs`, `templates/` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-09` / `HYG-*` / `PY-TIME-01` / `TS-TYPE-01` | Harness v2 (`@poteto` Comment Sicko & `/correct`) | Workaround comments, bare `# noqa`/`@ts-ignore`, TS `any`, dead code, unexpiring `harness-allow`, naive `datetime.now()`, `JSON.parse as T` | `harness/checks/check_comments_and_hygiene.py`, `configs/ruff.toml`, `.githooks/pre-commit` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-10` / `STACK-OBS-01..02` | Harness v2.1 (AI decision & subagent workflow) | Obsolete stacks/packages/configs, reinvented wheels, over/under-engineering mismatch, undisciplined subagent delegation | `harness/checks/check_stack_freshness.py`, `.harness/engineering-workflow.md`, `reframe-spec`, `new-project`, `aicr` | `MECHANICAL_ENFORCED` |
| 2026-12-27 | `INV-11` / `TEST-CHEAT-01..02` / `HYG-PATH-01` | Harness v2.3 (Zero-code-reading owner contract) | Test weakening/skipping/tautology reward-hacking, irreversible unconfirmed ops, duplicated multi-source contracts, hardcoded personal paths & missing `.env.example` | `harness/checks/check_test_integrity.py`, `check_comments_and_hygiene.py`, `.harness/engineering-workflow.md`, `aicr`, `PULL_REQUEST_TEMPLATE.md` | `MECHANICAL_ENFORCED` |
