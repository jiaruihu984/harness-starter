#!/usr/bin/env python3
"""Claude Code Stop hook: verifies the agent actually ran checks before declaring done.

Prevents the classic failure mode where an agent edits code, forgets to run
`local-gate`, and tells a zero-code-reading owner "all fixed!" without proof.

Respects `stop_hook_active: true` so it NEVER traps an agent in an infinite stop loop.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def _read_piped_stdin() -> str:
    if sys.stdin is None or sys.stdin.isatty():
        return ""
    if os.name == "nt":
        import ctypes
        import msvcrt

        try:
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
            k32 = ctypes.windll.kernel32
            ftype = k32.GetFileType(handle)
            if ftype == 1:  # FILE_TYPE_DISK (redirected file)
                return sys.stdin.read().strip()
            if ftype == 3:  # FILE_TYPE_PIPE
                avail = ctypes.c_ulong(0)
                for _ in range(3):
                    if k32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(avail), None) and avail.value > 0:
                        return sys.stdin.read().strip()
                    time.sleep(0.01)
                return ""
            return ""
        except OSError:
            return ""
    import select

    try:
        ready, _, _ = select.select([sys.stdin], [], [], 0.03)
        return sys.stdin.read().strip() if ready else ""
    except (OSError, ValueError):
        return ""


def _read_hook_payload() -> dict:
    raw = _read_piped_stdin()
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _changed_code_files(repo_root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        return []
    out: list[str] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        rel = line[3:].strip().split(" -> ")[-1]
        if rel.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")):
            out.append(rel)
    return out


def _latest_mtime(repo_root: Path, rels: list[str]) -> float:
    latest = 0.0
    for rel in rels:
        p = repo_root / rel
        if p.is_file():
            latest = max(latest, p.stat().st_mtime)
    return latest


def main() -> int:
    payload = _read_hook_payload()
    if payload.get("stop_hook_active"):
        return 0

    repo_root = Path.cwd()
    changed = _changed_code_files(repo_root)
    if not changed:
        return 0

    stamp = repo_root / ".harness" / ".last-gate-ok"
    stamp_mtime = stamp.stat().st_mtime if stamp.is_file() else 0.0
    latest_edit = _latest_mtime(repo_root, changed)

    if stamp_mtime < latest_edit:
        sys.stderr.write(
            "[harness:stop-gate] Unverified code edits detected since the last passing local-gate:\n"
            f"  Changed files ({len(changed)}): {', '.join(changed[:6])}"
            + (" ..." if len(changed) > 6 else "")
            + "\n"
            "Run `./scripts/local-gate.sh --fast` (or `.\\scripts\\local-gate.ps1 -Fast`) and include real proof + Test Integrity Audit before finishing.\n"
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
