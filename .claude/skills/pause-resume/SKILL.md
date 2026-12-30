---
name: pause-resume
description: Pause long work safely or continue it in a new session without losing or redoing anything. Use when the owner says "先停一下", "安全暂停", "明天继续", "接着上次做", "上次做到哪了", "pause", "pick up where we left off", or when a session is about to run out of context.
---

# Pause and Resume

## Pause
1. Finish or undo the current small step. Start nothing irreversible.
2. Stop the servers and jobs you started. Leave everyone else's alone.
3. Write `.harness/tasks/<slug>/resume.md` from `.harness/templates/resume.md`, keeping the line `Status: paused`. Under **Verified**, list only what you saw work, each with its evidence. Everything else goes under **Not verified**.
4. Commit everything on the work branch as `wip: <where it stands>` and push the branch. Unpushed work can vanish with a cloud session. If a hook refuses the commit, do not bypass it: note the failure in `resume.md` and commit that file alone.
5. Tell the owner in plain words: what is done, what is not, and that "接着上次做" continues it.

## Resume
1. Find the trail: `.harness/tasks/*/resume.md` with `Status: paused`, its `decisions.tsv`, unmerged branches, open PRs. More than one candidate? Ask which.
2. Compare the note with reality: `git log`, `git status`, the PR state. When they disagree, reality wins; correct the note.
3. Re-check what you inherit. Run the gate and drive the last feature marked verified. A claim from an earlier session is a claim, not a fact.
4. Tell the owner in two or three lines what is done, what is next, and what turned out different.
5. Set `Status: active` and continue with **Next step**. Do not redo finished work or reopen settled decisions without new evidence.
6. When the work ships, set `Status: done`.
