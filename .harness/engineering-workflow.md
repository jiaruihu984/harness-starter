# AI Engineering Workflow & Decision Discipline

Read this alongside `.harness/principles.md` before planning, choosing dependencies, designing architecture, or delegating to subagents.

---

## 0. Point-and-Start Bootstrap Rule (When Starting a New Project)

If the user opens a fresh/existing repository and says *"read `harness-starter` and work by its rules"*:
- **Do NOT merely read the rules into chat memory.** Passive prose cannot run pre-commit hooks or AST sensors.
- **First bootstrap the harness physically** into the current repository (`scripts/bootstrap.ps1` / `scripts/bootstrap.sh`, optionally with `-Scaffold python|ts|fullstack`), verify `git config core.hooksPath .githooks`, record existing debt once if the repo already has code (see `AGENTS.md`, first adoption), run `scripts/local-gate.*`, and execute `/new-project` — THEN start feature work.

---

## 1. Recognize the Canonical Problem Variant First

Before inventing a custom algorithm, protocol, or state hack:
1. **Abstract the problem**: Ask *"What classic CS / systems / product engineering problem is this a variant of?"*
   - Examples: concurrent edit conflict → CAS / optimistic locking / CRDT; duplicate job execution → idempotency key + lease; broken stream resume → cursor/watermark; rate limiting → token bucket; complex multi-step UI → explicit finite state machine; partial file corruption → write-temp + fsync + atomic rename.
2. **Inspect proven solutions first**: Check how mature systems solve that canonical problem before adapting the simplest sound version to this repo.
3. Never hand-roll a fragile ad-hoc patch when a battle-tested pattern already exists.

---

## 2. Reuse Proven Open-Source First (Do Not Reinvent the Wheel)

Before writing non-trivial infrastructure (auth, JWT/crypto, HTML/Markdown sanitization, CLI arg parsing, schema validation, diffing, task queues, HTTP retries, date/timezone math, rich UI primitives):
1. **Search for mature, actively maintained open-source libraries or official SDKs** in the project's ecosystem.
2. **Default to reuse** when a well-maintained, widely adopted, permissively licensed library exists and fits the runtime footprint.
3. **Only hand-roll** when:
   - The need is genuinely trivial (< ~50 lines of pure, self-contained logic with zero security/protocol edge cases), OR
   - Existing libraries fail a concrete requirement (bundle size, zero-dependency constraint, license, security, platform).
4. State the reuse-vs-build rationale in one line in the task spec or PR summary.

---

## 3. Fit-for-Scale Engineering (No Over-Engineering, No Sloppy Shortcuts)

Before proposing a plan or writing architecture, explicitly declare the project's **actual scale & lifecycle tier**:
- **Tier A — Personal / Local CLI / Prototype**: Single user, local disk/SQLite, fast iteration, zero distributed infra.
- **Tier B — Team App / Single-Node Service**: Dozens–thousands of users, one clean backend + Postgres/managed DB, clean modular monolith.
- **Tier C — High-Scale / Multi-Tenant Production**: Strict SLA, horizontal scaling, formal concurrency/isolation guarantees.

Enforce **both** guardrails simultaneously:
- **Anti-Over-Engineering**: NEVER build Tier-C machinery (microservices, Kafka, Kubernetes, multi-region sharding, speculative plugin frameworks, 5-layer abstract factories) for a Tier-A personal tool or Tier-B modular monolith. Design clean **upgrade seams** (via `contracts/` and `store/`), not premature infrastructure.
- **Anti-Under-Engineering (No Sloppy Shortcuts)**: NEVER use brittle hacks or obsolete toy shortcuts just because a project is small (e.g., regex parsing HTML/SQL/YAML, lockless file overwrites, `any`-typed payload bags, polling timers where native events/SSE fit, copy-pasted business logic without boundaries). Small projects still deserve **clean modern fundamentals**.

---

## 4. Modern Mainstream Stack Only (Zero Obsolete Tech)

LLM training data lags reality. Never blindly default to outdated frameworks, APIs, or configs from memory:
1. **Verify freshness before choosing**: Before selecting a Day-1 stack or adding a major dependency, verify the **current stable major version, active maintenance, and official recommended setup** (via web/docs/package registry).
2. **Pick the ecosystem sweet spot**: Choose the stack that is **most widely adopted in industry today, battle-tested & stable, actively maintained, well-typed, and best matched to the problem**—neither abandoned legacy tech nor unstable week-old hype.
3. **Hard ban on obsolete dependencies & legacy configs** (mechanically checked by `harness/checks/check_stack_freshness.py` — `STACK-OBS-01` / `STACK-OBS-02`):
   - JS/TS banned legacy defaults: `react-scripts` (CRA), `moment`, `request`, `tslint`, `node-sass`, `enzyme`, `bower`, legacy `.eslintrc.*` (use ESLint flat config `eslint.config.*`), deprecated Webpack-4 boilerplate.
   - Python banned legacy defaults: `pkg_resources`, `distutils`, `optparse`, `imp`, `cgi`, `asyncore`, `asynchat`, `nose`, `pycrypto`, `six`, unmaintained `python-jose`, legacy `setup.py` when `pyproject.toml` applies.

