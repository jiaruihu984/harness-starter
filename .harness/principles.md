# Named Engineering Principles (Steer by Name)

Inspired by Lauren Tan (`@poteto` / `pstack`). Do not memorize prose paragraphs—use a **principle name** to steer an agent in one line (e.g., *"apply Subtract Before You Add"*, *"use Attack the Premise"*).

**Enforcement rule**: Whenever an agent cites a principle, it MUST name the concrete decision that principle changed. Name-dropping without a changed decision is invalid.

## 1. Core Design Principles
| Principle | One-Line Rule |
|---|---|
| **Laziness Protocol** | Prefer deletion and the smallest change that solves the real problem; never pad diffs with speculative abstractions. |
| **Foundational Thinking** | Choose the core data structures and state ownership before writing logic. |
| **Redesign from First Principles** | Integrate a new requirement as if it existed from day one rather than bolting workarounds on top. |
| **Attack the Premise** | After 2+ failed fixes, write down the shared assumption those attempts relied on and test that assumption directly before editing again. |
| **Subtract Before You Add** | Delete dead paths, obsolete adapters, and stale flags before building new functionality on top. |
| **Minimize Reader Load** | Collapse indirection layers and hidden state a reader must track mentally. |
| **Outcome-Oriented Execution** | Converge rewrites cleanly on the target design instead of preserving throwaway transitional compatibility states. |
| **Experience First** | Optimize for the user's real observable result over implementation convenience. |
| **Exhaust the Design Space** | For high-stakes or novel designs, build 2–3 competing runnable prototypes (or `/arena`) instead of taking the first shape. |
| **Build the Lever** | If agents repeat a manual workflow, build a composable CLI or script (`--dry-run`, JSON output, actionable errors) once so every future run is deterministic. |

## 2. Architecture & State Principles
| Principle | One-Line Rule |
|---|---|
| **Model the Domain** | Encode repeated business rules in one central data structure or table, never scattered `if/else` conditionals. |
| **Boundary Discipline** | Validate, narrow, and parse untrusted data ONCE at system boundaries; trust typed domain models inside with pure business functions. |
| **Type System Discipline** | Make illegal states unrepresentable (discriminated unions, branded IDs, exhaustive switches, schema-derived types, `unknown` over `any`). |
| **Make Operations Idempotent** | Design retries and writes so repeating an operation converges on the exact same end state. |
| **Migrate Callers Then Delete Legacy APIs** | Migrate every caller and delete the old API in one wave—lingering legacy APIs get copied virally by future agents. |
| **Separate Before Serializing Shared State** | Remove shared mutable state (separate files, branches, worktrees, or queues) before reaching for locks. |

## 3. Verification Principles
| Principle | One-Line Rule |
|---|---|
| **Prove It Works** | "It compiles" is not proof. Verify the real running artifact (CLI output, read-back storage, failing→passing test, UI capture). |
| **Fix Root Causes** | Reproduce the failure and trace it to its root cause before touching code; never bolt on symptom guards. |
| **Sequence Verifiable Units** | Break work into narrow PRs / small units, each ending in an executable check before starting the next. |
| **Test Behavior, Not Implementation** | Assert user-observable outcomes so tests break when behavior regresses and survive internal refactors. |
| **Explain the Number** | Name the physical/logical limiter of any benchmark number and vet it with `/benchmark-checklist` before trusting or reporting it. |

## 4. Delegation & Meta Principles
| Principle | One-Line Rule |
|---|---|
| **Guard the Context Window** | Offload bulk codebase/log reading to read-only subagents and keep distilled findings in the main thread. |
| **Never Block on the Human** | Proceed autonomously on reversible decisions with clear verification; pause only for irreversible or product-preference choices. |
| **Encode Lessons in Structure** | Any instruction repeated twice becomes architecture, a type, a lint rule, a test, or a script—never more prompt prose (see `/correct`). |
