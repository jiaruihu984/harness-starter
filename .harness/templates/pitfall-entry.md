### `<PF-XX>` — <Short Imperative Title>

- **Bug Class**: `File Persistence | DB/Locks | Privacy/Auth | Input/XSS | State/Undo | Async UI | LLM/Eval`
- **Severity**: `L0 Blocker | L1 Major`
- **Trigger Pattern (Anti-Pattern)**:
  - Concrete minimal code pattern that causes the failure.
- **Why It Happens**:
  - One sentence on the real root cause (runtime/OS/protocol/concurrency nuance).
- **Safe Primitive / Required Pattern**:
  - Exact single path to use instead.
- **Mechanical Sensor / Test**:
  - Link to AST check ID (`PY-*` / `TS-*`) and/or negative test template that permanently catches it.
- **Horizontal Grep Pattern**:
  - Exact `rg` / `git grep` regex to find sibling callsites repo-wide.
