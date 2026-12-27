---
name: understand
description: Strictly read-only comprehension workflow combining restatement (in-your-own-words), live code tracing (/how), git/PR archaeology (/why), and argument-driven explanation (/teach). Use before touching unfamiliar subsystems or noisy bug reports.
---

# Understand Before Editing (Read-Only)

Do NOT modify tracked product code while running this skill.

## Four Modes (pick what the question needs)
0. **Cross-Session Recall (`.harness/memory/`)**:
   - Check `.harness/memory/project-context.md` first when starting a fresh session on an ongoing project so you honor prior user decisions and local environment quirks without re-asking.
1. **Restate (`in-your-own-words`)**:
   - Restate the user's goal, observed symptom, and constraints in plain language BEFORE sharing theories or touching code.
   - Surface hidden assumptions or ambiguities immediately while correction costs one message.
2. **Trace Live Mechanics (`/how`)**:
   - Follow actual execution paths across files (`entrypoints/` → `features/` → `domain/` → `store/` → `primitives/`).
   - Cite exact `file:line`, key data types, state ownership, and non-obvious side effects.
3. **Trace Historical Motivation (`/why`)**:
   - Inspect `git log -S`, `git blame`, commit messages, and PR/pitfall history (`.harness/pitfalls/`).
   - Explicitly separate **recorded facts** (from commits/docs) from **your own inferences**, and state plainly when history does not record a reason.
4. **Convince Me (`/teach`)**:
   - Combine `/how` + `/why` into a concise, diagram-backed argument explaining why the subsystem (or proposed design) solves the root cause, what it trades off, and where it could still break.

## Required Output Structure
- **Restated Goal / Question**
- **Verified Facts** (`file:line` or commit hash for every claim)
- **Inferences & Unknowns** (explicitly separated from facts)
- **Sources Inspected** (files, symbols, git commands run)
