#!/usr/bin/env python3
"""Negative tests for the live hooks, the fast gate and diff discipline (zero deps).

Every case is a way v3.0 let unverified work through, or blocked work that was fine.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from selftest_repo import check, commit, make_repo, run, write

STOP = "harness/checks/stop_gate_hook.py"
EDIT = "harness/checks/post_edit_hook.py"
SHELL_BUG = "import os\nos.system('whoami')\n"


def hook(repo: Path, script: str, *, delay: float = 0, cwd: Path | None = None, **payload: object) -> tuple[int, str]:
    payload.setdefault("cwd", str(cwd or repo))
    proc = subprocess.Popen(
        [sys.executable, str(repo / script)], cwd=cwd or repo,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    time.sleep(delay)
    out, _ = proc.communicate(json.dumps(payload).encode())
    return proc.returncode, out.decode("utf-8")


def edited(repo: Path, rel: str, **kw: object) -> tuple[int, str]:
    return hook(repo, EDIT, tool_input={"file_path": str(repo / rel)}, **kw)


def test_post_edit(repo: Path) -> None:
    write(repo, "src/legacy.py", SHELL_BUG)
    run(repo, sys.executable, "harness/checks/ratchet.py", "--record", "--allow-increase", ok=True)
    commit(repo)
    write(repo, "src/legacy.py", SHELL_BUG + "x = 1\n")
    check("accepted debt stays accepted", edited(repo, "src/legacy.py")[0], 0)

    write(repo, "src/bad.py", SHELL_BUG)
    code, out = edited(repo, "src/bad.py")
    check("a new violation blocks", (code, "PY-SEC-01" in out), (2, True))
    check("late stdin still blocks", edited(repo, "src/bad.py", delay=0.3)[0], 2)
    check("a subdirectory cwd still blocks", edited(repo, "src/bad.py", cwd=repo / "src")[0], 2)
    write(repo, "src/bad.py", "SAFE = 1\n")
    check("a clean file passes", edited(repo, "src/bad.py")[0], 0)
    write(repo, "notes/scratch.py", SHELL_BUG)
    check("files outside the configured roots are not judged", edited(repo, "notes/scratch.py")[0], 0)


def test_stop(repo: Path) -> None:
    gate = (sys.executable, "harness/checks/gate.py", "--fast")

    def stop(**kw: object) -> int:
        return hook(repo, STOP, hook_event_name="Stop", session_id="s1", **kw)[0]

    hook(repo, STOP, hook_event_name="SessionStart", session_id="s1")
    check("a fresh clone gets its git hooks", run(repo, "git", "config", "core.hooksPath").stdout.strip(), ".githooks")
    check("an untouched session may stop", stop(), 0)
    write(repo, "docs/note.md", "words\n")
    check("prose needs no gate", stop(), 0)

    write(repo, "fresh/deep/tool.go", "package main\n")
    check("a new file in a new folder blocks", stop(), 2)
    check("a subdirectory cwd still blocks", stop(cwd=repo / "fresh"), 2)
    code, out = hook(repo, STOP, hook_event_name="Stop", session_id="s1", stop_hook_active=True, delay=0.3)
    check("the second stop warns the owner instead of looping", (code, "UNVERIFIED" in out), (0, True))
    commit(repo)
    check("committing does not hide unverified code", stop(), 2)
    run(repo, *gate, ok=True)
    check("a passing gate clears it", stop(), 0)

    (repo / "harness/guards/danger_guard.mjs").unlink()
    check("a deletion is a change", stop(), 2)
    run(repo, *gate, ok=True)
    write(repo, "src/app.py", SHELL_BUG)
    check("the gate fails on a violation", run(repo, *gate).returncode, 1)
    check("a failed gate clears nothing", stop(), 2)
    write(repo, "src/app.py", "VALUE = 1\n")
    write(repo, "package.json", '{"name": "t", "version": "1.0.0", "scripts": {"test": "node -e \\"process.exit(1)\\""}}\n')
    check("the fast gate runs the project's tests", run(repo, *gate).returncode, 1)
    check("failing tests clear nothing", stop(), 2)
    write(repo, "package.json", '{"name": "t", "version": "1.0.0", "scripts": {"test": "node -e 1"}}\n')
    run(repo, *gate, ok=True)
    check("passing tests clear it", stop(), 0)

    write(repo, ".env.example", "KEY=\n")
    write(repo, ".env", "KEY=dummy-value\n")
    tree = run(repo, sys.executable, "-c", "import sys; sys.path.insert(0, 'harness/checks'); import gate_state, pathlib; "
               "print(gate_state.worktree_tree(pathlib.Path.cwd()))", ok=True).stdout.strip()
    names = run(repo, "git", "ls-tree", "--name-only", tree, ok=True).stdout.split()
    check("secrets stay out of git objects", (".env" in names, ".env.example" in names), (False, True))

    write(repo, ".harness/tasks/import/resume.md", "Status: paused\n")
    out = hook(repo, STOP, hook_event_name="SessionStart", session_id="s2")[1]
    check("a new session hears about paused work", ".harness/tasks/import/resume.md" in out, True)


def test_diff_discipline(repo: Path) -> None:
    forty_lines = "".join(f"V{i} = {i}\n" for i in range(40))
    write(repo, "tests/test_app.py", "def test_app():\n    assert 1 + 1 == 2\n")
    commit(repo)
    base = run(repo, "git", "rev-parse", "HEAD", ok=True).stdout.strip()

    def audit(*args: str, body: str = "") -> tuple[int, str]:
        res = run(repo, sys.executable, "harness/checks/check_diff_discipline.py", *args, env={**os.environ, "PR_BODY": body})
        return res.returncode, res.stdout

    write(repo, "server/app.py", forty_lines)
    code, out = audit()
    check("code outside src/ counts", (code, "[DIFF-TEST-01]" in out), (1, True))
    write(repo, "tests/test_app.py", "# touched\ndef test_app():\n    assert 1 + 1 == 2\n")
    check("a comment in a test proves nothing", audit()[0], 1)
    write(repo, "tests/test_app.py", "def test_app():\n    assert 1 + 1 == 2\n\ndef test_more():\n    assert 2 + 2 == 4\n")
    check("a real new test does", audit()[0], 0)

    write(repo, "tests/test_app.py", "def test_app():\n    pass\n")
    check("a removed assertion blocks locally", "[DIFF-ASSERT-01]" in audit()[1], True)
    commit(repo)
    check("a PR without tests needs a reason", audit("--base", base)[0], 1)
    reason = "- **No New Tests Because**: moved constants only, covered by test_app"
    check("a stated reason is accepted on a PR", audit("--base", base, body=reason)[0], 0)
    check("a hidden reason is not", audit("--base", base, body=f"<!-- {reason} -->")[0], 1)
    check("an unreadable diff is an error, not a pass", audit("--base", "no-such-ref")[0], 2)


def test_tests_in_other_languages(repo: Path) -> None:
    cases = {
        "pkg/cart_test.go": 'func TestTotal(t *testing.T) {\n  if Total() != 6 { t.Fatal("bad") }\n}\n',
        "src/test/java/ATest.java": "class ATest { @Test void a() { assertEquals(1, A.f()); } }\n",
        "spec/a_spec.rb": 'it "adds" do\n  expect(f).to eq 1\nend\n',
        "src/ATests.cs": "class ATests { [Fact] public void A() { Assert.Equal(1, F()); } }\n",
        "Tests/ATests.swift": "func testA() { XCTAssertEqual(1, f()) }\n",
        "test/a.js": 'it("adds", () => { assert.equal(f(), 1); });\n',
        "e2e/login.ts": 'test("login", async ({ page }) => { await expect(page).toHaveURL("/"); });\n',
    }
    audit = (sys.executable, "harness/checks/check_diff_discipline.py")
    write(repo, "src/scripts/pay.py", "".join(f"V{i} = {i}\n" for i in range(40)))
    check("src/scripts is product code", run(repo, *audit).returncode, 1)
    for rel, text in cases.items():
        write(repo, rel, text)
        check(rel, run(repo, *audit).returncode, 0)
        (repo / rel).unlink()


def test_push(repo: Path) -> None:
    for name in ("selftest.py", "check_harness_integrity.py"):
        write(repo, f"harness/checks/{name}", "")
    config = repo / "harness/config.json"
    config.write_text(config.read_text(encoding="utf-8").replace('"not_applicable_reason": ""', '"not_applicable_reason": "Fixture, nothing to launch."'), encoding="utf-8")
    good = commit(repo)
    write(repo, "src/app.py", SHELL_BUG)
    bad = commit(repo)

    def push(*commits: str) -> tuple[int, str]:
        res = run(repo, sys.executable, "harness/checks/gate.py", "--push", *commits)
        return res.returncode, res.stdout

    write(repo, "src/app.py", "SAFE = 1\n")
    code, out = push(bad)
    check("an uncommitted fix does not vouch for the commit", (code, "not the code being pushed" in out), (1, True))
    run(repo, "git", "checkout", "-q", "--detach", "--force", good, ok=True)
    check("the commit on disk passes", push(good)[0], 0)
    check("a passed state is not run again", "already passed" in push(good)[1], True)
    check("another branch is not covered by it", push(bad)[0], 1)


def main() -> int:
    for test in (test_post_edit, test_stop, test_diff_discipline, test_tests_in_other_languages, test_push):
        with tempfile.TemporaryDirectory() as tmp:
            test(make_repo(Path(tmp).resolve()))
    print("OK [selftest-live-hooks]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
