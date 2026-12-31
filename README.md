# Harness Starter Kit (v3.0 — Live-Loop Edition)

> **Self-evolving Harness Engineering template for AI coding agents** — fusing **Lauren Tan (`@poteto` / `pstack` / Dune Architecture)** principles with **live verification by an independent agent + 4-stage CI/Owner acceptance**.

Clone, click **Use this template**, or bootstrap directly into any Python / TypeScript / Fullstack repository so coding agents immediately obey path-based isolation, mechanical lints, pre-commit hooks, proof-first verification, and self-evolving rules from Day 1.

---

## Core Philosophy (The Inverted Trust Pyramid)

```text
  [1] Self-Explaining Paths & Architecture  (Strongest — make illegal states & imports impossible)
  [2] Strict Types, Lints, AST & Git Hooks  (Block bad ops before commit with actionable fix hints)
  [3] Review Proof, Not Code                (Live verification skills, failing->passing tests, blast-radius)
  [4] Concise Maps & Named Principles       (Weakest — AGENTS.md <= 80 lines, 24 steer-by-name principles)
```

> *"Assume every contributor is an agent that sees only the files it opened, copies the nearest example, and takes the shortest path that compiles. Design the repo so a change that looks right from one file is right for the whole repo."*

---

## 1. Self-Explaining Path Isolation (Directories Speak for Themselves)

Enforced mechanically across Python and TypeScript by [`harness/checks/check_architecture.py`](harness/checks/check_architecture.py) and [`configs/eslint.config.mjs`](configs/eslint.config.mjs):

```text
src/<app>/
├── contracts/          # Pure schemas, branded IDs, discriminated unions (ZERO I/O)
├── primitives/         # ONLY directory allowed to call raw audited sinks (atomic_io, pinned_db, safe-markdown, async-scope)
├── domain/             # Pure state machines & business logic (ZERO I/O, ZERO UI)
├── store/              # Persistence & external adapters (never imports features/entrypoints)
├── features/<name>/
│   ├── public.*        # ONLY cross-feature import surface
│   └── internal/       # Private implementation (cross-feature imports BLOCKED by ARCH-INTERNAL-01)
└── entrypoints/        # Thin HTTP / CLI / UI boundaries (*.server.* ↔ *.client.* isolated)
```

| Mechanical Rule | What It Blocks Automatically |
|---|---|
| `ARCH-INTERNAL-01` | Cross-feature imports into another feature's `internal/` or `_internal/` |
| `ARCH-BOUNDARY-01` | `*.client.*` / `client/` / `renderer/` ↔ `*.server.*` / `server/` / `store/` / `node:fs` leaks |
| `ARCH-PURE-01` | Any I/O, DB, HTTP, or adapter import inside `contracts/`, `domain/`, `*.pure.*`, `*_pure.py` |
| `ARCH-LAYER-01` | Upward DAG violations (`contracts < primitives < domain < store < features < entrypoints`) |
| `ARCH-NAME-01` / `ARCH-SIZE-01` | Junk-drawer filenames (`utils`, `helpers`, `common`, `misc`, `temp`) and >400-line god-files |
| `HYG-CMT-01` / `HYG-SUP-01` / `HYG-ANY-01` / `HYG-DEAD-01` | Unlinked `TODO`/`HACK`/`workaround` comments, bare `# noqa`/`@ts-ignore`/`eslint-disable`, TS `any`, commented-out code corpses |
| `HYG-EXP-01` / `HYG-PATH-01` | Expired `until:YYYY-MM-DD` on `harness-allow`; hardcoded personal machine paths (`C:\Users\...`, `/Users/...`, `/home/...`) |
| `TEST-CHEAT-01` / `TEST-CHEAT-02` | Unlinked skipped/disabled tests (`@pytest.mark.skip`, `it.skip`, `xit`) and tautologies (`assert True`, `expect(true).toBe(true)`) |
| `TEST-CHEAT-03` | PRs that change, remove, or disable an existing test without naming it and giving a reason in the **Test Integrity Audit** |
| `STACK-OBS-01` / `STACK-OBS-02` | Obsolete packages (`moment`, `request`, `react-scripts`, `tslint`, `node-sass`, `python-jose`, `nose`, `pycrypto`), legacy `.eslintrc.*`, and removed Python stdlib (`distutils`, `imp`, `optparse`, `pkg_resources`) |
| `PY-*` / `TS-*` | Non-atomic file writes, nested `pool.connection()`, `shell=True`/`cmd.exe /c`, timeout-less HTTP, naive `datetime.now()`, bare `except`, raw `innerHTML`, unvalidated `JSON.parse as T`, leaked `setInterval`, `console.log` |

