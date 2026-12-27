# Playbook: Feature

Triggered for new user-facing behavior, APIs, workflows, or subsystems.

1. **Restate & lock the contract**: Clarify the user goal, non-goals, and executable finish condition. For shared APIs, write the caller-facing usage example/README first.
2. **Design through code, not long prose**:
   - If the change crosses module boundaries, define types/contracts (`contracts/`) and directory ownership first (*Foundational Thinking*, *Boundary Discipline*, *Type System Discipline*).
   - If the design has open UX/algorithm questions, build 2–3 cheap throwaway prototypes in a scratch space and pick from evidence (*Exhaust the Design Space*).
3. **Slice into narrow verifiable units** (*Sequence Verifiable Units*): Prefer stacked narrow PRs over one giant branch.
4. **Subtract before adding**: Remove dead flags/legacy paths in scope before layering new code (*Subtract Before You Add*).
5. **Implement in the right paths**: Keep business rules pure in `domain/`, audited sinks in `primitives/`, private helpers in `features/<name>/internal/`, and narrow boundaries in `entrypoints/`.
6. **Verify live** (*Prove It Works*): Run tests AND exercise the real app/CLI/API (via project `verify-<app>` skill if available). Capture concrete artifacts.
7. **Clean & independent review**: Run `/no-comments` (deslop diff), run `scripts/local-gate.*`, then run `/aicr` (ideally in a fresh review context, never author-only rubber-stamping).
