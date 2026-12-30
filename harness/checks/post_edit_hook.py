#!/usr/bin/env python3
"""Live PostToolUse single-file invariant hook (<200ms, zero dependencies).

Moves guardrails from "post-hoc commit time" into the live edit loop (@poteto cadence):
every time an agent edits/writes a single file, immediately checks ONLY that file for
hard P0 safety bugs, path-boundary breaches, ReDoS regexes, obsolete stacks, and
test-cheating skips.

Exit codes:
  0  Clean (or non-code file) — silent so zero context tokens are wasted.
  2  Hard violation found — prints actionable fix instructions to stderr so
     Claude Code / agent harnesses feed the correction back immediately.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PY_EXTS = {".py"}
TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
MANIFEST_NAMES = {
    "package.json",
    "pyproject.toml",
    ".eslintrc",
    ".eslintrc.json",
    ".eslintrc.js",
    ".eslintrc.cjs",
    ".eslintrc.yml",
    ".eslintrc.yaml",
    "tslint.json",
}


def _extract_file_from_stdin() -> str | None:
    if sys.stdin is None or sys.stdin.isatty():
        return None
    raw = ""
    if os.name == "nt":
        import ctypes
        import msvcrt

        try:
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
            k32 = ctypes.windll.kernel32
            ftype = k32.GetFileType(handle)
            if ftype == 1:
                raw = sys.stdin.read().strip()
            elif ftype == 3:
                avail = ctypes.c_ulong(0)
                for _ in range(3):
                    if k32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(avail), None) and avail.value > 0:
                        raw = sys.stdin.read().strip()
                        break
                    time.sleep(0.01)
        except OSError:
            return None
    else:
        import select

        try:
            ready, _, _ = select.select([sys.stdin], [], [], 0.03)
            raw = sys.stdin.read().strip() if ready else ""
        except (OSError, ValueError):
            return None
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    tool_input = payload.get("tool_input") or {}
    tool_resp = payload.get("tool_response") or {}
    for candidate in (
        tool_input.get("file_path"),
        tool_input.get("path"),
        tool_input.get("Path"),
        tool_resp.get("filePath"),
        payload.get("file_path"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def _is_test_path(p: Path) -> bool:
    s = p.as_posix()
    name = p.name
    return (
        "/tests/" in f"/{s}"
        or "/__tests__/" in f"/{s}"
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
    )


def _run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    out = "\n".join(x for x in ((proc.stdout or "").strip(), (proc.stderr or "").strip()) if x)
    return proc.returncode, out


def check_single_file(target: Path, repo_root: Path) -> list[str]:
    if not target.is_file():
        return []
    rel = target.resolve().as_posix()
    try:
        rel = target.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        pass

    # Skip internal harness templates & generated dirs
    if any(seg in rel.split("/") for seg in (".git", "node_modules", "__pycache__", ".venv", "dist", "build")):
        return []
    if rel.startswith("harness/checks/test_templates/"):
        return []

    checks_dir = repo_root / "harness" / "checks"
    if not checks_dir.is_dir():
        return []

    cmds: list[list[str]] = []
    is_py = target.suffix in PY_EXTS
    is_ts = target.suffix in TS_EXTS
    is_test = _is_test_path(target)
    is_manifest = target.name in MANIFEST_NAMES or (target.name.startswith("requirements") and target.suffix == ".txt")

    if (is_py or is_ts) and not is_test:
        cmds.append([sys.executable, str(checks_dir / "check_architecture.py"), "--roots", str(target)])
    if is_py and not is_test:
        cmds.append([sys.executable, str(checks_dir / "check_python_invariants.py"), "--roots", str(target)])
        cmds.append([sys.executable, str(checks_dir / "check_stack_freshness.py"), "--roots", str(target)])
    if is_ts and not is_test:
        cmds.append(["node", str(checks_dir / "check_ts_invariants.mjs"), "--roots", str(target)])
    if is_test and (is_py or is_ts):
        cmds.append([sys.executable, str(checks_dir / "check_test_integrity.py"), "--roots", str(target)])
    if is_manifest:
        cmds.append([sys.executable, str(checks_dir / "check_stack_freshness.py"), "--roots", str(target.parent)])

    failures: list[str] = []
    for cmd in cmds:
        try:
            rc, out = _run(cmd, repo_root)
        except FileNotFoundError:
            continue
        if rc != 0 and out:
            failures.append(out)
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Live PostToolUse single-file invariant hook.")
    parser.add_argument("--file", help="Explicit file path to check (overrides stdin hook JSON).")
    args = parser.parse_args(argv)

    file_arg = args.file or _extract_file_from_stdin()
    if not file_arg:
        return 0

    repo_root = Path.cwd()
    target = Path(file_arg)
    if not target.is_absolute():
        target = repo_root / target

    failures = check_single_file(target, repo_root)
    if failures:
        sys.stderr.write(
            f"[harness:post-edit] Caught violation immediately in {target.name} — fix before continuing:\n\n"
        )
        sys.stderr.write("\n\n".join(failures) + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
