# Playbook: Multi-Slice Coordination (Matcha Coordinator Pattern)

Triggered ONLY when a large task naturally splits into **3+ independent vertical slices or modules** (e.g., separate backend endpoint + frontend view + migration/benchmark). For small or tightly coupled changes, stay single-agent.

## Iron Rule: Coordinator NEVER Writes Application Code
1. **Align Goal & Finish Condition First (With User)**:
   - Restate the user's goal, measurable done criteria, and required proof artifacts in plain words (`/understand` / `/sharpen`) before spawning any workers.
2. **Partition Into Disjoint Slices**:
   - Split work so **no two writing subagents touch the same files, branch, or dev port** (*Separate Before Serializing Shared State*).
   - Lock shared data shapes in `contracts/` FIRST (single source of truth) before workers fan out.
3. **Delegate With a 4-Field Contract**:
   - Give every worker: (a) exact owned files/paths, (b) isolated worktree/branch, (c) binary verification command/proof required, (d) compact output format.
4. **Collect Proof Before Integrating**:
   - Do NOT accept "done" without each worker's real execution output/test/screenshot artifact.
   - Once all slices pass, integrate cleanly, run `scripts/local-gate.*` + an independent `/verify-change` across the combined result, and present one unified Zero-Code-Reading Owner Brief to the user.
