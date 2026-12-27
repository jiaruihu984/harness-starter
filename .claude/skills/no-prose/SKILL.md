---
name: no-prose
description: Context hygiene and anti-slop cleanup inspired by @poteto /no-prose. Prunes stale task specs, bloated markdown rules, misleading/workaround comments, and graduates prose warnings into mechanical checks or deletes them.
---

# No-Prose Context Hygiene (`/no-prose`)

> **The codebase itself is the AI's largest prompt.** Stale specs, bloated rules, and comments explaining temporary hacks teach future agents to copy bad patterns and dilute attention.

## Audit & Cleanup Checklist

### 1. Check Doc & Entrypoint Bloat
- Verify `AGENTS.md` <= 80 lines and `CLAUDE.md` <= 40 lines (`python harness/checks/check_harness_integrity.py`).
- Check `.harness/tasks/`: archive or delete every spec whose PR has already merged.
- Inspect `.harness/invariants.md` and `.harness/pitfalls/`:
  - Any prose rule that can be expressed as an AST check, lint rule, type constraint, or test → **graduate it via `/evolve-rule`** and shrink the prose to a 1-line pointer.
  - Any rule for deleted features or obsolete workarounds → **delete it** and mark `PRUNED` in `.harness/evolution-log.md`.

### 2. Hunt Codebase Slop That Misleads AI
Scan changed or target directories for patterns AI loves to imitate:
- **Redundant narrating comments** (`# increment counter`, `// set loading to true`) → delete; keep only non-obvious *why* invariants.
- **Workaround / hack comments** (`TODO: temp fix`, `setTimeout(..., 150) to wait for DOM`) → fix the root cause or track in an issue so AI stops copying the hack.
- **Duplicate parallel helpers** (e.g., 3 slightly different `.env` writers or 2 markdown renderers) → consolidate onto the single safe primitive in `.harness/boundaries.md`.
- **Dead code & unused fallbacks** (unreachable branches, empty `except: pass`, dead compatibility shims for removed versions) → remove cleanly.

### 3. Verify Cleanliness
- Run `scripts/local-gate.{ps1,sh}` to confirm zero regressions after pruning.
- Summarize: lines of prose/slop removed, stale specs deleted, and rules graduated to mechanical checks.
