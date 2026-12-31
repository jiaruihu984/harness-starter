#!/usr/bin/env python3
"""Negative tests for process that must fit the size of a change without the owner asking (zero deps)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from selftest_live_hooks import EDIT, SHELL_BUG, STOP, hook
from selftest_repo import check, commit, make_repo, run, write

VERDICT = """## Live Verdict

- **Verdict**: PASS
- **Diff**: `{digest}`
- **Ran**: Opened the page and saved twice
- **Before**: The second save was lost
- **After**: Both saves were kept
- **Evidence**: out.txt shows both rows
- **Notes**: None
"""


def shell(repo: Path, sid: str = "s1", **kw: object) -> tuple[int, str]:
    return hook(repo, EDIT, tool_name="Bash", tool_input={"command": "true"}, session_id=sid, **kw)


def start(repo: Path, sid: str = "s1") -> None:
    hook(repo, STOP, hook_event_name="SessionStart", session_id=sid)


def stop(repo: Path, sid: str = "s1") -> str:
    code, out = hook(repo, STOP, hook_event_name="Stop", session_id=sid)
    return out if code == 0 else f"exit {code}: {out}"


def code_lines(count: int) -> str:
    return "".join(f"V{i} = {i}\n" for i in range(count))


def test_shell_edits(repo: Path) -> None:
    write(repo, "src/legacy.py", SHELL_BUG)
    run(repo, sys.executable, "harness/checks/ratchet.py", "--record", "--allow-increase", ok=True)
    commit(repo)
    run(repo, "git", "checkout", "-q", "-b", "other", ok=True)
    write(repo, "src/theirs.py", SHELL_BUG)
    commit(repo)
    run(repo, "git", "checkout", "-q", "-", ok=True)
    start(repo)
    check("a command that changes nothing is silent", shell(repo), (0, ""))
    write(repo, "src/bad.py", SHELL_BUG)
    code, out = shell(repo)
    check("a violation written by a command is reported", (code, "PY-SEC-01" in out, "legacy.py" in out), (2, True, False))
    check("and not repeated for every later command", shell(repo), (0, ""))
    write(repo, "src/bad.py", SHELL_BUG + "x = 1\n")
    check("but again when the file changes", shell(repo)[0], 2)
    (repo / "src/bad.py").unlink()
    check("a deletion is fine", shell(repo), (0, ""))
    run(repo, "git", "checkout", "-q", "other", ok=True)
    check("code that arrives with a branch is not this session's edit", shell(repo), (0, ""))


def test_scan_scope(repo: Path) -> None:
    write(repo, ".gitignore", ".harness/evidence/\n__pycache__/\nold/\n")
    write(repo, "old/requirements.txt", "nose>=1.3\n")
    write(repo, "src/old/a.py", SHELL_BUG)
    write(repo, "src/old/a.ts", "console.log(document.write(x));\nel.innerHTML = x;\n")
    ratchet = (sys.executable, "harness/checks/ratchet.py", "--check")
    run(repo, *ratchet, ok=True)
    write(repo, "src/new.ts", "el.innerHTML = x;\n")
    check("a new file that is not ignored is scanned", run(repo, *ratchet).returncode, 1)


def test_size_stages(repo: Path) -> None:
    def request() -> tuple[int, bool]:
        code, out = hook(repo, STOP, hook_event_name="UserPromptSubmit", session_id="s1", prompt="build it")
        return code, "plan BEFORE writing" in out

    start(repo)
    check("every request starts with sizing the task", request(), (0, True))
    write(repo, "src/a.py", code_lines(60))
    check("a small change hears nothing", shell(repo), (0, ""))
    write(repo, "tests/test_a.py", code_lines(900) + "def test_a():\n    assert V1 == 1\n")
    write(repo, "prototypes/a.html", "<p>x</p>\n" * 900)
    write(repo, "package-lock.json", "{}\n" * 900)
    check("tests, prototypes and lock files do not count", shell(repo), (0, ""))
    write(repo, "src/a.py", code_lines(120))
    out = json.loads(shell(repo)[1])
    check("a medium change without a plan is told so", ("Existing solutions" in out["hookSpecificOutput"]["additionalContext"], "continue" in out), (True, False))
    write(repo, "src/a.py", code_lines(150))
    check("once", shell(repo), (0, ""))

    write(repo, "src/b.py", code_lines(700))
    out = json.loads(shell(repo)[1])
    check("a large change waits for the owner", (out["continue"], "暂" in out["stopReason"] or "停" in out["stopReason"]), (False, True))
    write(repo, "src/b.py", code_lines(720))
    check("the owner's go-ahead holds", shell(repo), (0, ""))
    commit(repo)
    write(repo, "src/c.py", code_lines(700))
    write(repo, "src/d.py", "D = 1\n")
    start(repo, "s3")
    write(repo, "src/d.py", "D = 2\n")
    check("what was there before the session is not its work", shell(repo, "s3"), (0, ""))
    config = repo / "harness/config.json"
    config.write_text(config.read_text(encoding="utf-8").replace('"standard"', '"lean"', 1), encoding="utf-8")
    start(repo, "s4")
    write(repo, "src/e.py", code_lines(900))
    check("lean stays out of the way", (shell(repo, "s4"), request()), ((0, ""), (0, False)))


def test_plan_first(repo: Path) -> None:
    before = "harness/checks/before_edit_hook.py"

    def attempt(tool: str, sid: str = "s1", **values: object) -> int:
        return hook(repo, before, tool_name=tool, tool_input=values, session_id=sid)[0]

    start(repo)
    big = code_lines(120)
    app = str(repo / "src/app.py")
    heredoc = f"cat > src/app.py <<'X'\n{big}X"
    check("a small write is free", attempt("Write", file_path=app, content=code_lines(40)), 0)
    check("a big one needs a plan", attempt("Write", file_path=app, content=big), 2)
    check("also through several edits", attempt("MultiEdit", file_path=app, edits=[{"old_string": "", "new_string": code_lines(60)}] * 2), 2)
    for command in (heredoc, f"cat <<'X' | tee src/app.py\n{big}X", f"mkdir -p src && cat <<X > 'src/app.py'\n{big}X"):
        check(f"also through the shell: {command[:24]}", attempt("Bash", command=command), 2)
    arrows = "def f() -> None: ...\nif a > b or c >= 1:\n    x = lambda: 1 > 0\n<p>text\n> quote\n" * 30
    free = {
        "analysis": f"python3 - <<'X'\n{arrows}X",
        "analysis piped on": f"python3 - <<'X' > out.py\n{arrows}X",
        "tests": f"cat > tests/test_x.py <<'X'\n{arrows}X",
        "prototype": f"cat > web/prototypes/a.html <<'X'\n{arrows}X",
        "prose": f"cat > docs/a.md <<'X'\n{arrows}X",
        "the plan": f"cat > .harness/tasks/y/plan.md <<'X'\n{arrows}X",
        "outside": f"cat > /tmp/app.py <<'X'\n{arrows}X",
        "outside in a subshell": f"(cd /tmp && cat > app.py <<'X'\n{arrows}X\n)",
        "piped on": f"cat <<'X' | python3 - > src/gen.py\n{arrows}X",
        "outside after cd": f"cd /tmp && cat > app.py <<'X'\n{arrows}X",
        "a variable": f"S=/tmp/x; cat > $S/app.py <<'X'\n{arrows}X",
        "a message": f"gh pr create --body \"$(cat <<'X'\n{arrows}X\n)\"",
        "a filter": "\n".join(["grep -c '=>' src/a.ts > /dev/null 2>&1"] * 120),
    }
    for name, command in free.items():
        check(f"honest shell work is free: {name}", attempt("Bash", command=command), 0)
    write(repo, "src/long.py", code_lines(180))
    write(repo, "tests/test_long.py", "def test_long():\n    assert 1 + 1 == 2\n")
    commit(repo)
    long = str(repo / "src/long.py")
    check("rewriting a file counts only what differs", attempt("Write", file_path=long, content=code_lines(180) + "X = 1\n"), 0)
    check("rewriting all of it counts", attempt("Write", file_path=long, content=big.replace("V", "W")), 2)
    check("so are tests", attempt("Write", file_path=str(repo / "tests/test_a.py"), content=big), 0)
    write(repo, "src/app.py", code_lines(80))
    check("growing step by step does not avoid it", attempt("Write", file_path=str(repo / "src/b.py"), content=code_lines(30)), 2)

    plan = ".harness/tasks/x/plan.md"
    write(repo, plan, "- **Goal**: <what>\n- **Slices**: one\n")
    out = hook(repo, before, tool_name="Write", tool_input={"file_path": app, "content": big}, session_id="s1")[1]
    check("an empty plan is no plan, and the gaps are named", "lacks: Goal, Existing solutions, Slices, Not doing" in out, True)
    fields = ("Goal", "Existing solutions", "Slices", "Not doing")
    write(repo, plan, "".join(f"- **{name}**：something concrete here\n" for name in fields))
    check("a settled plan opens the way", attempt("Bash", command=heredoc), 0)
    (repo / "src/app.py").unlink()
    commit(repo)
    start(repo, "s2")
    check("an old plan does not cover new work", attempt("Write", "s2", file_path=app, content=big), 2)


def test_new_and_moved(repo: Path) -> None:
    run(repo, "git", "update-ref", "-d", "HEAD", ok=True)
    start(repo)
    write(repo, "src/a.py", code_lines(200))
    check("a repository without commits is measured too", "plan" in shell(repo)[1], True)
    write(repo, "src/b.py", code_lines(700))
    check("and paused", json.loads(shell(repo)[1])["continue"], False)
    write(repo, "tests/test_a.py", "def test_a():\n    assert 1 + 1 == 2\n")
    commit(repo)
    start(repo, "s2")
    write(repo, "data/big.json", "[1]\n" * 900)
    run(repo, "git", "mv", "src/b.py", "src/c.py", ok=True)
    check("moves and data are not new code", shell(repo, "s2"), (0, ""))


def test_done_needs_a_verdict(repo: Path) -> None:
    gate = (sys.executable, "harness/checks/gate.py", "--fast")
    run(repo, "git", "update-ref", "refs/remotes/origin/main", "HEAD", ok=True)
    start(repo)
    write(repo, "prototypes/a.html", "<p>x</p>\n" * 300)
    check("a prototype is not unverified work", stop(repo), "")
    write(repo, "tests/test_a.py", "def test_a():\n    assert 1 + 1 == 2\n")
    write(repo, "src/a.py", code_lines(30))
    run(repo, *gate, ok=True)
    check("a small change may end", stop(repo), "")
    write(repo, "src/a.py", code_lines(130))
    run(repo, *gate, ok=True)
    out = json.loads(stop(repo))
    check("a bigger one is held for a verdict", (out["decision"], "/verify-change" in out["reason"], "未独立验收" in out["systemMessage"]), ("block", True, True))
    check("once, so it cannot loop", stop(repo), "")

    commit(repo)
    template = run(repo, sys.executable, "harness/checks/check_live_verdict.py", "--template", ok=True).stdout
    digest = template.split("**Diff**: `")[1].split("`")[0]
    write(repo, f".harness/verdicts/{digest}.md", VERDICT.format(digest=digest))
    start(repo, "s2")
    records = repo / ".git/harness"
    sessions = json.loads((records / "sessions.json").read_text(encoding="utf-8"))
    sessions["s2"] = run(repo, "git", "rev-parse", "origin/main^{tree}", ok=True).stdout.strip()
    (records / "sessions.json").write_text(json.dumps(sessions), encoding="utf-8")
    check("a saved PASS for this code is enough", stop(repo, "s2"), "")
    write(repo, "uv.lock", "version = 1\n")
    run(repo, *gate, ok=True)
    check("a lock file made by a tool does not undo it", stop(repo, "s2"), "")
    (repo / "uv.lock").unlink()
    write(repo, "src/a.py", code_lines(140))
    run(repo, *gate, ok=True)
    check("but not for the next version", json.loads(stop(repo, "s2"))["decision"], "block")


def test_old_hook_settings_are_updated(repo: Path) -> None:
    script = "harness/checks/merge_hooks.py"
    path = repo / ".claude/settings.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data["hooks"]["PostToolUse"][0]
    entry["matcher"] = "Edit|Write|MultiEdit"
    entry["hooks"].append({"type": "command", "command": "mine.sh"})
    path.write_text(json.dumps(data), encoding="utf-8")
    check("hooks that miss shell commands are not on", run(repo, sys.executable, script, "--check").returncode, 1)
    run(repo, sys.executable, script, ok=True)
    run(repo, sys.executable, script, "--check", ok=True)
    after = json.loads(path.read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
    check("the owner's hook keeps its own scope", [e["matcher"] for e in after if "mine.sh" in json.dumps(e)], ["Edit|Write|MultiEdit"])
    check("ours runs once", json.dumps(after).count("post_edit_hook.py"), 1)


def main() -> int:
    for test in (test_shell_edits, test_scan_scope, test_size_stages, test_plan_first, test_new_and_moved, test_done_needs_a_verdict, test_old_hook_settings_are_updated):
        with tempfile.TemporaryDirectory() as tmp:
            test(make_repo(Path(tmp).resolve() / "repo"))
    print("OK [selftest-session-change]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
