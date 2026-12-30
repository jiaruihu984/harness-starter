#!/usr/bin/env python3
"""Claude Code SessionStart + Stop hook: no quiet "done" on code the gate has not passed.

SessionStart activates the git hooks (a fresh clone has them off), records the starting code state and points the agent at paused work.
Stop blocks once while any code changed in this session has not passed `local-gate`. If the agent
stops anyway, the owner sees a warning, because a hook must never trap an agent in a loop.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from gate_state import GitError, find_root, git, start_session, unverified_files

BLOCK = """[harness:stop-gate] {count} changed code file(s) have not passed the gate: {files}
Run `./scripts/local-gate.sh --fast` (Windows: `.\\scripts\\local-gate.ps1 -Fast`) and fix what it reports.
Only stopping to ask a question, or unable to pass? Tell the owner plainly that this work is UNVERIFIED and why.
"""
WARN = "⚠️ 未验证 / UNVERIFIED: AI 停下时，有 {count} 个改动过的代码文件没有通过检查：{files}。先别当作已完成。"


def paused_tasks(root: Path) -> list[str]:
    found = []
    for note in sorted((root / ".harness" / "tasks").glob("*/resume.md")):
        text = note.read_text(encoding="utf-8", errors="replace")
        if "Status: paused" in text:
            found.append(note.relative_to(root).as_posix())
    return found


def _summary(files: list[str]) -> str:
    return ", ".join(files[:6]) + (" ..." if len(files) > 6 else "")


def _activate_git_hooks(root: Path) -> None:
    try:
        current = git(root, "config", "core.hooksPath")
    except GitError:
        git(root, "config", "core.hooksPath", ".githooks")
        return
    if (root / current).resolve() != (root / ".githooks").resolve():
        print(f"[harness] Git hooks point at `{current}`, so commits and pushes are NOT gated here. Tell the owner.")


def _start(root: Path, session_id: str) -> int:
    _activate_git_hooks(root)
    if tasks := paused_tasks(root):
        print("[harness] Paused work exists: " + ", ".join(tasks))
        print("Tell the owner about it, and use `/pause-resume` if they want to continue it.")
    start_session(root, session_id)
    return 0


def _stop(root: Path, session_id: str, blocked_before: bool) -> int:
    files = unverified_files(root, session_id)
    if not files:
        return 0
    if blocked_before:
        print(json.dumps({"systemMessage": WARN.format(count=len(files), files=_summary(files))}))
        return 0
    sys.stderr.write(BLOCK.format(count=len(files), files=_summary(files)))
    return 2


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        root = find_root(Path(payload.get("cwd") or Path.cwd()).resolve())
        session_id = str(payload.get("session_id") or "")
        if payload.get("hook_event_name") == "SessionStart":
            return _start(root, session_id)
        return _stop(root, session_id, bool(payload.get("stop_hook_active")))
    except (GitError, OSError, ValueError) as exc:
        print(json.dumps({"systemMessage": f"⚠️ harness stop-gate could not check this session: {exc}"}))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
