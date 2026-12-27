# Playbook: Autonomous / Overnight Run

Triggered for long unattended runs ("keep going until X passes", multi-package migrations, metric hillclimbs).

## Trust-Curve Prerequisites (ALL 4 Must Hold Before Unattended Looping)
1. You have watched or executed one pass manually and know what "good" looks like.
2. The finish condition is a **binary executable predicate** (never a vague goal or duration like "work for 3 hours").
3. A real verification harness exists and can **stop the line** when quality drops.
4. The run operates in an **isolated git worktree or sandbox** (never colliding with active human work).

## Iteration Loop
1. Check the finish predicate. If met, stop and prepare the morning audit.
2. Make the **smallest justified change** for the next unit.
3. Run real verification (`local-gate` + task predicate).
4. **Keep or discard**:
   - Verified progress → commit cleanly.
   - No progress or regression → discard/revert immediately (never let failed edits accumulate).
5. Append one row to `.harness/tasks/decisions.tsv` (`timestamp`, `phase`, `decision`, `reason`, `evidence`, `outcome`).
6. **Stop-the-line escape hatch**: Never silently relax the finish condition to declare victory. If blocked or plateaued after genuine pivots, checkpoint cleanly and write why you stopped.

## Morning Audit
- Summarize what changed in plain language, list every decision awaiting human approval (with pick, evidence, and risk), and run an independent reviewer over `decisions.tsv` + final diff to flag `Attention` items first.
