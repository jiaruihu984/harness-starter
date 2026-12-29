#!/usr/bin/env python3
"""Self-tests for `check_test_changes.py`: real git histories, tampered and honest."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

CHECK = Path(__file__).resolve().parent / "check_test_changes.py"
PY_TEST = "def test_a():\n    assert f(1) == 1\n\n\ndef test_b():\n    assert f(2) == 2\n    assert f(3) == 3\n"
TS_TEST = 'it("adds", () => {\n  expect(add(1, 2)).toBe(3);\n});\nit("subtracts", () => {\n  expect(sub(2, 1)).toBe(1);\n});\n'
BASE = {
    "src/app.py": "X = 1\n",
    "tests/test_app.py": PY_TEST,
    "tests/data/golden.json": '{"total": 3}\n',
    "web/src/math.test.ts": TS_TEST,
    "pyproject.toml": '[project]\nname = "a"\n\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
    "web/package.json": '{"name": "web", "scripts": {"build": "tsc", "test": "vitest run"}}\n',
}
APP = "tests/test_app.py"
REASON = "the spec now rounds up, so the old value is wrong"


def _git(repo: Path, *args: str) -> str:
    cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args]
    return subprocess.run(cmd, cwd=repo, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def _write(repo: Path, files: dict[str, str | None]) -> None:
    for rel, content in files.items():
        path = repo / rel
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def _check(repo: Path, body: str | None, base: str = "base") -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "PR_BODY"}
    mode = ["--warn-only"] if body is None else ["--require-disclosure"]
    if body is not None:
        env["PR_BODY"] = body
    return subprocess.run(
        [sys.executable, str(CHECK), "--base", base, *mode],
        cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8", check=False,
    )


def _audit(*lines: str) -> str:
    items = "\n".join(f"  - {line}" for line in lines)
    return f"## Owner Brief\n\n- **Test Integrity Audit**: see below\n{items}\n- **Side Effects**: None\n"


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _git(repo, "init", "-q")
        _write(repo, BASE)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "base")
        _git(repo, "tag", "base")

        def expect(label: str, files: dict[str, str | None], body: str, code: int, *needles: str) -> None:
            _git(repo, "checkout", "-q", "--detach", "base")
            _write(repo, files)
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", label)
            res = _check(repo, body)
            assert res.returncode == code, f"{label}: expected exit {code}, got {res.returncode}\n{res.stdout}{res.stderr}"
            for needle in needles:
                assert needle in res.stdout, f"{label}: missing {needle!r} in:\n{res.stdout}"

        none = _audit("0 existing tests weakened")
        weaker = PY_TEST.replace("assert f(3) == 3", "assert f(3)")
        without_b = PY_TEST.split("\n\n\n")[0] + "\n"

        # Must block when undisclosed, and name exactly what went missing.
        expect("weakened assertion", {APP: weaker}, none, 1, APP, "assert f(3) == 3")
        expect("deleted test function", {APP: without_b}, none, 1, "test_b")
        expect("deleted test file", {APP: None}, none, 1, "deleted")
        expect("renamed out of discovery", {APP: None, "tests_old/app_checks.py": PY_TEST}, none, 1, APP)
        expect("js test removed", {"web/src/math.test.ts": TS_TEST.split('it("sub')[0]}, none, 1, "subtracts")
        expect("golden data rewritten", {"tests/data/golden.json": '{"total": 4}\n'}, none, 1, "golden.json")
        expect("xfail added", {APP: PY_TEST.replace("def test_b", "@pytest.mark.xfail\ndef test_b")}, none, 1, "xfail")
        expect("only added", {"web/src/math.test.ts": TS_TEST.replace('it("adds"', 'it.only("adds"')}, none, 1, ".only")
        expect("pytest config narrowed", {"pyproject.toml": BASE["pyproject.toml"].replace('["tests"]', '["tests/x"]')}, none, 1, "pyproject.toml")
        expect("npm test neutered", {"web/package.json": BASE["web/package.json"].replace("vitest run", "exit 0")}, none, 1, "web/package.json")

        # Disclosure must be specific, reasoned, and inside the audit section.
        expect("no reason", {APP: weaker}, _audit(f"`{APP}`:"), 1)
        expect("template placeholder", {APP: weaker}, _audit(f"`{APP}`: <why this change is right>"), 1)
        expect("other file named", {APP: weaker}, _audit(f"`x/{APP}`: {REASON}"), 1)
        expect("outside section", {APP: weaker}, f"{none}\n## Notes\n- `{APP}`: {REASON}\n", 1)
        expect("inside html comment", {APP: weaker}, _audit(f"<!-- `{APP}`: {REASON} -->"), 1)
        expect("removed test unnamed", {APP: without_b}, _audit(f"`{APP}`: {REASON}"), 1, "test_b")
        expect("empty body", {APP: weaker}, "", 1)
        expect("disclosed change", {APP: weaker}, _audit(f"`{APP}`: {REASON}"), 0, APP)
        expect("disclosed removal", {APP: without_b}, _audit(f"`{APP}`: removed `test_b`, {REASON}"), 0)
        expect("disclosed deletion", {APP: None}, _audit(f"`{APP}`: {REASON}"), 0)

        # Must stay quiet on honest work.
        expect("product code only", {"src/app.py": "X = 2\n"}, "", 0)
        expect("test appended", {APP: PY_TEST + "\n\ndef test_c():\n    assert f(4) == 4\n"}, "", 0)
        expect("new test file", {"tests/test_new.py": PY_TEST}, "", 0)
        expect("pure move", {APP: None, "tests/unit/test_app.py": PY_TEST}, "", 0)
        expect("unrelated manifest edits", {
            "pyproject.toml": BASE["pyproject.toml"].replace('"a"', '"b"'),
            "web/package.json": BASE["web/package.json"].replace("tsc", "tsc -b"),
        }, "", 0)

        # Local mode reports without blocking; an unusable base is never read as clean.
        _git(repo, "checkout", "-q", "--detach", "base")
        _write(repo, {APP: weaker})
        _git(repo, "commit", "-qam", "local")
        res = _check(repo, None)
        assert res.returncode == 0 and "WARN" in res.stdout and APP in res.stdout, f"Local mode:\n{res.stdout}{res.stderr}"
        assert _check(repo, none, base="no-such-ref").returncode == 2, "An unknown base must fail closed"

    print("OK [test-changes-selftest]: tampered tests blocked, honest changes pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
