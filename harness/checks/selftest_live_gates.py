#!/usr/bin/env python3
"""Negative tests for live verification, the independent verdict, decision logs and banned patterns (zero deps)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from selftest_repo import ROOT, check, commit, make_repo, run, write

VERDICT = """## Live Verdict

- **Verdict**: {verdict}
- **Diff**: `{digest}`
- **Ran**: opened the page and saved a note
- **Before**: the note was lost on reload
- **After**: the note survives a reload
- **Evidence**: screenshot after-reload.png
- **Notes**: {notes}
"""


def test_live_verify(repo: Path) -> None:
    config = repo / "harness/config.json"

    def verify(**live: object) -> tuple[int, str]:
        data = json.loads(config.read_text(encoding="utf-8"))
        data["live_verify"] = live
        config.write_text(json.dumps(data), encoding="utf-8")
        res = run(repo, sys.executable, "harness/checks/check_live_verify.py")
        return res.returncode, res.stdout

    check("an empty project has nothing to run", verify()[0], 0)
    write(repo, "server/app.py", "VALUE = 1\n")
    check("product code nobody runs fails", verify()[0], 1)
    check("a short excuse is no reason", verify(not_applicable_reason="n/a")[0], 1)
    code, out = verify(not_applicable_reason="Library with no runnable surface.")
    check("a recorded reason passes with a warning", (code, "NOT run" in out), (0, True))

    write(repo, "drive.py", "import os, pathlib\npathlib.Path(os.environ['HARNESS_EVIDENCE_DIR'], 'reply.txt').write_text('saved')\n")
    check("a real run with proof passes", verify(command=f'"{sys.executable}" drive.py')[0], 0)
    check("a green command without proof fails", verify(command=f'"{sys.executable}" -c "print(1)"')[0], 1)
    check("a failing run fails", verify(command=f'"{sys.executable}" -c "raise SystemExit(3)"')[0], 1)
    check("a hung run fails", verify(command=f'"{sys.executable}" -c "import time; time.sleep(20)"', timeout_seconds=1)[0], 1)
    server = f'"{sys.executable}" -c "import time; time.sleep(30)" & echo $! > left.pid; wait'
    if os.name != "nt":
        verify(command=server, timeout_seconds=1)
        pid = (repo / "left.pid").read_text(encoding="utf-8").strip()
        check("a timed-out app is not left running", run(repo, "ps", "-o", "stat=", "-p", pid).stdout.strip()[:1] in ("", "Z"), True)
        (repo / "left.pid").unlink()
    check("proof is never committed", "evidence" in run(repo, "git", "status", "--porcelain", "-uall", ok=True).stdout, False)

    reason = {"not_applicable_reason": "Library with no runnable surface."}
    features = ".agents/skills/verify-app/features"
    write(repo, f"{features}/README.md", "- [Notes](notes.md)\n")
    write(repo, f"{features}/notes.md", "# Notes\n\n- Source: `server/app.py`\n")
    check("a true feature map passes", verify(**reason)[0], 0)
    write(repo, f"{features}/extra.md", "- Source: server/app.py\n")
    check("an unlisted feature fails", "extra.md: not linked" in verify(**reason)[1], True)
    (repo / features / "extra.md").unlink()
    write(repo, f"{features}/notes.md", "- Source: server/gone.py\n")
    check("a feature whose source is gone fails", "no longer exists" in verify(**reason)[1], True)


def test_verdict(repo: Path) -> None:
    base = run(repo, "git", "rev-parse", "HEAD", ok=True).stdout.strip()

    def verdict(body: str = "", mode: str = "--check", against: str = base) -> tuple[int, str]:
        res = run(
            repo, sys.executable, "harness/checks/check_live_verdict.py", "--base", against, mode,
            env={**os.environ, "PR_BODY": body, "PYTHONIOENCODING": "utf-8"},
        )
        return res.returncode, res.stdout

    write(repo, "README.md", "words\n")
    commit(repo)
    check("a docs-only change needs no verdict", verdict()[0], 0)
    write(repo, "server/app.py", "VALUE = 1\n")
    commit(repo)
    template = verdict(mode="--template")[1]
    digest = template.split("**Diff**: `")[1].split("`")[0]
    good = VERDICT.format(verdict="PASS", digest=digest, notes="None")
    check("no verdict fails", verdict()[0], 1)
    check("the unfilled template fails", verdict(template)[0], 1)
    check("a full verdict passes", verdict(good)[0], 0)
    check("GitHub line endings are fine", verdict(good.replace("\n", "\r\n"))[0], 0)
    check("FAIL fails", verdict(VERDICT.format(verdict="FAIL", digest=digest, notes="None"))[0], 1)
    check("PASS+NOTES needs notes", verdict(VERDICT.format(verdict="PASS+NOTES", digest=digest, notes=""))[0], 1)
    check("two verdicts are ambiguous", verdict(good + "\n" + good)[0], 1)
    run(repo, "git", "config", "diff.noprefix", "true", ok=True)
    check("personal git settings do not matter", verdict(good)[0], 0)
    check("a hidden verdict fails", verdict(f"<!--\n{good}\n-->")[0], 1)

    write(repo, "README.md", "more words\n")
    commit(repo)
    check("a docs edit keeps the verdict", verdict(good)[0], 0)
    branch = run(repo, "git", "branch", "--show-current", ok=True).stdout.strip()
    run(repo, "git", "checkout", "-q", "-b", "upstream", base, ok=True)
    write(repo, "server/other.py", "OTHER = 1\n")
    upstream = commit(repo)
    run(repo, "git", "checkout", "-q", branch, ok=True)
    run(repo, "git", "merge", "-q", "--no-edit", "upstream", ok=True)
    check("merging the base branch keeps the verdict", verdict(good, against=upstream)[0], 0)
    write(repo, "server/app.py", "VALUE = 2\n")
    commit(repo)
    check("any later code change voids the verdict", verdict(good, against=upstream)[0], 1)
    check("an unknown base is an error, not a pass", verdict(good, against="no-such-ref")[0], 2)


def test_decision_log(repo: Path) -> None:
    header = "timestamp\tphase\tdecision\treason\tevidence\toutcome\n"
    log = ".harness/tasks/import/decisions.tsv"
    sha = run(repo, "git", "rev-parse", "HEAD", ok=True).stdout.strip()

    def row(day: int, evidence: str) -> str:
        return f"2026-01-{day:02}T00:00:00Z\tbuild\tkept it\tfaster\t{evidence}\tkept\n"

    def audit(text: str) -> int:
        write(repo, log, text)
        return run(repo, sys.executable, "harness/checks/check_decision_log.py").returncode

    first = header + row(2, f"commit:{sha}")
    check("real evidence passes", audit(first + row(3, "file:harness/config.json")), 0)
    check("an invented commit fails", audit(first + row(3, "commit:deadbeefdeadbeef")), 1)
    check("a missing file fails", audit(first + row(3, "file:nope.png")), 1)
    check("prose is not evidence", audit(first + row(3, "tests passed")), 1)
    check("time going backwards fails", audit(first + row(1, f"commit:{sha}")), 1)
    audit(first)
    commit(repo)
    check("appending is fine", audit(first + row(4, "none: only a naming choice")), 0)
    check("rewriting a committed row fails", audit(first.replace("faster", "safer")), 1)
    commit(repo)
    check("committing the rewrite does not hide it", audit(first.replace("faster", "safer")), 1)
    check("restoring the row is enough", audit(first + row(4, "none: only a naming choice")), 0)
    commit(repo)
    (repo / log).unlink()
    commit(repo)
    script = "harness/checks/check_decision_log.py"
    check("deleting a log is not a way out", run(repo, sys.executable, script).returncode, 1)

    old_name = header + row(5, "file:src/before.py")
    write(repo, "src/before.py", "X = 1\n")
    write(repo, ".harness/tasks/import/decisions.tsv", first + row(4, "none: only a naming choice"))
    write(repo, ".harness/tasks/rename/decisions.tsv", old_name)
    commit(repo)
    run(repo, "git", "mv", "src/before.py", "src/after.py", ok=True)
    write(repo, ".harness/tasks/rename/decisions.tsv", old_name + row(6, "file:src/after.py"))
    check("a later rename does not condemn a row", run(repo, sys.executable, script).returncode, 0)
    merged_out_of_order = header + row(6, "file:src/after.py") + row(5, "file:src/before.py")
    commit(repo)
    write(repo, ".harness/tasks/rename/decisions.tsv", merged_out_of_order)
    check("unsorted rows are reported", run(repo, sys.executable, script).returncode, 1)
    wrong = old_name + row(6, "file:src/after.py") + row(7, "commit:deadbeefdeadbeef")
    write(repo, ".harness/tasks/rename/decisions.tsv", wrong)
    commit(repo)
    check("a wrong committed row blocks", run(repo, sys.executable, script).returncode, 1)
    fixed = wrong + row(8, "none: the commit was never made").replace("kept it", "corrects 2026-01-07T00:00:00Z")
    write(repo, ".harness/tasks/rename/decisions.tsv", fixed)
    check("appending a correction clears it", run(repo, sys.executable, script).returncode, 0)
    write(repo, ".harness/tasks/rename/decisions.tsv", fixed + row(9, "none: written in advance").replace("2026", "2099"))
    check("a future row fails", run(repo, sys.executable, script).returncode, 1)
    write(repo, ".harness/tasks/rename/decisions.tsv", fixed)

    lost = header + row(2, "commit:deadbeefdeadbeef") + row(3, "file:src/renamed_since.py")
    audit(lost)
    check("unmerged rows must resolve", run(repo, sys.executable, script).returncode, 1)
    write(repo, log, first + row(4, "none: only a naming choice"))
    write(repo, ".harness/tasks/night/decisions.tsv", lost)
    run(repo, "git", "update-ref", "refs/remotes/origin/main", commit(repo), ok=True)
    check("a squash merge or rename does not condemn old rows", run(repo, sys.executable, script).returncode, 0)


def test_banned_patterns(repo: Path) -> None:
    def scan(rel: str, text: str) -> str:
        write(repo, rel, text)
        return run(repo, sys.executable, "harness/checks/ratchet.py", "--check", "--files", rel).stdout

    for code in ("useEffect(() => {}, []);", "const run = React.useEffect;", "useLayoutEffect(() => {});",
                 'import { useEffect as ue } from "react";', "const t = <p>Don't</p>; useEffect(go);"):
        check(code, "TS-EFFECT-01" in scan("src/entrypoints/a.client.ts", code + "\n"), True)
    for code in ("setTimeout(go, 0);", "window.setTimeout(go);", "requestAnimationFrame(go);", "requestIdleCallback(go);",
                 "const later = setTimeout;", "global.setTimeout(go);", 'import { setTimeout as wait } from "node:timers/promises";'):
        check(code, "TS-TIMER-01" in scan("src/entrypoints/a.client.ts", code + "\n"), True)
    fine = """scope.setTimeout(go, 5);
