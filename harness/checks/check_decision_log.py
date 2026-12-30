#!/usr/bin/env python3
"""Decision log audit (TASK-LOG-01): long-run logs must be checkable, not just plausible (zero deps).

For every `.harness/tasks/**/decisions.tsv`:
  - each row has 6 filled columns, in time order and not in the future (UTC);
  - each evidence pointer resolves: `commit:<sha>`, `file:<committed path, also if renamed since>`,
    `url:<https link>`, or `none:<why nothing can be shown>`;
  - no committed row or log ever disappears or changes.
A wrong row stays. Append one whose decision says `corrects <timestamp of the wrong row>` and what is true.
Rows already on the main branch are not judged again: squashing may drop the commits they name.
Whether a row's words match its evidence still needs a fresh reader: see the `autonomous-run` playbook.
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

from gate_state import GitError, find_root, git

COLUMNS = ["timestamp", "phase", "decision", "reason", "evidence", "outcome"]
TASKS = ".harness/tasks"
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
MIN_REASON_CHARS = 10


def _evidence_problem(root: Path, pointer: str) -> str | None:
    kind, _, value = pointer.partition(":")
    value = value.strip()
    if kind == "commit" and re.fullmatch(r"[0-9a-f]{7,40}", value):
        try:
            git(root, "cat-file", "-e", f"{value}^{{commit}}")
        except GitError:
            return f"commit `{value}` does not exist"
        return None
    if kind == "file" and value:
        path = value.split("#")[0]
        if _was_committed(root, path):
            return None
        if not (root / path).is_file():
            return f"file `{path}` does not exist and never did"
        try:
            git(root, "check-ignore", "-q", "--no-index", path)
        except GitError:
            return None
        return f"file `{path}` is git-ignored, so nobody else can see it"
    if kind == "url" and re.match(r"https?://\S+\.\S+", value):
        return None
    if kind == "none" and len(value) >= MIN_REASON_CHARS:
        return None
    return f"evidence `{pointer}` is not commit:<sha>, file:<path>, url:<link> or none:<reason>"


def _was_committed(root: Path, path: str) -> bool:
    try:
        return bool(git(root, "log", "-n1", "--format=%H", "HEAD", "--", path))
    except GitError:
        return False


def _time_problem(stamp: str, previous: str) -> str | None:
    try:
        when = dt.datetime.strptime(stamp, TIME_FORMAT)
    except ValueError:
        return f"time `{stamp}` is not UTC like 2026-01-31T09:00:00Z"
    if when > dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=1):
        return "time is in the future"
    if stamp < previous:
        return "time goes backwards; sort the rows by time"
    return None


def _row_problems(root: Path, lines: list[str], merged: set[str]) -> list[str]:
    if not lines or lines[0].split("\t") != COLUMNS:
        return [f"line 1: header must be {' '.join(COLUMNS)}, separated by tabs"]
    problems = []
    previous = ""
    for number, line in enumerate(lines[1:], start=2):
        cells = [c.strip() for c in line.split("\t")]
        if len(cells) != len(COLUMNS) or not all(cells):
            problem = f"needs {len(COLUMNS)} filled columns"
        else:
            problem = _time_problem(cells[0], previous) or _evidence_problem(root, cells[4])
            previous = cells[0]
        corrected = any(f"corrects {cells[0]}" in later for later in lines[number:])
        if problem and line not in merged and not corrected:
            problems.append(f"line {number}: {problem}")
    return problems


def _honest_rows(root: Path, rel: str) -> set[str]:
    """Every row ever committed. A version that lost a row is ignored, so putting the row back is enough."""
    rows: set[str] = set()
    try:
        commits = git(root, "log", "--first-parent", "--reverse", "--format=%H", "HEAD", "--", rel).split()
    except GitError:
        return rows
    for commit in commits:
        try:
            version = set(git(root, "show", f"{commit}:{rel}").splitlines())
        except GitError:
            continue
        if version >= rows:
            rows = version
    return rows


def _main_branch(root: Path) -> str | None:
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        try:
            git(root, "rev-parse", "--verify", "--quiet", ref)
        except GitError:
            continue
        return ref
    return None


def _merged_rows(root: Path, rel: str, main_ref: str | None) -> set[str]:
    try:
        return set(git(root, "show", f"{main_ref}:{rel}").splitlines()) if main_ref else set()
    except GitError:
        return set()


def _missing_logs(root: Path, present: dict[str, set[str]], main_ref: str | None) -> list[str]:
    def history(*args: str) -> list[str]:
        try:
            return git(root, "log", "--first-parent", "--no-renames", "--format=", *args).split("\n")
        except GitError:
            return []

    missing = []
    for rel in sorted(set(history("--diff-filter=A", "--name-only", "HEAD", "--", TASKS)) - set(present)):
        if not rel.endswith("/decisions.tsv"):
            continue
        accepted = main_ref and history("-n1", "--name-status", main_ref, "--", rel)[0].startswith("D")
        rows = _honest_rows(root, rel)
        if not accepted and not any(kept >= rows for kept in present.values()):
            missing.append(rel)
    return missing


def main() -> int:
    root = find_root(Path.cwd())
    logs = {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8").splitlines()
        for p in sorted((root / TASKS).rglob("decisions.tsv"))
    }
    main_ref = _main_branch(root)
    try:
        shallow = git(root, "rev-parse", "--is-shallow-repository") == "true"
    except GitError:
        shallow = False
    kept = {rel: set(lines) for rel, lines in logs.items()}
    problems = [
        f"{rel}: this log was deleted; restore it (moving it to another task folder is fine)"
        for rel in _missing_logs(root, kept, main_ref)
    ]
    for rel, lines in logs.items():
        if not kept[rel] >= _honest_rows(root, rel):
            problems.append(f"{rel}: a committed row was edited or removed; put it back as it was")
        problems += [f"{rel}: {problem}" for problem in _row_problems(root, lines, _merged_rows(root, rel, main_ref))]
    if problems and shallow:
        print("WARN [decision-log]: this clone has only part of the history, so logs cannot be judged here.")
        print("  Run `git fetch --unshallow` and check again. Unresolved for now:")
        print("\n".join(f"  - {problem}" for problem in problems))
        return 0
    if problems:
        for problem in problems:
            print(f"FAIL [decision-log]: [TASK-LOG-01] {problem}")
        print("    -> Remediation: never invent evidence and never edit a committed row. Append a row that says")
        print("       `corrects <timestamp of the wrong row>` with what really happened and evidence that resolves.")
        return 1
    print(f"OK [decision-log]: {len(logs)} log(s), every evidence pointer resolves and no row was rewritten.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
