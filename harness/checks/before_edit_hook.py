#!/usr/bin/env python3
"""Claude Code PreToolUse hook: no large piece of product code before its plan is settled (zero deps).

A reminder alone did not hold: in a real run the agent read it and wrote 3000 lines at once. So a write that
takes the uncommitted change past "small" is refused until this work has a short plan (`session_change.py`).
Shell commands are read for the files they write; what slips through is caught right after by `post_edit_hook.py`.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from gate_state import GitError, find_root
from session_change import NEEDS_PLAN, counts_as_product, needs_plan

FILE_NAME = r"""["']?([^\s"'<>|;&()]+)"""
SHELL_WRITES = re.compile(
    rf"(?:(?<![0-9&])>>?\s*|\btee\s+(?:-a\s+)?){FILE_NAME}"
    r"""|\bopen\(\s*["']([^"']+)["']\s*,\s*["'][wax]"""
    r"""|\bPath\(\s*["']([^"']+)["']\s*\)\.write_"""
    r"""|\bwriteFile(?:Sync)?\(\s*["']([^"']+)["']"""
)


def _line_count(text: object) -> int:
    return len(str(text or "").splitlines())


def proposed(tool: str, values: dict) -> tuple[list[str], int]:
    """(files, lines) this call is about to write, as far as its input shows."""
    if tool in {"Bash", "PowerShell"}:
        command = str(values.get("command") or "")
        return [next(filter(None, match)) for match in SHELL_WRITES.findall(command)], _line_count(command)
    edits = values.get("edits") or [values]
    lines = sum(_line_count(edit.get("content") or edit.get("new_string")) for edit in edits)
    return [str(values.get("file_path") or "")], lines


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        cwd = Path(payload.get("cwd") or Path.cwd()).resolve()
        names, lines = proposed(str(payload.get("tool_name") or ""), payload.get("tool_input") or {})
        targets = [(cwd / name).resolve() for name in names if name]
        root = find_root(targets[0].parent if targets else cwd)
        product = {p.relative_to(root).as_posix() for p in targets if p.is_relative_to(root)}
        product = {rel for rel in product if counts_as_product(rel)}
        if not product or not needs_plan(root, str(payload.get("session_id") or ""), product, lines):
            return 0
    except (GitError, OSError, ValueError) as exc:
        print(json.dumps({"systemMessage": f"⚠️ harness could not check whether this change has a plan: {exc}"}))
        return 0
    sys.stderr.write(NEEDS_PLAN)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
