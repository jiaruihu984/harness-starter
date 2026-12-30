# Pitfall 09: "Done" That Nobody Ran

**Symptom**: the agent reports success, checks are green, and the feature does not work when the owner opens it.

**Causes seen in this harness**
- The merge gate asked for an AI's score of the code, filled in by the agent that wrote it.
- "Verified" meant a file was newer than a stamp, so committing, or adding a folder, hid unverified work.
- The fast gate passed while the project's tests were failing, because it never ran them.
- A long-run log said "tests pass" with nothing to open.

**Structural fix**
- Verified means *this exact content passed the gate* (`gate_state.py`), not a time stamp.
- The full gate launches the app and requires proof (`LIVE-VERIFY-01`).
- The PR needs a verdict from an agent that did not write the change, void after any code edit (`LIVE-VERDICT-01`).
- Log evidence must resolve, and committed rows cannot change (`TASK-LOG-01`).

**What no script can check**: whether the verifier was really independent, and whether the proof shows what it claims. Look at one piece of evidence yourself now and then.
