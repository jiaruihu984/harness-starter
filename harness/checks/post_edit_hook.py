#!/usr/bin/env python3
"""Claude Code PostToolUse hook: check the edited file right away, with the same rules as the gate.

It goes through `ratchet.py`, so debt the owner already accepted stays accepted and only new
violations are sent back to the agent.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from gate_state import find_root


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        edited = (payload.get("tool_input") or {}).get("file_path")
        if not edited:
            return 0
        target = (Path(payload.get("cwd") or Path.cwd()) / edited).resolve()
        root = find_root(target.parent)
        if not target.is_file() or not target.is_relative_to(root):
            return 0
        cmd = [sys.executable, "harness/checks/ratchet.py", "--check", "--files", target.relative_to(root).as_posix()]
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"[harness:post-edit] could not check this edit: {exc}\n")
        return 2
    if proc.returncode == 0:
        return 0
    sys.stderr.write(f"[harness:post-edit] Fix this before continuing:\n\n{proc.stdout}{proc.stderr}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
