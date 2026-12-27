# Pitfalls 08: Path Isolation, Slop Comments & Structural Drift

Lessons encoded from Lauren Tan (`@poteto`) across React Compiler, Cursor, Grok Bot, and `pstack`: **"The codebase is the agent's largest prompt."** Every broken boundary, legacy API, or workaround comment gets copied virally by future agents.

## PF-24 — Cross-Feature Internal Imports & Runtime Leaks
- **Symptom**: Feature A imports `features/B/internal/helper`, or a `*.client.ts` view imports `*.server.ts` / `node:fs` / `store/`, or a pure domain file starts calling `httpx` / `open()`.
- **Root Cause**: Boundaries only existed in prose docs. Agents read 2–3 local files and take the shortest import path that compiles.
- **Structural Fix**: Encode isolation directly into path names (`contracts/`, `primitives/`, `domain/`, `store/`, `features/<x>/{public,internal}/`, `entrypoints/`, `*.server.*`/`*.client.*`/`*.pure.*`) and block violations mechanically in `check_architecture.py` (`ARCH-INTERNAL-01`, `ARCH-BOUNDARY-01`, `ARCH-PURE-01`, `ARCH-LAYER-01`) + `configs/eslint.config.mjs`.

## PF-25 — Junk-Drawer Files (`utils.*`, `helpers.*`) & God-Files (>400 Lines)
- **Symptom**: Agents dump unrelated functions into `utils.py` or append features onto a 1,500-line controller, destroying module cohesion and making every edit high blast radius.
- **Root Cause**: No mechanical filename or file-size ceiling.
- **Structural Fix**: `ARCH-NAME-01` bans junk-drawer filenames (`utils`, `helpers`, `common`, `misc`, `temp`, `stuff`); `ARCH-SIZE-01` caps source files at 400 lines (configurable in `harness/config.json`).

## PF-26 — Workaround Comments, Bare Suppressions & Unexpiring Escape Hatches
- **Symptom**: An agent writes `// TODO: workaround for now` or `# noqa` / `@ts-ignore` / `as any` to silence a check; later agents treat that hack as the official codebase convention and replicate it everywhere.
- **Root Cause**: Allowing unlinked excuse comments, broad linter/type suppressions, and permanent escape hatches.
- **Structural Fix**: `check_comments_and_hygiene.py` mechanically blocks unlinked excuse comments (`HYG-CMT-01`), bare suppressions (`HYG-SUP-01`), TS `any` (`HYG-ANY-01`), commented-out code corpses (`HYG-DEAD-01`), and missing/expired `until:YYYY-MM-DD` on `harness-allow` (`HYG-EXP-01`). Pair with `/no-comments` fresh-eyes audit.

## PF-27 — Lingering Legacy APIs & Naive Timestamps / Unvalidated `JSON.parse as T`
- **Symptom**: Old APIs kept "for backward compatibility" keep getting used in brand-new PRs; naive `datetime.now()` causes UTC/local drift; `JSON.parse(s) as MyType` silently passes garbage into domain logic.
- **Root Cause**: Failing to delete legacy APIs in the same wave (*Migrate Callers Then Delete Legacy APIs*) and trusting unparsed external data (*Boundary Discipline*).
- **Structural Fix**: Migrate callers and delete old APIs in one wave; enforce `PY-TIME-01`, `TS-TYPE-01`, `TS-LOG-01`, and `configs/ruff.toml` / `configs/tsconfig.strict.json`.
