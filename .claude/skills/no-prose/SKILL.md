---
name: no-prose
description: Audit and prune bloated agent-facing markdown (AGENTS.md, CLAUDE.md, skills, architecture docs). Converts enforceable prose claims into types, lints, or tests, deletes redundant prose, and applies @poteto's 3-arm blinded ablation bar for surviving prose.
---

# No Prose (Prune Agent-Facing Text Bloat)

Unstructured agent-facing prose decays fast, burns context tokens, and gets ignored when long. Every sentence in `AGENTS.md`, `CLAUDE.md`, rules, and skills must earn its keep.

## Audit Protocol
1. **Inventory**: Measure line counts of `AGENTS.md` (limit ≤ 80), `CLAUDE.md` (limit ≤ 40), `.cursor/rules/**`, `.harness/**`, and `.agents/skills/**`.
2. **Classify every instruction sentence into 4 buckets**:
   - **Already enforced by code/types/lint/tests** → **DELETE** immediately (double-stating adds noise).
   - **Mechanically enforceable right now** (import ban, banned API, naming rule, file-size cap, suppression ban) → **ENCODE** in `harness/checks/`, `configs/`, or tests via `/correct`, then **DELETE** the prose.
   - **Stale / historical / contradictory** → **DELETE**.
   - **Genuine judgment call that cannot be checked mechanically** → **KEEP** only if concise, concrete, and high-leverage.
3. **Blinded Ablation Bar (for disputed surviving prose)**:
   - When unsure whether a long rule or skill section actually helps, run a **3-arm blinded ablation** (baseline without the text vs. with the text vs. minimal 1-line version) on a real repo task with neutral labels and zero "eval" hints to prevent observer bias.
   - If the prose does not measurably improve real task outcomes, **DELETE IT**.
4. **Verify**: Run `python harness/checks/check_harness_integrity.py` and confirm all links and line budgets pass.
