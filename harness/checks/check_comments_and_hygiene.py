#!/usr/bin/env python3
"""Mechanical comment-slop, suppression-cheat, and escape-hatch expiry checker (zero dependencies).

Encodes @poteto's `no-comments` / Comment Sicko + `/correct` rules mechanically:
  HYG-CMT-01   Ban unlinked workaround/excuse comments (`TODO`, `FIXME`, `HACK`, `XXX`,
               `workaround`, `fine for now`, `too risky`, `do not remove`) without an issue/RFC link.
  HYG-CMT-02   Ban every other comment in product code unless it carries a URL.
               Docstrings, JSDoc, license headers and tool directives are not comments in this sense.
  HYG-SUP-01   Ban bare linter/type suppressions (`# noqa`, `# type: ignore`, `// eslint-disable`,
               `// @ts-expect-error`) lacking a rule code + reason, and ban `@ts-ignore`/`@ts-nocheck`.
  HYG-ANY-01   Ban unsafe TypeScript `any` escapes (`as any`, `: any`, `<any>`).
  HYG-DEAD-01  Ban commented-out code corpses (3+ consecutive commented code lines).
  HYG-PATH-01  Ban hardcoded personal machine paths (`C:\\Users\\...`, `/Users/...`, `/home/...`).
  HYG-EXP-01   Enforce valid concrete reason and unexpired `until:YYYY-MM-DD` on `harness-allow`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import io
import json
import re
import tokenize
from dataclasses import dataclass
from pathlib import Path

PY_EXTS = {".py"}
TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

EXCUSE_RE = re.compile(
    r"\b(?:TODO|FIXME|HACK|XXX|workaround|temporary\s+hack|fine\s+for\s+now|too\s+risky|do\s+not\s+remove)\b",
    re.IGNORECASE,
)
ISSUE_LINK_RE = re.compile(r"(?:#\d+|https?://\S+|[A-Z]{2,10}-\d+)")

# Read by a tool or a lawyer rather than by the next agent.
DIRECTIVE_RE = re.compile(
    r"^(?:#!|/\*\*|///|(?:#|//|/\*)[!@#\s]*(?:harness-allow|noqa|type:|pyright:|mypy:|ruff:|fmt:|isort:|pylint:|pragma|-\*-|"
    r"@?ts-|eslint-|prettier-ignore|biome-|oxlint-|jshint|istanbul|c8|v8|webpack|@vite|__PURE__|@jsx|(?:end)?region\b|"
    r"source(?:Mapping)?URL|SPDX|copyright|licen[cs]e|\(c\)))",
    re.IGNORECASE,
)

URL_RE = re.compile(r"https?://[\w-]+(?:\.[\w-]+)+")

ALLOW_RE = re.compile(
    r"(?:#|//)\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$"
)
BAD_ALLOW_PREFIX_RE = re.compile(r"(?:#|//)\s*harness-allow\b")

PY_BARE_NOQA_RE = re.compile(r"#\s*noqa\b(?!:\s*[A-Z0-9,\s-]+\s*(?:#|--)\s*\S{3,})")
PY_BARE_TYPE_IGNORE_RE = re.compile(r"#\s*(?:type|pyright):\s*ignore\b(?!\[[^\]]+\]\s*(?:#|--)\s*\S{3,})")
TS_BAN_IGNORE_RE = re.compile(r"//\s*@ts-(?:ignore|nocheck)\b")
TS_BARE_EXPECT_ERR_RE = re.compile(r"//\s*@ts-expect-error\b(?!\s+--\s+\S{3,})")
TS_BARE_ESLINT_RE = re.compile(r"(?://|/\*)\s*eslint-disable(?:-next-line|-line)?\b(?!\s+[a-z0-9@/_-]+\s+--\s+\S{3,})")

TS_ANY_RE = re.compile(r"(?:\bas\s+any\b|:\s*any\b|<any>)")
HARDCODED_PATH_RE = re.compile(
    r"""(?:['"][A-Za-z]:[/\\]{1,2}Users[/\\]{1,2}[^'"\s]+|['"]/(?:Users|home)/[A-Za-z0-9._-]+/[^'"\s]+)"""
)

CODE_CORPSE_RE = re.compile(
    r"^\s*(?:def\s+\w+|class\s+\w+|return\b|import\s+\w+|from\s+[\w.]+\s+import|const\s+\w+|let\s+\w+|var\s+\w+|function\s+\w+|async\s+(?:def|function)|if\s*\(|for\s*\(|await\s+\w+|\w+(?:\.\w+)*\s*=\s*\S+)"
)


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str
    remediation: str
    severity: str = "error"  # "error" or "warn"


def _norm(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _matches_any(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or rel.endswith(pat) or f"/{pat}" in f"/{rel}":
            return True
    return False


def _extract_py_comments(raw: str) -> list[tuple[int, str, bool]]:
    """Return list of (lineno, comment_text, is_full_line_comment)."""
    lines = raw.splitlines()
    out: list[tuple[int, str, bool]] = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(raw).readline)
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                lineno = tok.start[0]
                full = lines[lineno - 1].lstrip().startswith("#") if 1 <= lineno <= len(lines) else False
                out.append((lineno, tok.string, full))
    except tokenize.TokenError:
        for idx, line in enumerate(lines, start=1):
            stripped = line.lstrip()
            if stripped.startswith("#"):
                out.append((idx, stripped, True))
    return out


def _extract_ts_comments_and_code(raw: str) -> tuple[list[tuple[int, str, bool]], list[str]]:
    """Return ([(lineno, comment_text, is_full_line)], code_only_lines)."""
    comments: list[tuple[int, str, bool]] = []
    code_chars: list[str] = []
    lines = raw.splitlines()
    i = 0
    n = len(raw)
    line = 1
    in_s = in_d = in_t = False
    while i < n:
        ch = raw[i]
        nxt = raw[i + 1] if i + 1 < n else ""
        if in_s:
            code_chars.append(ch)
            if ch == "\\" and i + 1 < n:
                code_chars.append(nxt)
                if nxt == "\n":
                    line += 1
                i += 2
                continue
            if ch == "'":
                in_s = False
            if ch == "\n":
                line += 1
            i += 1
            continue
        if in_d:
            code_chars.append(ch)
            if ch == "\\" and i + 1 < n:
                code_chars.append(nxt)
                if nxt == "\n":
                    line += 1
                i += 2
                continue
            if ch == '"':
                in_d = False
            if ch == "\n":
                line += 1
            i += 1
            continue
        if in_t:
            code_chars.append(ch)
            if ch == "\\" and i + 1 < n:
                code_chars.append(nxt)
                if nxt == "\n":
                    line += 1
                i += 2
                continue
            if ch == "`":
                in_t = False
            if ch == "\n":
                line += 1
            i += 1
            continue
        if ch == "/" and nxt == "/":
            start = i
            while i < n and raw[i] != "\n":
                i += 1
            text = raw[start:i]
            full = lines[line - 1].lstrip().startswith("//") if 1 <= line <= len(lines) else False
            comments.append((line, text, full))
            continue
        if ch == "/" and nxt == "*":
            start_line = line
            start = i
            i += 2
            while i < n and not (raw[i] == "*" and i + 1 < n and raw[i + 1] == "/"):
                if raw[i] == "\n":
                    line += 1
                    code_chars.append("\n")
                i += 1
            if i < n:
                i += 2
            text = raw[start:i]
            comments.append((start_line, text, True))
            continue
        if ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "`":
            in_t = True
        if ch == "\n":
            line += 1
        code_chars.append(ch)
        i += 1
    return comments, "".join(code_chars).splitlines()


def _has_valid_allow_on_line(raw_lines: list[str], lineno: int, rule: str) -> bool:
    if 1 <= lineno <= len(raw_lines):
        m = ALLOW_RE.search(raw_lines[lineno - 1])
        if m and m.group(1) == rule and len((m.group(3) or "").strip()) >= 5:
            return True
    return False


def check_file(path: Path, rel: str, cfg: dict, today: dt.date, profile: str = "standard") -> list[Violation]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    raw_lines = raw.splitlines()
    violations: list[Violation] = []
    allowed = cfg.get("allowed_paths", {})
    require_expiry = bool(
        cfg.get("strict_require_allow_expiry", True)
        if profile == "strict"
        else cfg.get("require_allow_expiry", False)
    )
    dead_threshold = int(cfg.get("commented_code_streak", 3))
    is_py = path.suffix in PY_EXTS

    def report(lineno: int, rule: str, message: str, remediation: str, severity: str = "error") -> None:
        if _matches_any(rel, allowed.get(rule, [])):
            return
        if rule != "HYG-EXP-01" and _has_valid_allow_on_line(raw_lines, lineno, rule):
            return
        violations.append(Violation(rel, lineno, rule, message, remediation, severity))

    if is_py:
        comments = _extract_py_comments(raw)
        ts_code_lines: list[str] = []
    else:
        comments, ts_code_lines = _extract_ts_comments_and_code(raw)

    # Check comments
    corpse_streak: list[int] = []

    def flush_corpse() -> None:
        if len(corpse_streak) >= dead_threshold:
            report(
                corpse_streak[0],
                "HYG-DEAD-01",
                f"{len(corpse_streak)} consecutive lines of commented-out code starting at line {corpse_streak[0]}.",
                "Delete commented-out code instead of keeping corpses (git preserves history; agents copy dead code).",
            )
        corpse_streak.clear()

    # Consecutive full-line comments read as one, so a link anywhere in the block covers all of it.
    blocks: list[list[tuple[int, str]]] = []
    last_full_line = -99
    for lineno, text, is_full in comments:
        if is_full and lineno == last_full_line + 1:
            blocks[-1].append((lineno, text))
        else:
            blocks.append([(lineno, text)])
        last_full_line = lineno + text.count("\n") if is_full else -99
    for block in blocks:
        plain = [(n, t) for n, t in block if not DIRECTIVE_RE.match(t.strip()) and t.strip("#/*! \t")]
        if profile == "lean" or not plain or any(URL_RE.search(t) for _, t in block):
            continue
        if DIRECTIVE_RE.match(block[0][1].strip()) and re.search(r"SPDX|copyright|licen[cs]e", block[0][1], re.IGNORECASE):
            continue
        lineno, text = next(((n, t) for n, t in plain if EXCUSE_RE.search(t)), plain[0])
        excuse = EXCUSE_RE.search(text)
        report(
            lineno,
            "HYG-CMT-01" if excuse else "HYG-CMT-02",
            f"{'Excuse/workaround' if excuse else 'Unlinked'} comment: `{text.strip().splitlines()[0][:90]}`.",
            "Comments go stale and the next agent copies them. Delete it and make the code say it (name, type, test), "
            "or link the outside cause it depends on (a URL; `#123` is not enough). See `/no-comments`.",
        )

    prev_corpse_line = -99
    for lineno, text, is_full in comments:
        # 1. HYG-EXP-01: Audit every harness-allow annotation
        if BAD_ALLOW_PREFIX_RE.search(text):
            m = ALLOW_RE.search(text)
            if not m or len((m.group(3) or "").strip()) < 5:
                report(
                    lineno,
                    "HYG-EXP-01",
                    "Malformed `harness-allow`: requires `<RULE_ID> until:YYYY-MM-DD -- <concrete reason>`.",
                    "Write `harness-allow: <RULE_ID> until:YYYY-MM-DD -- <why this exception is safe>` or fix the underlying violation.",
                )
            else:
                until_str = m.group(2)
                if require_expiry and not until_str:
                    report(
                        lineno,
                        "HYG-EXP-01",
                        f"`harness-allow: {m.group(1)}` is missing an expiry date (`until:YYYY-MM-DD`).",
                        f"Add an explicit expiry (`harness-allow: {m.group(1)} until:YYYY-MM-DD -- <reason>`) so temporary exceptions never rot.",
                    )
                elif until_str:
                    try:
                        exp = dt.date.fromisoformat(until_str)
                        if exp < today:
                            report(
                                lineno,
                                "HYG-EXP-01",
                                f"Expired `harness-allow: {m.group(1)}` (expired {until_str}, today is {today.isoformat()}).",
                                "Fix the underlying issue permanently or renew the expiry with fresh human approval.",
                            )
                    except ValueError:
                        report(
                            lineno,
                            "HYG-EXP-01",
                            f"Invalid date `{until_str}` in `harness-allow`.",
                            "Use ISO date format `until:YYYY-MM-DD`.",
                        )
            flush_corpse()
            continue

        # 2. HYG-SUP-01: Linter & type suppressions
        if is_py:
            if PY_BARE_NOQA_RE.search(text):
                report(
                    lineno,
                    "HYG-SUP-01",
                    "Bare `# noqa` hides lint errors without naming the specific rule and reason.",
                    "Fix the root cause, or narrow to `# noqa: <CODE> -- <why this exception is required>`.",
                )
            if PY_BARE_TYPE_IGNORE_RE.search(text):
                report(
                    lineno,
                    "HYG-SUP-01",
                    "Bare `# type: ignore` / `# pyright: ignore` disables static type safety without error code & reason.",
                    "Fix the type boundary, or specify `# type: ignore[<code>] -- <reason>`.",
                )
        else:
            if TS_BAN_IGNORE_RE.search(text):
                report(
                    lineno,
                    "HYG-SUP-01",
                    "`@ts-ignore` / `@ts-nocheck` blinds the compiler and lets bugs slip past CI.",
                    "Fix the underlying type or use a validated type guard / schema parse instead.",
                )
            if TS_BARE_EXPECT_ERR_RE.search(text):
                report(
                    lineno,
                    "HYG-SUP-01",
                    "Bare `@ts-expect-error` lacks a concrete `-- <reason>`.",
                    "Fix the type error or document `// @ts-expect-error -- <reason>`.",
                )
            if TS_BARE_ESLINT_RE.search(text):
                report(
                    lineno,
                    "HYG-SUP-01",
                    "Broad or unexplained `eslint-disable` hides real bugs.",
                    "Fix the violation, or scope to `// eslint-disable-next-line <rule-id> -- <reason>`.",
                )

        # 3. HYG-DEAD-01: Commented-out code corpses (full-line comments only)
        inner = re.sub(r"^(?:#|//)+\s*", "", text.strip())
        if is_full and CODE_CORPSE_RE.match(inner):
            if lineno == prev_corpse_line + 1 or not corpse_streak:
                corpse_streak.append(lineno)
            else:
                flush_corpse()
                corpse_streak.append(lineno)
            prev_corpse_line = lineno
        else:
            flush_corpse()

    flush_corpse()

    # 4. HYG-ANY-01: Unsafe TypeScript `any`
    if path.suffix in {".ts", ".tsx"}:
        for idx, code in enumerate(ts_code_lines, start=1):
            if TS_ANY_RE.search(code):
                report(
                    idx,
                    "HYG-ANY-01",
                    "Unsafe TypeScript `any` escape disables type-system guardrails.",
                    "Use `unknown` at external boundaries and parse/narrow into a concrete domain type (see .harness/principles.md).",
                )

    # 5. HYG-PATH-01: Hardcoded personal machine paths
    scan_lines = raw_lines if is_py else ts_code_lines
    for idx, line in enumerate(scan_lines, start=1):
        if is_py and line.lstrip().startswith("#"):
            continue
        if HARDCODED_PATH_RE.search(line):
            report(
                idx,
                "HYG-PATH-01",
                "Hardcoded personal machine path breaks reproducibility on other machines and CI.",
                "Use relative paths, `Path.home()` / `os.homedir()`, environment variables (registered in `.env.example`), or `tempfile`.",
            )

    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check comment hygiene, suppressions, unsafe `any`, and expired allows.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--roots", nargs="*", help="Override scan roots")
    parser.add_argument("--today", help="Override today's ISO date (YYYY-MM-DD) for deterministic testing")
    parser.add_argument("--profile", choices=["lean", "standard", "strict"], help="Override enforcement profile")
    args = parser.parse_args(argv)

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    repo_root = Path.cwd()
    cfg_path = Path(args.config)
    full_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    hyg_cfg = full_cfg.get("hygiene", {})
    profile = args.profile or full_cfg.get("profile", "standard")

    if args.roots is not None:
        roots = args.roots
    else:
        roots = hyg_cfg.get("roots")
        if roots is None:
            py_roots = full_cfg.get("python", {}).get("roots", ["src", "scripts"])
            ts_roots = full_cfg.get("typescript", {}).get("roots", ["web/src", "frontend/src", "packages"])
            roots = list(dict.fromkeys([*py_roots, *ts_roots]))

    ignore = hyg_cfg.get(
        "ignore_globs",
        [
            "**/__pycache__/**", "**/.venv/**", "**/node_modules/**",
            "**/dist/**", "**/build/**", "**/migrations/**",
            "**/tests/**", "**/*.test.*", "**/*.spec.*",
        ],
    )

    files: list[Path] = []
    for r in roots:
        p = Path(r)
        if not p.exists():
            continue
        if p.is_file() and p.suffix in (PY_EXTS | TS_EXTS):
            files.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix in (PY_EXTS | TS_EXTS):
                    rel = _norm(f, repo_root)
                    if not _matches_any(rel, ignore):
                        files.append(f)

    all_violations: list[Violation] = []
    for f in files:
        all_violations.extend(check_file(f, _norm(f, repo_root), hyg_cfg, today, profile=profile))

    errors = [v for v in all_violations if v.severity == "error"]
    warns = [v for v in all_violations if v.severity == "warn"]

    if warns:
        print(f"WARN [comments-hygiene:{profile}]: {len(warns)} advisory notice(s) across {len(files)} file(s):\n")
        for v in warns:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Suggestion: {v.remediation}\n")

    if errors:
        print(f"FAIL [comments-hygiene:{profile}]: {len(errors)} violation(s) across {len(files)} file(s):\n")
        for v in errors:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Remediation: {v.remediation}\n")
        return 1

    print(f"OK [comments-hygiene:{profile}]: 0 errors, {len(warns)} warning(s) ({len(files)} file(s) scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
