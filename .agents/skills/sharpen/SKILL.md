---
name: sharpen
description: Rewrite a vague or high-stakes prompt into an expert-grade brief BEFORE executing (inspired by @poteto pstack /sharpen). Surfaces what a specialist would check, raw evidence sources, external proof criteria, and prototype-able decisions without starting work prematurely.
---

# Sharpen (`/sharpen`)

Use BEFORE launching a complex, ambiguous, or expensive task so you fix misunderstanding in one message instead of wasting a whole run.

**Important**: Do NOT start editing code or executing the task unless the user explicitly says "sharpen and run". Return the sharpened prompt for approval first.

## Steps
1. **Restate Intent (`in-your-own-words`)**: In 2–3 plain sentences, state what the user actually wants and the real problem being solved.
2. **Expert Delta (4 Questions)**:
   - **What would a senior specialist check that wasn't asked for?** (edge cases, failure modes, security/perf constraints, canonical problem variant).
   - **What raw material should execution start from?** (exact repo files, logs, benchmarks, official docs — never guesses).
   - **What choices can a quick prototype settle instead of debate?** (leave product/taste choices to the user; let prototypes settle technical trade-offs).
   - **What external check proves the result actually works?** (binary command, test, read-back state, screenshot/video, benchmark).
3. **Hand Back the Rewritten Prompt**:
   - Deeper and sharper, **NOT bigger in scope**.
   - Keep it concise (5–10 lines max) so the user can approve or send it directly into `/playbook`.
