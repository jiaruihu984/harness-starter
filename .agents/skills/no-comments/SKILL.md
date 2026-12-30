---
name: no-comments
description: Independent fresh-eyes comment and suppression purge inspired by @poteto's Comment Sicko. Deletes narrating comments, workaround sermons, and unsafe suppressions, and converts claimed constraints into types, lints, or tests.
---

# No Comments (Fresh-Eyes Comment Audit)

Comments frequently serve as alibis for hacks, and future agents copy commented workarounds across the codebase. Audit comments from a **fresh, skeptical perspective** (never defend comments just because you wrote them).

## Scope
Audit the requested files or current branch diff against `main` (including unstaged working tree changes).

## Strict Keep List (Everything Else Dies)
`HYG-CMT-01/02` enforce this list in product code:
1. A comment with a **URL** to the outside cause it depends on (vendor bug, OS quirk, protocol). An issue number alone is not enough.
2. License headers.
3. Docstrings/JSDoc that define a public contract.
4. Tool directives (`harness-allow`, scoped `noqa: <RULE>`, `prettier-ignore`), which carry their own rules.

Surprises in *our own* code are refactor targets, not valid comments. Never invent a link to keep a comment: open it and check that it explains the line.

## Action Protocol
1. **Hunt & Kill**:
   - Flag narration comments ("increment counter", "handle error"), section banners, commented-out code corpses, and workaround sermons (`TODO`, `FIXME`, `HACK`, `fine for now`, `too risky`).
   - Flag every `# noqa`, `# type: ignore`, `@ts-ignore`, `@ts-nocheck`, `@ts-expect-error`, and `eslint-disable`: if the suppressed rule catches correctness or safety bugs, mark the underlying code `MUST FIX` instead of keeping the suppression.
2. **Convert Claimed Constraints into Structure**:
   - Whenever a comment says `IMPORTANT`, `do not remove`, `must run before X`, or `must stay in sync with Y`, **encode the invariant** as a type, directory boundary, lint rule, or regression test—then delete the comment.
3. **Fix Root Causes**:
   - Reshape confusing internal code (rename, extract, narrow types) so it explains itself without prose.
4. **Verify**:
   - Run `python harness/checks/check_comments_and_hygiene.py` and `scripts/local-gate.*`.
5. **Report**:
   - Deleted comment count, suppressions removed, constraints encoded into structure, and any external-gotcha comments left for human `REVIEW`.
