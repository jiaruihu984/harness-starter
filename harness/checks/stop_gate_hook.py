#!/usr/bin/env python3
"""Claude Code SessionStart, UserPromptSubmit + Stop hook: no quiet "done" on code the gate has not passed.

SessionStart activates the git hooks (a fresh clone has them off), records the starting code state and points the agent at paused work.
UserPromptSubmit has the agent size the task, look for existing solutions and slice it before any code is written.
Stop blocks once while any code changed in this session has not passed `local-gate`. If the agent
stops anyway, the owner sees a warning, because a hook must never trap an agent in a loop.
Once the gate has passed, a sizable change without an independent verdict is held back once as well.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from gate_state import GitError, find_root, git, start_session, unverified_files
from session_change import before_coding, missing_verdict

BLOCK = """[harness:stop-gate] {count} changed code file(s) have not passed the gate: {files}
Run `./scripts/local-gate.sh --fast` (Windows: `.\\scripts\\local-gate.ps1 -Fast`) and fix what it reports.
Only stopping to ask a question, or unable to pass? Tell the owner plainly that this work is UNVERIFIED and why.
"""
WARN = "⚠️ 未验证 / UNVERIFIED: AI 停下时，有 {count} 个改动过的代码文件没有通过检查：{files}。先别当作已完成。"

NO_VERDICT = """[harness:verdict] The gate passed, but {lines} changed line(s) of product code have no independent verdict.
Finished? Use `/verify-change` now: the owner of this harness has approved starting a subagent for that. Not finished, or no
subagent possible? Say plainly that nobody but you has verified this. Never write the verdict yourself.
"""
NO_VERDICT_OWNER = "🔎 未独立验收 / NOT INDEPENDENTLY VERIFIED: 检查通过了，但 {lines} 行产品代码还没有由没写代码的 AI 实际用过。没看到 PASS 之前，先别当作完成。"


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
        if lines := missing_verdict(root, session_id):
            message = {"decision": "block", "reason": NO_VERDICT.format(lines=lines), "systemMessage": NO_VERDICT_OWNER.format(lines=lines)}
            print(json.dumps(message))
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
        if payload.get("hook_event_name") == "UserPromptSubmit":
            print(before_coding(root))
            return 0
        return _stop(root, session_id, bool(payload.get("stop_hook_active")))
    except (GitError, OSError, ValueError) as exc:
        print(json.dumps({"systemMessage": f"⚠️ harness stop-gate could not check this session: {exc}"}))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
