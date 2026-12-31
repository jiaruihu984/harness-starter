#!/usr/bin/env python3
"""Claude Code PreToolUse hook: no large piece of product code before its plan is settled (zero deps).

A reminder alone did not hold: in a real run the agent read it and wrote 3000 lines at once. So a write that
takes the uncommitted change past "small" is refused until this work has a short plan (`session_change.py`).
Only writes whose file and content are certain count: edit tools, and a heredoc redirected into a file. Any
other command may be honest reading, so it runs, and `post_edit_hook.py` measures what it really changed.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from gate_state import GitError, find_root
from session_change import NEEDS_PLAN, needs_plan, plan_gaps

HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
CHANGE_DIR = re.compile(r"(?:^|&&|;|\(|\bthen\b|\bdo\b)\s*(?:cd|pushd)\s+(\"[^\"]*\"|'[^']*'|[^\s;&|]+)")
TARGET = re.compile(r"(?:(?<![0-9&>])(>>?)|\btee\s+(-a\s+)?)\s*(\"[^\"]*\"|'[^']*'|[^\s\"'<>|;&()]+)")
WRITER = re.compile(r"\s*(?:.*(?:&&|;|\()\s*)?(?:cat|tee)\b")
PIPED_ON = re.compile(r"\|(?!\s*tee\b)")
UNKNOWN = re.compile(r"[$`~]")


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _heredoc_writes(command: str, cwd: Path) -> dict[Path, str]:
    """{file: new content} for `cat > file <<X` and `cat <<X | tee file`, following plain `cd`s."""
    writes: dict[Path, str] = {}
    folder: Path | None = cwd
    lines = iter(command.splitlines())
    for line in lines:
        for raw in CHANGE_DIR.findall(line):
            name = raw.strip("\"'")
            folder = None if folder is None or UNKNOWN.search(name) or name == "-" else folder / name
        start = HEREDOC.search(line)
        if not start:
            continue
        body = []
        for text in lines:
            if text.strip() == start.group(2):
                break
            body.append(text)
        target = TARGET.search(line)
        if not target or not WRITER.match(line[: start.start()]) or PIPED_ON.search(line[start.end() :]):
            continue
        name = target.group(3).strip("\"'")
        if UNKNOWN.search(name) or (folder is None and not Path(name).is_absolute()):
            continue
        path = ((folder or cwd) / name).resolve()
        appended = target.group(1) == ">>" or target.group(2)
        writes[path] = (writes.get(path, _text(path)) if appended else "") + "\n".join(body) + "\n"
    return writes


def proposed(tool: str, values: dict, cwd: Path) -> dict[Path, str]:
    """{file: content it would have} for the writes this call is certain to make."""
    if tool in {"Bash", "PowerShell"}:
        return _heredoc_writes(str(values.get("command") or ""), cwd)
    if not values.get("file_path"):
        return {}
    path = (cwd / values["file_path"]).resolve()
    if "content" in values:
        return {path: str(values["content"])}
    text = _text(path)
    for edit in values.get("edits") or [values]:
        old, new = str(edit.get("old_string") or ""), str(edit.get("new_string") or "")
        text = text.replace(old, new, -1 if edit.get("replace_all") else 1) if old else text + new
    return {path: text}


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        cwd = Path(payload.get("cwd") or Path.cwd()).resolve()
        writes = proposed(str(payload.get("tool_name") or ""), payload.get("tool_input") or {}, cwd)
        by_root: dict[Path, dict[str, str]] = {}
        for path, text in writes.items():
            root = find_root(path.parent)
            if path.is_relative_to(root):
                by_root.setdefault(root, {})[path.relative_to(root).as_posix()] = text
        session_id = str(payload.get("session_id") or "")
        blocked = [root for root, files in by_root.items() if needs_plan(root, session_id, files)]
        if not blocked:
            return 0
        gaps = [gap for root in blocked for gap in plan_gaps(root, session_id)]
    except (GitError, OSError, ValueError) as exc:
        print(json.dumps({"systemMessage": f"⚠️ harness could not check whether this change has a plan: {exc}"}))
        return 0
    sys.stderr.write("\n".join([NEEDS_PLAN, *gaps]))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
