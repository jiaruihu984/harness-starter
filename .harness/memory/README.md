# Cross-Session Project Memory (Markdown — `brainmaxxing` Pattern)

Plain Markdown memory that survives across separate chat sessions so agents stop re-discovering the same project context, local quirks, and user decisions.

## What Goes Here vs Elsewhere
- **`.harness/memory/project-context.md`**: *Project-local, mutable context* — current milestone, confirmed product preferences, local dev/environment quirks, open decisions awaiting the user.
- **`.harness/pitfalls/`**: *Reusable bug classes* — durable engineering failure modes.
- **`.harness/invariants.md`**: *Mechanically enforced rules* — paired with lint/AST/test sensors.

## Hygiene Rules (Keep Memory Sharp, Never a Dump)
1. **Keep `project-context.md` under 80 lines.** Delete resolved threads and stale notes whenever you update it.
2. **Store only facts that change future decisions** (e.g., "use `pnpm` not `npm` here", "user prefers dark minimal tables", "staging DB resets nightly").
3. **Never store secrets, tokens, passwords, or `.env` values.**
4. Read `.harness/memory/project-context.md` at the start of `/understand` or when resuming work in a fresh chat.