---

## 2. Enforcement Profiles (Zero Over-Constraint — `@poteto` Daily Cadence)

Control strictness with one field in `harness/config.json` (`"profile": "lean" | "standard" | "strict"`):

| Profile | Best For | Hard Blockers (`exit 1`) | Soft Nudges (`WARN` / Off) |
|---|---|---|---|
| **`lean`** | Personal scripts, throwaway prototypes, Day-0 exploration | P0 safety (`PY-*`, `TS-*`), real boundary leaks (`internal/`, `client↔server`, `domain` I/O), obsolete stacks (`STACK-OBS-*`) | File size, `utils` names, WIP `TODO`s off |
| **`standard`** *(default)* | Everyday single-dev & small-team projects | All `lean` hard blockers + bare `# noqa`/`@ts-ignore`, TS `any`, dead code, expired `harness-allow` | File >500 lines, `utils` names, WIP `TODO`s print `WARN` (never choke local WIP commits) |
| **`strict`** | High-volume multi-developer production repos | Every rule including 400-line cap, `utils` ban, unlinked `TODO` ban, mandatory `until:YYYY-MM-DD` expiry | — |

- **`pre-commit`** stays fast and low-friction (hard boundaries + P0 safety + obsolete stacks only); comment/TODO hygiene runs before push (`local-gate` / `pre-push` / CI).
- **Fast Path**: Small, obvious edits need only real verification proof — save `/reframe-spec` and `/aicr` bug hunts for cross-module or risky changes.

## 3. Four-Stage Acceptance Workflow

```text
Stage 1: Understand & Scope     (/playbook, /understand, /reframe-spec, .harness/principles.md)
   ↓
Stage 2: Build & Self-Verify    (/tdd, /no-comments, .githooks/pre-commit, verify-<app>)
   ↓
Stage 3: Run It For Real        (scripts/local-gate.* runs the app + /verify-change by an agent that did not write it)
   ↓
Stage 4: CI/CD + Module Owner   (ci-gate, pr-evidence, live-verify, /pr-followup + CODEOWNERS + /correct / /evolve-rule graduation)
```

---

## 4. Quick Start

### Option A — Create a brand-new repository from this template
Click **Use this template** on GitHub, then activate git hooks and verify:

```powershell
# Windows (PowerShell)
git config core.hooksPath .githooks
.\scripts\local-gate.ps1
```

```bash
# macOS / Linux
git config core.hooksPath .githooks
./scripts/local-gate.sh
```

### Option B — Bootstrap into an existing or new repo (with optional screaming skeleton!)

```powershell
# Non-destructive install + activate .githooks + materialize Python/TS/Fullstack skeleton & strict configs
.\scripts\bootstrap.ps1 -Target C:\path\to\your-repo -Scaffold fullstack
```

```bash
./scripts/bootstrap.sh /path/to/your-repo --scaffold fullstack
```

**Existing codebase?** Accept today's violations once, then only *new* ones block hooks, `local-gate`, and CI:

```bash
python3 harness/checks/ratchet.py --record --allow-increase
```

Upgrading an older copy of this harness? Commit, run bootstrap again with `--upgrade` (`-Upgrade` on Windows), merge the settings it names, then run the command above once more: `useEffect`, raw timers and unlinked comments are now blocked, and the scanned folders grew.

**Teach the gate to run your app.** Product code cannot be pushed until `live_verify.command` in `harness/config.json` launches and checks the real app. Tell your agent to run `/create-verification-skill`.

Then simply tell your AI agent in plain words:
> *"我想做一个 XXX，带我走 `/kickoff` 从 0 启动。"*

`/kickoff` guides you step-by-step through scoping your MVP, checking open-source reuse, picking a modern stable stack (plus optional clickable prototypes), slicing into vertical milestones, and running `/new-project` + `verify-<app>` automatically.

### Option C — Point your AI agent at this repo in a fresh folder
Tell your agent:
> *"Bootstrap `https://github.com/jiaruihu984/harness-starter` into this repo (activate `.githooks`, run `local-gate`), then lead me through `/kickoff` to build X."*

