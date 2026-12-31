# AGENTS.md — Repository Map & Operating Contract

> **Keep under 80 lines.** Progressive-disclosure map only — enforce rules in paths, types, lints, and hooks, not long prose (`/no-prose`).

## Point-and-Start & Zero-to-One Entry Rule
- **New/blank repo pointed here**: Bootstrap first (`scripts/bootstrap.{ps1,sh}`, activate `.githooks`) so mechanical gates and hooks actually run—never rely on passive reading alone.
- **Existing codebase, first adoption only**: right after bootstrap, run `python3 harness/checks/ratchet.py --record --allow-increase` ONCE yourself (Windows: `python`) to accept pre-existing violations, commit `.harness/ratchet-baseline.json`, and tell the owner how many were accepted. After that, NEVER use `--allow-increase` to get a gate green: fix the new violation instead.
- **Starting from a rough idea ("我想做一个...", "从 0 启动")**: Automatically enter **`/kickoff`** — guide the user in plain language through Step 1 (MVP cut, scale tier, observable done criteria) → Step 2 (open-source check, modern stack, optional prototypes) → Step 3 (vertical slices) BEFORE writing production code.

## Light-Touch Cadence (`@poteto` Real Daily Workflow — Do Not Over-Constrain)
- **Size decides, not the owner's reminders**: judge the size BEFORE coding. Small: just do it. From about 4 product files or 100 lines, or for a new feature: search for existing solutions first, settle `.harness/tasks/<id>/plan.md` (Goal, Existing solutions, Slices, Not doing), tell the owner, then build slice by slice; throwaway prototypes go in `prototypes/`; `/verify-change` before "done". Above 15 files or 600 lines uncommitted: stop and ask. Claude Code hooks enforce this (`session_change.py`); elsewhere, do it unprompted.
- **Fast Path (small/obvious edits & prototypes)**: Just implement cleanly and run real verification proof. Do **NOT** force `/reframe-spec`, multi-agent ceremonies, 6-layer folder splits on small tools, on tiny changes.
- **Full Path (cross-module features, persistence/auth/concurrency, team PRs)**: Use search for existing solutions first, then `/playbook` → `/reframe-spec` (or runnable prototype) → `/no-comments` → `scripts/local-gate.{ps1,sh}` → `/verify-change` → PR + `/pr-followup` → Owner.
- **Start small, grow via `/correct`**: Highest-ROI Day-1 move is `/create-verification-skill` (let AI verify live). Switch `harness/config.json: profile` between `lean` (prototypes), `standard` (default: hard boundaries block, size/TODO warn), and `strict` (high-volume prod repos).

## Inverted Trust Pyramid & Decision Discipline (`.harness/engineering-workflow.md`)
1. **Path & Architecture Boundaries** (`contracts < primitives < domain < store < features/<x>/{public,internal} < entrypoints`; isolate `*.client.*`/`*.server.*`/`*.pure.*`; rules activate only for paths you actually create).
2. **Live Hooks & Mechanical Sensors** (`.claude/settings.json` runs `danger_guard.mjs` before tool calls, `post_edit_hook.py` after each edit or shell command, and `stop_gate_hook.py` before stopping; `pre-commit` enforces `ratchet.py` + `DIFF-TEST-01`/`DIFF-ASSERT-01`; no `useEffect`, raw timers or unlinked comments in product code: `TS-EFFECT-01`, `TS-TIMER-01`, `HYG-CMT-02`).
3. **Review Proof, Not Code** — `local-gate` runs the real app (`LIVE-VERIFY-01`); a PR or a direct push to the main branch needs a PASS from an agent that did not write the code (`LIVE-VERDICT-01`). Never write your own verdict.
4. **Engineering Hygiene** — Identify canonical problem variants first; reuse mature open-source before rolling custom infra; match real scale (no 100k-QPS over-engineering, no brittle toy hacks); verify current stable stack (`STACK-OBS-01/02`); isolate parallel writing subagents and keep Author ≠ Reviewer.

## Progressive Disclosure Map
- **Workflow & Subagent Rules**: `.harness/engineering-workflow.md` | **24 Steer-by-Name Principles**: `.harness/principles.md`
- **Cross-Session Memory**: `.harness/memory/project-context.md` | **Ratchet Debt Baseline**: `.harness/ratchet-baseline.json`
- **Task Playbooks (8)**: `.harness/playbooks/` (incl. `multi-slice.md`, `worktree-cleanup.md`) | **Invariants & Boundaries**: `.harness/invariants.md`, `.harness/boundaries.md`
- **Self-Evolving Pitfalls**: `.harness/pitfalls/01..09`, `.harness/evolution-log.md` | **Strict Configs & Skeletons**: `configs/`, `templates/`

## Verification & Skills
- **Fast inner loop**: `.\scripts\local-gate.ps1 -Fast` | `./scripts/local-gate.sh --fast` (**Full pre-push**: drop `-Fast`/`--fast`)
- **Worktrees**: `.\scripts\worktree.ps1 -Action new|audit|cleanup` | `./scripts/worktree.sh new|audit|cleanup`
- **Daily 4 skills**: `kickoff` (guided 0→1 idea-to-MVP launch), `playbook` (route multi-step work), `verify-change` (independent live acceptance), `correct` (graduate any mistake that happens twice).
- **Long work**: `pause-resume` ("先停一下" / "接着上次做"), `pr-followup` (failing checks and comments), `maintain-verification-skill` (keep the feature map true).
- **On-demand toolbox** (`.agents/skills/` & `.claude/skills/`): `new-project`, `create-verification-skill`, `understand`, `sharpen`, `reframe-spec`, `tdd`, `no-comments`, `weed`, `horizontal-sweep`, `aicr` (bug hunt for risky code), `blast-radius`, `benchmark-checklist`, `evolve-rule`, `no-prose`.
- **Hard Ground Rules (Zero-Code-Reading Owner Contract)**:
  - **No Test Cheating (`TEST-CHEAT-01/02`)**: Never weaken/skip/delete failing tests or mock core logic to pass; highlight any modified test at the top of your summary. CI (`TEST-CHEAT-03`) fails until the PR's **Test Integrity Audit** names every changed test file and removed test with the real reason; `local-gate` prints the lines to paste.
  - **Irreversible / Paid / External Gate**: ALWAYS `--dry-run` and ask confirmation before destructive DB/data/git ops (`force-push`, `reset --hard`), external messages/deploys, or bulk paid API/GPU runs.
  - **Blocked commands (`danger-guard`)**: force-push, `reset --hard`, `clean -f`, `--no-verify`, root-level `rm -r`, and `.env` reads are refused by `.claude/settings.json` + `.githooks/pre-push`. Never work around a block or edit the guard to pass; ask the owner to run it.
  - **Single-Source Contracts & Reproducible Env**: Define API/enum/config schemas in one source (`contracts/`); register every new env var in `.env.example`; ban hardcoded machine paths (`HYG-PATH-01`); never read/print/commit `.env` or secrets.
  - Never merge on your own unverified verdict.
