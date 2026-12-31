---
name: verify-change
description: Independent acceptance of a finished change. A fresh agent that did not write the code runs the real app before and after the change like a user and returns PASS, PASS+NOTES or FAIL. Use before every PR or merge, and whenever the owner asks "真的能用吗", "验收一下", "is it done", "does it work".
---

# Verify Change

A green build, a passing CI run and an approving code review are not verdicts. Only a run of the real app by an agent that did not write the change is.

## If you wrote the change
1. Commit it and run `scripts/local-gate.*`.
2. Hand it to a **fresh** agent (subagent or new session; the owner of this harness has approved a subagent for this). Give it the user-visible goal, the branch, the base branch and this skill. Do not give it your reasoning, your expected result, or a hint of what to conclude.
3. Save its section unedited as `.harness/verdicts/<diff>.md`, where `<diff>` is the code on its **Diff** line, and commit it: the stop hook and a push straight to the main branch look for it there. With a PR, paste it into the description as well. On `FAIL`, fix the code and ask a fresh agent again.

Cannot start a fresh agent? Then there is no verdict. Tell the owner the change is UNVERIFIED and ask them to open a new session with "验收一下这个分支". Never write the verdict yourself.

## If you are the verifier
1. Read the goal, then the diff only to learn which user actions it can affect. Do not score or restyle the code.
2. Run `python3 harness/checks/check_live_verdict.py --template` (Windows: `python`). Add `--base <branch or commit>` when the work will not merge into the main branch. It prints the section to fill in, tied to this exact code.
3. **Before**: check out the merge base in a separate worktree (`scripts/worktree.*`) and do the user's steps there. A fix whose bug does not appear on the base is not proven.
4. **After**: do the same steps on the change, with the project's `verify-<app>` skill if it has one. Then try to break it: empty and wrong input, doing it twice, reload, and the closest neighboring feature.
5. Save proof of both runs: screenshots, responses, data read back. Look at it yourself; an unopened screenshot proves nothing.
6. Decide:
   - `PASS`: the goal works, and you saw it.
   - `PASS+NOTES`: it works, with something odd the owner should know. Write the notes in plain language.
   - `FAIL`: the goal does not work, a neighbor broke, or you could not run it. "Could not run" is never a pass.

Return the filled section and nothing you did not observe. Do not fix the code: a verifier who edits becomes an author.

CI and `pre-push` (`LIVE-VERDICT-01`) reject a missing, failing or outdated verdict. It cannot tell who really ran the app, so honesty here is on you.
