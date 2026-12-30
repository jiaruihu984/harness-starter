#!/usr/bin/env python3
"""The local gate behind `scripts/local-gate.{sh,ps1}` and `pre-push` (zero deps).

--fast  sensors, diff discipline, project lint and tests: run before saying "done".
(full)  adds harness self-tests, test-change disclosure and live verification: run before pushing.
--push  the full gate for the commits git is about to push. The gate can only run the files on disk, so
        it refuses when those differ from the pushed code, and is skipped when they already passed.

A pass is recorded for the code state seen at the start, so edits made during the run stay unverified.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from gate_state import GitError, changed_paths, git, is_code, passed_tree, record_pass, worktree_tree

ROOT = Path(__file__).resolve().parents[2]
LOCKFILES = {"uv.lock", "package-lock.json"}
TS_DIRS = (".", "frontend", "web", "obsidian-plugin")
# harness/ ships its own self-tests; keep it out of the project's lint and test runs.
LINT = ["ruff", "check", ".", "--extend-exclude", "harness"]
TEST = ["pytest", "-q", "--ignore=harness"]


class GateFailedError(RuntimeError):
    """A step said no."""


def _run(cmd: list[str], cwd: Path = ROOT) -> None:
    program = shutil.which(cmd[0])
    if program is None:
        raise GateFailedError(f"`{cmd[0]}` is needed for this step but is not installed")
    code = subprocess.run([program, *cmd[1:]], cwd=cwd, check=False).returncode
    if code != 0:
        raise GateFailedError(f"`{' '.join(cmd)}` exited {code}")


def _check(script: str, *args: str) -> None:
    _run([sys.executable, f"harness/checks/{script}", *args])


def project_checks() -> bool:
    """Lint and test the project. Returns whether any tests ran."""
    ran = False
    if (ROOT / "pyproject.toml").is_file():
        if shutil.which("uv"):
            _run(["uv", "run", *LINT])
            _run(["uv", "run", *TEST])
        else:
            if shutil.which("ruff"):
                _run(LINT)
            _run(TEST)
        ran = True
    for name in TS_DIRS:
        manifest = ROOT / name / "package.json"
        if manifest.is_file():
            _run(["npm", "run", "lint", "--if-present"], manifest.parent)
            _run(["npm", "test", "--if-present"], manifest.parent)
            ran |= bool(json.loads(manifest.read_text(encoding="utf-8")).get("scripts", {}).get("test"))
    return ran


def _base_ref() -> str | None:
    for ref in ("origin/main", "origin/master"):
        try:
            git(ROOT, "rev-parse", "--verify", "--quiet", ref)
        except GitError:
            continue
        return ref
    return None


def run_gate(fast: bool) -> bool:
    steps = [("Live hooks are switched on", lambda: _check("merge_hooks.py", "--check"))]
    if not fast:
        steps += [
            ("Harness integrity", lambda: _check("check_harness_integrity.py")),
            ("Harness self-tests", lambda: _check("selftest.py")),
        ]
    steps += [
        ("Sensors vs. accepted baseline", lambda: _check("ratchet.py", "--check")),
        ("Diff discipline", lambda: _check("check_diff_discipline.py")),
        ("Decision logs are checkable", lambda: _check("check_decision_log.py")),
    ]
    base = _base_ref()
    if not fast and base:
        steps.append(("Changed tests to disclose in the PR", lambda: _check("check_test_changes.py", "--base", base, "--warn-only")))
    steps.append(("Project lint and tests", project_checks))
    if not fast:
        steps.append(("Live verification: run the real app", lambda: _check("check_live_verify.py")))

    tests_ran = False
    for number, (title, step) in enumerate(steps, start=1):
        print(f"==> [{number}/{len(steps)}] {title}", flush=True)
        tests_ran = bool(step()) or tests_ran
    return tests_ran


def _require_on_disk(commits: list[str], tree: str) -> None:
    for commit in commits:
        if not git(ROOT, "rev-list", "-n1", commit, "--not", "--remotes"):
            continue
        differ = [p for p in changed_paths(ROOT, commit, tree) if is_code(p)]
        if differ:
            raise GateFailedError(
                f"the files on disk are not the code being pushed ({commit[:9]}), so testing them proves nothing: "
                f"{', '.join(differ[:5])}. Check out that branch, and commit or remove what is left over"
            )


def _with_new_lockfiles(tree: str) -> str:
    """The first test run may create a lockfile. That is part of what passed, unlike an edit made meanwhile."""
    now = worktree_tree(ROOT)
    return now if all(Path(p).name in LOCKFILES for p in changed_paths(ROOT, tree, now)) else tree


def main() -> int:
    parser = argparse.ArgumentParser(description="Local verification gate.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fast", action="store_true")
    mode.add_argument("--push", nargs="*", metavar="COMMIT", help="Used by .githooks/pre-push.")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    level = "fast" if args.fast else "full"
    # https://git-scm.com/docs/githooks: hooks inherit GIT_DIR, which would redirect the tests' own repositories.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
        os.environ.pop(name, None)
    try:
        tree = worktree_tree(ROOT)
        if args.push:
            _require_on_disk(args.push, tree)
        if args.push is not None and passed_tree(ROOT, "full") == tree:
            print("OK [local-gate]: this exact code already passed the full gate; not running it again.")
            return 0
        tests_ran = run_gate(args.fast)
        record_pass(ROOT, _with_new_lockfiles(tree), level)
    except (GateFailedError, GitError) as exc:
        print(f"\nFAIL [local-gate]: {exc}")
        return 1
    if not tests_ran:
        print("\nWARN [local-gate]: NO PROJECT TESTS RAN (no pyproject.toml, and no package.json with a `test` script).")
        print("Sensors passed, but project behavior is UNVERIFIED. Do not report this run as tested.")
    elif args.fast:
        print("\nFAST GATE PASSED (sensors + project tests). The app itself was not run; the full gate does that.")
    else:
        print("\nALL LOCAL GATES PASSED. Tell the owner about any WARN above. Ready to push.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
