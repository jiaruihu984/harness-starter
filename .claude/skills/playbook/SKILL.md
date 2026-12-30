---
name: playbook
description: Front-door task router inspired by @poteto's poteto-mode. Routes incoming work to the right playbook (bug-fix, feature, refactoring, investigation, opening-a-pr, autonomous-run), loads named principles, and enforces narrow verifiable delivery.
---

# Playbook Router

Use this skill as the default entry point for **non-trivial, multi-step engineering tasks**. For small, obvious edits or quick throwaway prototypes, use the **Fast Path** (implement directly + run real verification proof — skip ceremony).

## Step 1 — Load Principles, Workflow Rules & Match the Task
1. Skim `.harness/principles.md` and `.harness/engineering-workflow.md` (problem-variant first, open-source reuse, fit-for-scale, modern mainstream stack, and subagent delegation rules). Whenever a principle changes a concrete decision, state the principle name AND the decision it changed.
2. Route the request to the matching playbook under `.harness/playbooks/`:
   - **Defect / regression / broken behavior** → `bug-fix.md`
   - **New user-facing capability or API** → `feature.md`
   - **Structure/boundary/migration with zero behavior change** → `refactoring.md`
   - **Read-only question / root-cause trace / design comparison** → `investigation.md`
   - **Preparing branch for PR / CI / owner review** → `opening-a-pr.md`
   - **Large 3+ independent-slice task (Coordinator ≠ Coder)** → `multi-slice.md`
   - **"Is it really done?" before a PR or merge** → invoke `verify-change` skill.
   - **Open PR with failing checks, comments or conflicts** → invoke `pr-followup` skill.
   - **Stopping for now, or "接着上次做"** → invoke `pause-resume` skill.
   - **Feature map or verification skill out of date** → invoke `maintain-verification-skill` skill.
   - **Unattended / overnight / multi-iteration loop** → `autonomous-run.md`
   - **Starting a brand-new project from a rough idea ("我想做一个...")** → invoke `kickoff` skill first (guided Step 1→3 before coding).
   - **Day-1 stack guardrail setup (after scope is decided)** → invoke `new-project` skill.

## Step 2 — Lock the Prompt Contract
Before editing code, confirm these 4 items (infer from codebase when unambiguous; never block on reversible details):
1. **Goal**: What observable outcome is needed?
2. **Finish condition**: What binary check passes or fails?
3. **Proof artifact**: What real command output, test, read-back state, or screenshot proves it?
4. **Constraints**: Narrow PR boundary, worktree isolation, or "don't edit yet" boundaries.

## Step 3 — Execute with Discipline
- Keep work in narrow, verifiable units (*Sequence Verifiable Units*).
- Prefer architecture, types, and path boundaries over prose (*Encode Lessons in Structure*).
- Never report completion from a green build alone (*Prove It Works*); run `scripts/local-gate.*` and attach real evidence.
- On parallel tasks, isolate each writing subagent in its own git worktree/branch or disjoint files, pass a 4-field delegation contract (scope, read/write mode, binary proof, return format), and keep Author ≠ Reviewer (*Separate Before Serializing Shared State*).
