#!/usr/bin/env python3
"""Claude Code PostToolUse hook: check changed files right away, with the same rules as the gate.

An edit names its file. A shell command does not, so git tells which files it changed; without that,
an agent that edits through scripts meets every rule only at the end.
Rules go through `ratchet.py`, so debt the owner already accepted stays accepted.
As the uncommitted change grows, the matching step is asked for (`session_change.py`).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from gate_state import GitError, find_root
from session_change import PLAN, files_since_last_look, stage

SHELLS = {"Bash", "PowerShell"}
MAX_LISTED = 200
PAUSE = (
    "⏸️ 改动变大了，先停一下 / PAUSED: 还没提交的产品代码已有 {files} 个文件、{lines} 行。"
    "这比一次能看清楚的多。可以回复「继续」，或者「先拆小块」，或者问我「多做了什么」。"
)
PAUSED_AGENT = (
    "[harness:size] This turn was paused because {files} uncommitted product file(s), {lines} line(s) exceed "
    "`diff_discipline` in harness/config.json. The owner decides: go on only if they say so. Otherwise tell them in plain "
    "words what they asked for and what was added beyond it, and propose slices that are verified and committed one by one."
)

MEDIUM = (
    "[harness:size] This is no longer a small edit ({files} product file(s), {lines} line(s)) and it has no plan. Stop adding code "
    "and settle that first.\n"
)


def _files(root: Path, cwd: Path, payload: dict) -> list[str]:
    if payload.get("tool_name") in SHELLS:
        return files_since_last_look(root, str(payload.get("session_id") or ""))
    edited = (payload.get("tool_input") or {}).get("file_path")
    if not edited:
        return []
    target = (cwd / edited).resolve()
    return [target.relative_to(root).as_posix()] if target.is_file() and target.is_relative_to(root) else []


def _violations(root: Path, files: list[str]) -> str:
    scope = ["--files", *files] if len(files) <= MAX_LISTED else []
    cmd = [sys.executable, "harness/checks/ratchet.py", "--check", *scope]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    report = proc.stdout[max(proc.stdout.find("FAIL [ratchet]"), 0):]
    return f"[harness:post-edit] Fix this before continuing:\n\n{report}{proc.stderr}" if proc.returncode else ""


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        cwd = Path(payload.get("cwd") or Path.cwd()).resolve()
        edited = (payload.get("tool_input") or {}).get("file_path")
        root = find_root((cwd / edited).resolve().parent if edited else cwd)
        files = _files(root, cwd, payload)
        if not files:
            return 0
        problems = _violations(root, files)
        grown = stage(root, str(payload.get("session_id") or ""))
    except (GitError, OSError, ValueError) as exc:
        sys.stderr.write(f"[harness:post-edit] could not check this change: {exc}\n")
        return 2
    if not grown:
        sys.stderr.write(problems)
        return 2 if problems else 0
    kind, count, lines = grown
    note = PAUSED_AGENT.format(files=count, lines=lines) if kind == "large" else MEDIUM.format(files=count, lines=lines) + PLAN
    if problems:
        note += f"\n\n{problems}"
    output: dict[str, object] = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}
    if kind == "large":
        output |= {"continue": False, "stopReason": PAUSE.format(files=count, lines=lines)}
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
