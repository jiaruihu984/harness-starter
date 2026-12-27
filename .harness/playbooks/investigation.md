# Playbook: Investigation (Strictly Read-Only)

Triggered for questions, root-cause exploration, incident triage, or architecture comparisons ("how does X work", "why is Y slow", "don't change code yet").

1. **Freeze edits**: Do NOT modify tracked product code during investigation.
2. **Trace mechanics + history** (`/understand`):
   - Trace live code paths with exact `file:line` citations (`/how`).
   - Check `git log` / PR history for original motivation (`/why`).
3. **Separate evidence from inference**:
   - **Verified facts** (direct file:line, command output, git commit).
   - **Hypotheses / unknowns** (explicitly labeled as unverified).
   - **Data sources searched** (so the reader knows what was and wasn't checked).
4. **If comparing options**: Present a crisp trade-off table + concrete recommendation + cheapest experiment/prototype to settle any open uncertainty.
5. **Hand off cleanly**: If findings point to a fix, start a separate `bug-fix` or `feature` task rather than silently mutating files mid-investigation.