*(Never just ask the agent to "read it mentally" — bootstrapping installs the physical `.githooks/pre-commit`, AST checks, and dual skills so guardrails actually execute.)*

---

## 5. What's Inside

- **Concise Entry Contracts**: [`AGENTS.md`](AGENTS.md) (≤80 lines), [`CLAUDE.md`](CLAUDE.md) (≤40 lines), [`.cursor/rules/harness.mdc`](.cursor/rules/harness.mdc)
- **Engineering Decision, Zero-Code-Reading & Subagent Rules**: [`.harness/engineering-workflow.md`](.harness/engineering-workflow.md) — Canonical Problem Variant First, Reuse Proven Open-Source First, Fit-for-Scale Engineering, Modern Mainstream Stack Only, Subagent Delegation/Isolation, Anti-Reward-Hacking Test Integrity, Irreversible/Paid Action Gate, Single-Source Contracts, and Reproducible `.env.example`/Lockfile Discipline.
- **Live Runtime Hooks** ([`.claude/settings.json`](.claude/settings.json)): `PreToolUse` dangerous-command & `.env` guard ([`danger_guard.mjs`](harness/guards/danger_guard.mjs)), instant `PostToolUse` check of files changed by an edit or a shell command, and process that follows the size of the change: no large write without a plan (`before_edit_hook.py`), a pause when it outgrows review (`session_change.py`), and `SessionStart`/`Stop` unverified-work gate (`stop_gate_hook.py`). The gate fails when any of them is switched off (`merge_hooks.py` switches them on). `pre-push` also refuses history rewrites from any tool.
- **Physical Git Hooks, Fast Inner Loop & Worktree Tools**: [`.githooks/pre-commit`](.githooks/pre-commit), [`.githooks/pre-push`](.githooks/pre-push), `scripts/local-gate.{ps1,sh} --fast` (sensors + project tests), and `scripts/worktree.{ps1,sh}` (`new` with dependency links, `audit`, safe `cleanup`).
- **Zero-Dependency Mechanical Sensors** ([`harness/checks/`](harness/checks/)):
  - `check_harness_integrity.py` · `check_architecture.py` · `check_comments_and_hygiene.py` · `check_stack_freshness.py` · `check_test_integrity.py` · `check_test_changes.py` · `check_diff_discipline.py` · `check_live_verify.py` · `check_live_verdict.py` · `check_decision_log.py` · `check_python_invariants.py` (incl. ReDoS) · `check_ts_invariants.mjs` (incl. ReDoS) · `post_edit_hook.py` · `stop_gate_hook.py` · `ratchet.py` · `selftest.py`
- **Strict Stack Configs** ([`configs/`](configs/)): `ruff.toml` (with `TID251` banned-api remediation), `pyrightconfig.json`, `eslint.config.mjs` (path-isolation `no-restricted-imports`), `tsconfig.strict.json`
- **Self-Explaining Skeletons** ([`templates/`](templates/)): runnable `python-skeleton/` and `ts-skeleton/` demonstrating every boundary cleanly
- **Self-Evolving Knowledge Base** ([`.harness/`](.harness/)):
  - `principles.md` (24 steer-by-name principles) · `playbooks/` (7 structured playbooks incl. `multi-slice.md` Matcha coordinator) · `memory/` (cross-session Markdown memory) · `ratchet-baseline.json` · `invariants.md` · `boundaries.md` · `pitfalls/01..09` · `evolution-log.md` · `templates/`
- **21 Dual-Synced Skills** (`.agents/skills/` & `.claude/skills/`):
  - `kickoff` · `playbook` · `understand` · `sharpen` · `reframe-spec` · `new-project` · `tdd` · `no-comments` · `weed` · `horizontal-sweep` · `no-prose` · `create-verification-skill` · `maintain-verification-skill` · `verify-change` · `pr-followup` · `pause-resume` · `blast-radius` · `benchmark-checklist` · `aicr` · `correct` · `evolve-rule`

---

## Inspiration & Credits

Engineered by combining production audit lessons with the public talks, essays, and open-source [`backnotprop/pstack`](https://github.com/backnotprop/pstack) methodology of **Lauren Tan (`@poteto`)** and OpenAI's Harness Engineering practices. Licensed under [MIT](LICENSE).
