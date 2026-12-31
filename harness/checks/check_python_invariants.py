#!/usr/bin/env python3
"""Actionable Python AST structural invariant checker (zero third-party dependencies).

Every violation prints:
  - exact file:line and rule ID
  - what invariant was violated
  - concrete remediation instructions so coding agents self-correct on the first retry.

Escape hatch (explicitly audited):
  # harness-allow: <RULE_ID> -- <concrete reason>
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from gate_state import files_under

ALLOW_RE = re.compile(
    r"#\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$"
)
RAW_HTTP_FUNCS = {"get", "post", "put", "patch", "delete", "head", "options", "request"}
SUBPROCESS_FUNCS = {"run", "Popen", "call", "check_call", "check_output"}
REGEX_FUNCS = {"compile", "search", "match", "fullmatch", "sub", "subn", "findall", "finditer", "split"}


def _has_nested_quantifier(pattern: str) -> bool:
    """Detect classic ReDoS nested quantifiers like `(a+)+`, `(\\s*)+`, `(.*){2,}` without
    false-positiving on escaped literals or quantifiers inside `[...]` character classes."""
    in_class = False
    escaped = False
    group_has_quant: list[bool] = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if ch == "\\":
            escaped = True
            i += 1
            continue
        if in_class:
            if ch == "]":
                in_class = False
            i += 1
            continue
        if ch == "[":
            in_class = True
            i += 1
            continue
        if ch == "(":
            group_has_quant.append(False)
            i += 1
            continue
        if ch == ")":
            inner_quant = group_has_quant.pop() if group_has_quant else False
            nxt = pattern[i + 1] if i + 1 < n else ""
            is_outer_quant = nxt in {"+", "*"} or (
                nxt == "{" and bool(re.match(r"\{\d*,?\d*\}", pattern[i + 1 : i + 12]))
            )
            if inner_quant and is_outer_quant:
                return True
            if (inner_quant or is_outer_quant) and group_has_quant:
                group_has_quant[-1] = True
            i += 1
            continue
        if ch in {"+", "*"} and group_has_quant:
            # Skip lazy modifier `?` after quantifier; mark enclosing group quantified
            group_has_quant[-1] = True
        elif ch == "{" and group_has_quant and re.match(r"\{\d*,\d*\}", pattern[i : i + 12]):
            group_has_quant[-1] = True
        i += 1
    return False


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str
    remediation: str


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


def _allow_status(lines: list[str], lineno: int, rule: str) -> str:
    """Return 'valid', 'missing_reason', or 'none'."""
    if lineno < 1 or lineno > len(lines):
        return "none"
    m = ALLOW_RE.search(lines[lineno - 1])
    if not m or m.group(1) != rule:
        return "none"
    reason = (m.group(3) or "").strip()
    return "valid" if len(reason) >= 5 else "missing_reason"


def _attr_chain(node: ast.AST) -> str:
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _has_kw(call: ast.Call, name: str) -> bool:
    return any(kw.arg == name for kw in call.keywords)


def _kw_is_true(call: ast.Call, name: str) -> bool:
    for kw in call.keywords:
        if kw.arg == name and isinstance(kw.value, ast.Constant) and kw.value.value is True:
            return True
    return False


def _open_is_write(call: ast.Call) -> bool:
    mode_node: ast.AST | None = None
    if len(call.args) >= 2:
        mode_node = call.args[1]
    else:
        for kw in call.keywords:
            if kw.arg == "mode":
                mode_node = kw.value
                break
    if isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str):
        return any(ch in mode_node.value for ch in ("w", "a", "x", "+"))
    return False


def _contains_cmd_exe_shell(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            low = sub.value.lower()
            if "cmd.exe" in low and ("/c" in low or "/k" in low):
                return True
    return False


def check_file(path: Path, rel: str, cfg: dict) -> list[Violation]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    try:
        tree = ast.parse(raw, filename=str(path))
    except SyntaxError as exc:
        return [
            Violation(
                rel,
                exc.lineno or 1,
                "PY-SYNTAX",
                f"Python syntax error: {exc.msg}",
                "Fix the syntax error before running structural checks.",
            )
        ]

    allowed = cfg.get("allowed_paths", {})
    layer_rules = cfg.get("forbidden_imports", [])
    violations: list[Violation] = []

    def report(lineno: int, rule: str, message: str, remediation: str) -> None:
        if _matches_any(rel, allowed.get(rule, [])):
            return
        status = _allow_status(lines, lineno, rule)
        if status == "valid":
            return
        if status == "missing_reason":
            violations.append(
                Violation(
                    rel,
                    lineno,
                    f"{rule}:BAD-ALLOW",
                    f"`# harness-allow: {rule}` requires a concrete justification (`-- <reason>`).",
                    f"Use `# harness-allow: {rule} -- <why this callsite is safe>` or fix the underlying violation.",
                )
            )
            return
        violations.append(Violation(rel, lineno, rule, message, remediation))

    for node in ast.walk(tree):
        # PY-LAYER-01: Forbidden cross-layer imports
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imported: list[str] = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            else:
                mod = node.module or ""
                imported = [mod] + [f"{mod}.{a.name}" if mod else a.name for a in node.names]
            for lr in layer_rules:
                if _matches_any(rel, [lr["from_glob"]]):
                    for name in imported:
                        for banned in lr.get("ban_prefixes", []):
                            if name == banned.rstrip(".") or name.startswith(banned) or f".{banned}" in name:
                                report(
                                    node.lineno,
                                    "PY-LAYER-01",
                                    f"Forbidden cross-layer import `{name}` in `{rel}`.",
                                    lr.get("remediation", "Respect the layer DAG in .harness/boundaries.md."),
                                )

        # Call-based checks
        if isinstance(node, ast.Call):
            chain = _attr_chain(node.func)
            func_name = node.func.attr if isinstance(node.func, ast.Attribute) else (
                node.func.id if isinstance(node.func, ast.Name) else ""
            )

            # PY-DB-01: Raw pool.connection() outside pinned primitives
            if isinstance(node.func, ast.Attribute) and node.func.attr == "connection":
                if not chain.startswith("pinned.") and "pool" in chain.lower():
                    report(
                        node.lineno,
                        "PY-DB-01",
                        f"Direct `{chain}()` checkout risks nested connection-pool self-deadlocks (INV-02).",
                        "Use `pinned.connection(pool)`, `pinned.snapshot(pool)`, or `pinned.transaction(pool)`. "
                        "See .harness/pitfalls/02-db-pool-and-lock-ordering.md (PF-05).",
                    )

            # PY-FILE-01: Non-atomic raw file writes
            if func_name in {"write_text", "write_bytes"}:
                report(
                    node.lineno,
                    "PY-FILE-01",
                    f"Non-atomic `{func_name}()` can truncate user/config files on crash or race concurrently (INV-01).",
                    "Route writes through a single locked atomic helper (`mkstemp` + `flush` + `os.fsync` + `os.replace`). "
                    "See .harness/pitfalls/01-file-writes-and-persistence.md (PF-01).",
                )
            elif isinstance(node.func, ast.Name) and node.func.id == "open" and _open_is_write(node):
                report(
                    node.lineno,
                    "PY-FILE-01",
                    "Direct `open(..., 'w'/'a'/'x'/'+' )` bypasses atomic write & file locking (INV-01).",
                    "Use your project's single `atomic_write(path, data, lock_path=...)` primitive or annotate an audited low-level helper.",
                )

            # PY-SEC-01: Shell injection / shell=True / cmd.exe /c
            if chain in {"os.system", "os.popen"}:
                report(
                    node.lineno,
                    "PY-SEC-01",
                    f"Shell execution via `{chain}()` permits command injection (INV-04).",
                    "Use `subprocess.run([exe, *args], shell=False, timeout=...)` instead.",
                )
            elif (chain.startswith("subprocess.") and func_name in SUBPROCESS_FUNCS) or func_name in SUBPROCESS_FUNCS:
                if _kw_is_true(node, "shell"):
                    report(
                        node.lineno,
                        "PY-SEC-01",
                        f"`{chain or func_name}(..., shell=True)` permits shell metacharacter injection (INV-04).",
                        "Pass an explicit argv list with `shell=False`.",
                    )
                elif _contains_cmd_exe_shell(node):
                    report(
                        node.lineno,
                        "PY-SEC-01",
                        "Embedding commands inside `cmd.exe /c` breaks on Windows `&`/`^`/`%` paths and permits injection (INV-04).",
                        "Invoke the target executable directly with argv list and explicit `env=` (see PF-15).",
                    )

            # PY-NET-01: Outbound HTTP calls without explicit timeout=
            if (
                (chain.startswith(("requests.", "httpx.")) and func_name in RAW_HTTP_FUNCS)
                or chain in {"urllib.request.urlopen", "urlopen"}
            ):
                if not _has_kw(node, "timeout"):
                    report(
                        node.lineno,
                        "PY-NET-01",
                        f"Outbound HTTP call `{chain}()` has no explicit `timeout=` and can hang workers indefinitely (INV-02).",
                        "Pass an explicit `timeout=` (e.g. `timeout=15.0`) and never invoke inside an open DB transaction.",
                    )

            # PY-TIME-01: Naive datetime.now() / deprecated datetime.utcnow()
            if chain in {"datetime.utcnow", "datetime.datetime.utcnow"}:
                report(
                    node.lineno,
                    "PY-TIME-01",
                    f"Naive `{chain}()` produces timezone-ambiguous timestamps.",
                    "Use `datetime.now(timezone.utc)` instead.",
                )
            elif chain in {"datetime.now", "datetime.datetime.now"} and not node.args and not _has_kw(node, "tz"):
                report(
                    node.lineno,
                    "PY-TIME-01",
                    f"Naive `{chain}()` without explicit `tz=` causes local-timezone bugs across servers/clients.",
                    "Pass an explicit timezone: `datetime.now(timezone.utc)`.",
                )

            # PY-REGEX-01: Nested-quantifier ReDoS regex bomb
            if chain.startswith("re.") and func_name in REGEX_FUNCS and node.args:
                pat_arg = node.args[0]
                if isinstance(pat_arg, ast.Constant) and isinstance(pat_arg.value, str):
                    if _has_nested_quantifier(pat_arg.value):
                        report(
                            node.lineno,
                            "PY-REGEX-01",
                            f"Nested-quantifier regex `{pat_arg.value[:60]}` risks catastrophic backtracking (ReDoS).",
                            "Rewrite with linear non-overlapping character classes or a real parser, and add a 300-char hostile timing test (<50ms).",
                        )

        # PY-ERR-01: Bare except or silent `except Exception: pass`
        if isinstance(node, ast.ExceptHandler):
            if node.type is None:
                report(
                    node.lineno,
                    "PY-ERR-01",
                    "Bare `except:` swallows KeyboardInterrupt, SystemExit, and framework cancellation errors (INV-05).",
                    "Catch specific exception types and explicitly re-raise cancellation/workflow exceptions.",
                )
            elif (
                isinstance(node.type, ast.Name)
                and node.type.id in {"Exception", "BaseException"}
                and len(node.body) == 1
                and isinstance(node.body[0], ast.Pass)
            ):
                report(
                    node.lineno,
                    "PY-ERR-01",
                    f"Silent `except {node.type.id}: pass` hides real failures and framework replay errors (INV-05).",
                    "Catch the narrow expected exception, log/handle it explicitly, and re-raise workflow/cancellation errors.",
                )

    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Python architectural & safety invariants via AST.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--roots", nargs="*", help="Override scan roots")
    args = parser.parse_args(argv)

    repo_root = Path.cwd()
    cfg_path = Path(args.config)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")).get("python", {}) if cfg_path.is_file() else {}

    roots = args.roots if args.roots is not None else cfg.get("roots", ["src", "scripts"])
    ignore = cfg.get("ignore_globs", [])

    files: list[Path] = []
    for r in roots:
        p = Path(r)
        if not p.exists():
            continue
        if p.is_file() and p.suffix == ".py":
            files.append(p)
        elif p.is_dir():
            for f in files_under(p):
                rel = _norm(f, repo_root)
                if f.suffix == ".py" and not _matches_any(rel, ignore):
                    files.append(f)

    all_violations: list[Violation] = []
    for f in files:
        all_violations.extend(check_file(f, _norm(f, repo_root), cfg))

    if all_violations:
        print(f"FAIL [python-invariants]: {len(all_violations)} violation(s) across {len(files)} file(s):\n")
        for v in all_violations:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Remediation: {v.remediation}\n")
        return 1

    print(f"OK [python-invariants]: 0 violations ({len(files)} Python file(s) scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
