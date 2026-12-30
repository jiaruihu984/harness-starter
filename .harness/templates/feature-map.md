# Feature Verification Map Template

Store one file per user-facing feature under `.agents/skills/verify-<app>/features/<feature>.md` plus a `README.md` index.

- Source: `path/to/route.ts`, `path/to/handler.py`

The `Source` line is required: `LIVE-VERIFY-02` fails when a listed path disappears.

## Entry
- Route, CLI subcommand, or UI entry point to reach this feature.
- Preconditions (seeded user, fixture file, environment flags).

## Drive
1. Exact deterministic steps (CLI command, HTTP call, or UI selector/action) to exercise the happy path.
2. Exact deterministic steps to exercise the key failure/edge path.

## Expected Proof
- Concrete observable artifact proving success (JSON response field, read-back DB/file state, DOM text/screenshot, exit code 0).
- Explicit invariants that must NOT break (e.g., zero console errors, no duplicate rows on retry).

## Cleanup
- Commands to reset created fixtures/temp state without deleting captured proof artifacts.
