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
5. Append one row to `.harness/tasks/<slug>/decisions.tsv` as it happens, with evidence as `commit:<sha>`, `file:<path>`, `url:<link>` or `none:<reason>`. Never edit an old row: append one that says `corrects <timestamp of the wrong row>` and what is true.
6. **Stop-the-line escape hatch**: Never silently relax the finish condition to declare victory. If blocked or plateaued after genuine pivots, checkpoint cleanly and write why you stopped.

## Morning Audit
1. `python3 harness/checks/check_decision_log.py` proves the evidence exists and no row was rewritten (`TASK-LOG-01`, also in the gate).
2. A fresh agent then checks the log is **true**. For every row: open the evidence, and confirm it shows what the row says. Then walk `git log` the other way: every real change needs a row. It reports each row as `true`, `overstated` or `false`, and appends corrections.
3. Report in plain language: what changed, what the audit found wrong, and every decision waiting for the owner. Stopping mid-way? Use `/pause-resume`.