---

## 5. Subagent Orchestration & Delegation Rules

Use subagents deliberately to improve quality and protect context—never recklessly:
1. **When to spawn subagents**:
   - **Read-only bulk exploration** (tracing large subsystems, reading logs/docs across many files) → keeps the main context clean (*Guard the Context Window*).
   - **Independent verification & review** (`/verify-change`, `/no-comments`, adversarial testing) → **Author ≠ Verifier**; never grade your own edits in the same biased context when a fresh subagent is available. **The owner has approved this subagent in advance**; if your session still forbids it, ask instead of skipping it.
   - **Parallel independent slices (`/swarm`)** or **competing high-stakes designs (`/arena`)**.
   - **Do NOT spawn subagents** for trivial 1–2 file lookups or tiny direct edits.
2. **Physical Isolation Before Parallelism** (*Separate Before Serializing Shared State*):
   - Parallel **writing** subagents MUST NEVER share a git working tree, branch, dev server port, or mutable scratch file. Give each writer its own isolated git worktree/branch or disjoint owned files.
   - Read-only explorers and verifiers may safely share the workspace.
3. **Mandatory 4-Field Delegation Contract**: Every subagent prompt MUST state:
   - Exact **owned scope / files** (and what it must NOT touch);
   - **Mode** (read-only vs write);
   - **Binary completion & proof condition** (what real command/evidence makes it done);
   - **Expected compact return format** (distilled facts with `file:line`, not raw log dumps).
4. **Trust Curve Before Fan-Out**: Never fan out many parallel coding agents until a single agent's verification loop (`local-gate` + tests/verify skill) is proven reliable—otherwise parallelism only multiplies slop.

---

## 6. Anti-Reward-Hacking & Test Integrity (Owner Reviews Proof, Not Code)

Assume the human owner does NOT read diffs line-by-line and trusts test results at face value:
1. **Never cheat tests green**: When a test fails, assume the product code is wrong. NEVER weaken assertions, delete failing tests, add unlinked `@pytest.mark.skip` / `it.skip` (`TEST-CHEAT-01`), write tautologies like `assert True` (`TEST-CHEAT-02`), or mock out the buggy core module just to pass CI.
2. **Mandatory Test-Diff Disclosure**: If an existing test genuinely contradicts a newly approved requirement, you MAY update it, but your final report / PR summary MUST surface a dedicated **Test Integrity Audit** section at the top listing every modified, weakened, skipped, or deleted test and why. CI refuses undisclosed test changes (`TEST-CHEAT-03`).

---

## 7. Irreversible, Paid & External Side-Effect Gate

Proceed autonomously on reversible local work (*Never Block on the Human*), but **ALWAYS stop, run `--dry-run` (or list exact blast radius), and ask explicit human confirmation BEFORE**:
- Destructive database/data operations (`DROP`, `TRUNCATE`, `migrate reset`, deleting/overwriting real user data outside scratch directories);
- Destructive git operations (`git push --force`, `git reset --hard`, deleting unmerged branches/tags);
- External communications or side effects (sending emails, Slack/Discord messages, posting public comments/issues/PRs to external repos, deploying to production);
- Metered/paid bulk compute or API runs (cloud GPU jobs, large LLM batch sweeps, billable cloud provisioning beyond trivial smoke runs).

`harness/guards/danger_guard.mjs` (Claude Code `PreToolUse`) and `.githooks/pre-push` (every tool) mechanically refuse the git, `rm`, and `.env` cases. Database, deploy, messaging, and paid operations are still enforced only by this rule.

---

## 8. Single Source of Truth for Contracts (Zero Manual Mirroring)

1. API request/response payloads, status enums, DB/config schemas, and error codes MUST have **one authoritative definition** (in `contracts/`, Pydantic, Zod, OpenAPI, or codegen)—never hand-copied in two places (e.g., backend Python + frontend TypeScript).
2. Whenever a contract field or enum changes, update and verify **every consumer** (backend, frontend, CLI, fixtures, tests) in the same atomic PR.

---

## 9. Reproducible Environment & Zero Hardcoded Machine Paths

1. **No hardcoded personal paths (`HYG-PATH-01`)**: Never embed OS-specific user paths (`C:\Users\...`, `/Users/...`, `/home/...`) or fixed colliding dev ports in source code. Use relative paths, `Path.home()`, config/env vars, or `tempfile`.
2. **`.env.example` Sync**: Register every new environment variable in `.env.example` with a safe placeholder and one-line explanation. Never read, print, or commit real `.env` secrets.
3. **One-Command Reproducibility**: Commit dependency lockfiles (`uv.lock`, `pnpm-lock.yaml`, `package-lock.json`) and provide deterministic dev fixtures so any fresh agent session can boot and verify the app with one command.