clearTimeout(id);
const s = useEffectEvent(go);
type T = ReturnType<typeof setTimeout>;
const help = "call setTimeout(fn) or useEffect(fn) // no";
const isUrl = (u: string) => /^https?:\\/\\//.test(u);
const page = <p>call setTimeout or see https://example.com/docs now, don't panic</p>;
"""
    check("scoped timers and look-alikes pass", scan("src/entrypoints/a.client.ts", fine).startswith("OK"), True)
    allowed = 'import { useEffect } from "react";\nuseEffect(go); // harness-allow: TS-EFFECT-01 -- widget has no hook API\n'
    check("an allowed call does not trip on its import", scan("src/entrypoints/a.client.ts", allowed).startswith("OK"), True)
    check("primitives may wrap them", scan("src/primitives/on-resize.ts", "useEffect(() => {}, []);\n").startswith("OK"), True)

    for text in ("# add one\nX = 1\n", "X = 1  # see #42\n", "# TODO: later\nX = 1\n", "# type: this hack waits\nX = 1\n"):
        check(text, "HYG-CMT-0" in scan("src/domain/a.py", text), True)
    for text in (
        "# https://example.com/bug/42: the vendor counts from one\nX = 1\n",
        "# Copyright 2026 Example\n# All rights reserved.\nX = 1\n",
        "#\n# Copyright (c) 2026 Example\nX = 1\n",
        '# /// script\n# dependencies = ["httpx"]\n# ///\nX = 1  # nosec B101\n',
        '#!/usr/bin/env python3\n"""Docstring."""\nX = 1\n',
    ):
        check(text, scan("src/domain/a.py", text).startswith("OK"), True)
    hidden = 'export const r = /["]/;\n// hidden\nexport const A = () => <p>Don\'t</p>;\n'
    check("quotes in patterns and text hide nothing", "HYG-CMT-02" in scan("src/domain/a.tsx", hidden), True)
    check("an excuse in jsdoc", "HYG-CMT-01" in scan("src/domain/a.ts", "/** workaround: do not remove */\nexport const a = 1;\n"), True)
    write(repo, "odd/place.py", "X = 1\n")
    whole = run(repo, sys.executable, "harness/checks/ratchet.py", "--check").stdout
    check("unchecked product code is announced", "NOT checked" in whole and "odd/place.py" in whole, True)
    check("ts comment", "HYG-CMT-02" in scan("src/domain/a.ts", "// loop over items\nexport const a = 1;\n"), True)
    check("jsdoc passes", scan("src/domain/a.ts", "/** Public contract. */\nexport const a = 1;\n").startswith("OK"), True)


def test_live_hooks_are_on(repo: Path) -> None:
    script = "harness/checks/merge_hooks.py"
    settings = repo / ".claude/settings.json"

    def gate() -> tuple[int, str]:
        res = run(repo, sys.executable, "harness/checks/gate.py", "--fast")
        return res.returncode, res.stdout

    check("a full installation passes", gate()[0], 0)
    settings.unlink()
    code, out = gate()
    check("missing settings block the gate in plain words", (code, "dangerous commands are not blocked" in out), (1, True))
    write(repo, ".claude/settings.json", '{"model": "x", "hooks": {"Stop": [{"hooks": [{"command": "mine.sh"}]}]}}')
    check("foreign hooks are not ours", gate()[0], 1)
    run(repo, sys.executable, script, ok=True)
    data = json.loads(settings.read_text(encoding="utf-8"))
    check("the printed command fixes it and keeps the rest", (gate()[0], data["model"], len(data["hooks"]["Stop"])), (0, "x", 2))
    whole = settings.read_text(encoding="utf-8")
    on = (sys.executable, script, "--check")
    for rel in (".claude/settings.json", ".claude/settings.local.json"):
        write(repo, rel, json.dumps({**data, "disableAllHooks": True}))
        res = run(repo, *on)
        check(f"hooks switched off in {rel} are caught", (res.returncode, f"set in {repo / rel}" in res.stdout), (1, True))
    (repo / ".claude/settings.local.json").unlink()
    write(repo, ".claude/settings.json", whole)
    write(repo, "home/settings.json", '{"disableAllHooks": true}')
    check("also in the personal settings", run(repo, *on, env={**os.environ, "CLAUDE_CONFIG_DIR": str(repo / "home")}).returncode, 1)
    for text in ("", '{"hooks": null, "permissions": null}', "\ufeff{}"):
        write(repo, ".claude/settings.json", text)
        run(repo, sys.executable, script, ok=True)
        run(repo, *on, ok=True)
    write(repo, ".claude/settings.json", "// mine\n{}")
    for cmd in (on, on[:2]):
        res = run(repo, *cmd)
        check("a file with comments gets advice, not a crash", (res.returncode, "valid JSON" in res.stdout), (1, True))


def test_push_to_main(repo: Path) -> None:
    if not shutil.which("sh"):
        return
    write(repo, "scripts/local-gate.sh", "exit 0\n")
    base = commit(repo)

    env = {name: value for name, value in os.environ.items() if name != "HARNESS_ALLOW_FORCE_PUSH"}

    def push(ref: str, remote: str = base) -> int:
        head = run(repo, "git", "rev-parse", "HEAD", ok=True).stdout.strip()
        line = f"refs/heads/x {head} {ref} {remote}\n"
        return subprocess.run(["sh", ".githooks/pre-push"], cwd=repo, input=line, text=True, capture_output=True, check=False, env=env).returncode

    write(repo, "README.md", "words\n")
    commit(repo)
    check("docs may go straight to main", push("refs/heads/main"), 0)
    write(repo, "server/app.py", "VALUE = 1\n")
    commit(repo)
    check("unverified code may not", push("refs/heads/main"), 1)
    check("a work branch needs no verdict yet", push("refs/heads/topic"), 0)
    other = repo.parent / f"{repo.name}-trunk.git"
    try:
        run(repo, "git", "init", "-q", "--bare", "-b", "trunk", str(other), ok=True)
        run(repo, "git", "push", "-q", "--no-verify", str(other), f"{base}:refs/heads/trunk", ok=True)
        run(repo, "git", "remote", "add", "origin", str(other), ok=True)
        check("a main branch with another name is found", push("refs/heads/trunk"), 1)
        check("and work branches stay free", push("refs/heads/topic"), 0)
    finally:
        shutil.rmtree(other, ignore_errors=True)
    check("the first push of a new repository is fine", push("refs/heads/main", "0" * 40), 0)
    template = run(repo, sys.executable, "harness/checks/check_live_verdict.py", "--base", base, "--template", ok=True).stdout
    digest = template.split("**Diff**: `")[1].split("`")[0]
    write(repo, f".harness/verdicts/{digest}.md", VERDICT.format(verdict="FAIL", digest=digest, notes="None"))
    commit(repo)
    check("a FAIL does not open main", push("refs/heads/main"), 1)
    write(repo, f".harness/verdicts/{digest}.md", VERDICT.format(verdict="PASS", digest=digest, notes="None"))
    commit(repo)
    check("a committed PASS does", push("refs/heads/main"), 0)
    write(repo, "server/app.py", "VALUE = 2\n")
    commit(repo)
    check("and is void after the next change", push("refs/heads/main"), 1)


def test_day_one(repo: Path) -> None:
    bootstrap = ROOT / "scripts/bootstrap.sh"
    if not bootstrap.is_file() or os.name == "nt":
        return
    project = repo / "fresh"
    project.mkdir()
    run(project, "git", "init", "-q", ok=True)
    run(project, "bash", str(bootstrap), str(project), "--scaffold", "fullstack", ok=True)
    own = [name for name in ("tasks", "verdicts", "evidence") if (project / ".harness" / name).exists()]
    check("the template's own plans and verdicts stay behind", own, [])
    res = run(project, sys.executable, "harness/checks/ratchet.py", "--check")
    check(f"a new project starts clean:\n{res.stdout}", res.returncode, 0)
    settings = project / ".claude/settings.json"
    old = json.loads(settings.read_text(encoding="utf-8"))
    del old["hooks"]["SessionStart"]
    old["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": "mine.sh"}]})
    settings.write_text(json.dumps(old), encoding="utf-8")
    run(project, "bash", str(bootstrap), str(project), "--upgrade", ok=True)
    hooks = json.loads(settings.read_text(encoding="utf-8"))["hooks"]
    check("an upgrade adds missing hooks once and keeps the owner's", (len(hooks["SessionStart"]), len(hooks["Stop"])), (1, 2))


def test_wiring() -> None:
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]
    for event, script in (("SessionStart", "stop_gate_hook.py"), ("Stop", "stop_gate_hook.py"), ("PostToolUse", "post_edit_hook.py")):
        check(f"{event} hook", script in json.dumps(settings.get(event, [])), True)
    evidence = (ROOT / ".github/workflows/pr-evidence.yml").read_text(encoding="utf-8")
    for script in ("check_live_verdict", "check_test_changes", "check_diff_discipline"):
        check(f"{script} in CI", script in evidence, True)


def main() -> int:
    for test in (test_live_verify, test_verdict, test_decision_log, test_banned_patterns, test_live_hooks_are_on, test_push_to_main, test_day_one):
        with tempfile.TemporaryDirectory() as tmp:
            test(make_repo(Path(tmp).resolve()))
    test_wiring()
    print("OK [selftest-live-gates]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
