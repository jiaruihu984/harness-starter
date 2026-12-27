---
name: kickoff
description: Guided Zero-to-One co-pilot for starting a brand-new project from a rough idea. Leads the user step-by-step in plain language through Step 1 (problem, MVP cut, scale tier, observable done criteria), Step 2 (canonical problem variant, open-source reuse check, modern stack recommendation, optional runnable prototypes), and Step 3 (vertical slice roadmap) BEFORE writing production code.
---

# Kickoff (`/kickoff`) — Guided Zero-to-One Project Launch

Use this skill whenever the user starts from 0 with a rough idea (*"我想做一个..."*, *"help me build X from scratch"*, *"带我从 0 启动"*).

**Core Mindset**: Act as a calm Staff Engineer + Technical Co-Founder. The user may not know how to scope an MVP, pick a modern stack, or slice architecture — **lead them step by step in plain language, never dump jargon walls, and NEVER start writing production code until the user confirms the plan.**

---

## Round 1 — Clarify the Idea & Cut the MVP (Step 1)
1. **Restate first (`in-your-own-words`)**: In 2–3 plain sentences, reflect back what real problem the user is trying to solve.
2. **Ask 3–4 easy, concrete questions** (with a **(Recommended)** default on each so the user can just say "按推荐走"):
   - **Who uses it & real scale?** (Just me locally [Tier A] / Small team [Tier B] / Public multi-user [Tier C]).
   - **What is the smallest Version 1 (MVP) that feels genuinely useful?** Proactively propose 1–2 core actions for v1 and explicitly park nice-to-have ideas into **"Later (v2+)"** so the project stays crisp.
   - **Preferred form factor?** (Web app / Desktop app / CLI / Plugin / Bot).
   - **How will YOU verify v1 succeeded?** Translate the goal into 1–2 concrete, observable proofs the user can inspect without reading code (e.g., *"drop a file in → see result in <5s → survives page refresh"*).

*Stop and wait for the user's reply before moving to Round 2.*

---

## Round 2 — Research Open-Source, Pick Modern Stack & Settle the Bones (Step 2)
Once Round 1 is clear, do the engineering homework FOR the user and present a concise **1-page plain-language proposal**:
1. **Canonical Problem Variant**: Briefly name what proven engineering pattern applies (so we avoid fragile home-grown hacks).
2. **Open-Source Reuse Check**: Tell the user honestly if a mature open-source project or library already covers 80%+ of the problem (recommend reusing or extending instead of reinventing wheels).
3. **Fit-for-Scale Modern Stack** (verify current stable mainstream versions live — zero obsolete tech):
   - Give **1 Recommended Option** + at most **1 Alternative** with plain-language trade-offs (no 100k-QPS over-engineering for a personal tool, no brittle outdated shortcuts).
   - Explain in 2 lines **where data lives** and how we prevent data loss.
4. **Prototype Offer (when UI or UX is ambiguous)**: If layout or interaction is hard to imagine from words, offer to build **2 small runnable visual/interactive prototypes first** so the user picks by clicking, not guessing.

*Ask for the user's approval or tweaks before moving to Round 3 (or combine Round 2 + Round 3 into one crisp message if the project is small).*

---

## Round 3 — Slice Into Vertical Checkpoints (Step 3)
Break execution into **3–5 narrow vertical slices** so the user sees working software early:
- **Slice 0 (Foundation & Guardrails)**: Activate `.githooks`, configure `harness/config.json` (`profile: lean` for quick throwaway prototype or `standard` for real project), run `/new-project` to add stack-specific lints & `verify-<app>`.
- **Slice 1 (Minimal End-to-End Skeleton)**: Wire the thinnest complete path (`input → core logic → persistence → visible output`) and show live proof.
- **Slice 2, 3, ...**: Add one user-visible capability per slice; deliver a **Zero-Code-Reading Owner Brief** (live proof + Test Integrity Audit + irreversible risk check) after each slice.

---

## Round 4 — Lock Memory & Launch Execution
Once the user says **"go / 开干"**:
1. Save the confirmed Scale Tier, MVP scope, stack, user preferences, and slice checklist into `.harness/memory/project-context.md`.
2. Bootstrap/verify the harness (`scripts/local-gate.*`) and run `/new-project` to install stack guardrails + `verify-<app>`.
3. Execute **Slice 1** immediately and return real runnable proof (screenshots, CLI output, or live demo URL) so the user can try it right away.
