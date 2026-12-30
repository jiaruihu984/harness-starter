#!/usr/bin/env python3
"""Decision log audit (TASK-LOG-01): long-run logs must be checkable, not just plausible (zero deps).

For every `.harness/tasks/**/decisions.tsv`:
  - each row has 6 filled columns and a UTC time that never goes backwards;
  - each evidence pointer of a row not yet on the main branch resolves: `commit:<sha>`, `file:<committed path>`, `url:<https link>`,
    or `none:<why nothing can be shown>`;
  - committed rows and logs were never edited or removed. A wrong row is corrected by appending a new one.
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
        if not (root / path).is_file():
            return f"file `{path}` does not exist"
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


def _row_problems(root: Path, lines: list[str], merged: int) -> list[str]:
    if not lines or lines[0].split("\t") != COLUMNS:
        return [f"line 1: header must be {' '.join(COLUMNS)}, separated by tabs"]
    problems = []
    previous = None
    for number, line in enumerate(lines[1:], start=2):
        cells = line.split("\t")
        if number <= merged:
            continue
        if len(cells) != len(COLUMNS) or not all(c.strip() for c in cells):
            problems.append(f"line {number}: needs {len(COLUMNS)} filled columns")
            continue
        try:
            when = dt.datetime.strptime(cells[0], "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            problems.append(f"line {number}: time `{cells[0]}` is not UTC like 2026-01-31T09:00:00Z")
        else:
            if previous and when < previous:
                problems.append(f"line {number}: time goes backwards, so the row was inserted or invented later")
            previous = when
        if problem := _evidence_problem(root, cells[4].strip()):
            problems.append(f"line {number}: {problem}")
    return problems


def _committed_versions(root: Path, rel: str) -> list[list[str]]:
    try:
        commits = git(root, "log", "--first-parent", "--reverse", "--format=%H", "--", rel).split()
    except GitError:
        return []
    versions = []
    for commit in commits:
        try:
            versions.append(git(root, "show", f"{commit}:{rel}").splitlines())
        except GitError:
            versions.append([])
    return versions


def _honest_rows(root: Path, rel: str) -> list[str]:
    """Everything ever committed by appending. An edited version is ignored, so restoring the rows is enough."""
    rows: list[str] = []
    for version in _committed_versions(root, rel):
        if version[: len(rows)] == rows:
            rows = version
    return rows


def _merged_rows(root: Path, rel: str) -> int:
    """Rows already on the main branch passed when they were merged. Squashing may drop the commits they
    name and files move later, so honest old rows must not be judged again."""
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        try:
            return len(git(root, "show", f"{ref}:{rel}").splitlines())
        except GitError:
            continue
    return 0


def _deletion_was_merged(root: Path, rel: str) -> bool:
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        try:
            newest = git(root, "log", "-n1", "--no-renames", "--first-parent", "--name-status", "--format=", ref, "--", rel)
        except GitError:
            continue
        return newest.startswith("D")
    return False


def _missing_logs(root: Path, present: set[str]) -> list[str]:
    try:
        ever = set(git(root, "log", "--first-parent", "--no-renames", "--diff-filter=A", "--name-only", "--format=", "--", TASKS).split("\n"))
    except GitError:
        return []
    kept = [(root / rel).read_text(encoding="utf-8").splitlines() for rel in present]
    gone = sorted(rel for rel in ever - present if rel.endswith("/decisions.tsv"))
    return [rel for rel in gone if not _deletion_was_merged(root, rel) and (rows := _honest_rows(root, rel)) and not any(k[: len(rows)] == rows for k in kept)]


def main() -> int:
    root = find_root(Path.cwd())
    logs = {p.relative_to(root).as_posix(): p for p in sorted((root / TASKS).rglob("decisions.tsv"))}
    problems = [f"{rel}: this log was deleted; restore it (moving it to another task folder is fine)" for rel in _missing_logs(root, set(logs))]
    for rel, log in logs.items():
        lines = log.read_text(encoding="utf-8").splitlines()
        rows = _honest_rows(root, rel)
        if lines[: len(rows)] != rows:
            problems.append(f"{rel}: committed rows were edited or removed; restore them and append a correction")
        problems += [f"{rel}: {problem}" for problem in _row_problems(root, lines, _merged_rows(root, rel))]
    for problem in problems:
        print(f"FAIL [decision-log]: [TASK-LOG-01] {problem}")
    if problems:
        print("    -> Remediation: never invent evidence. If something was not done, append a row that says so.")
        return 1
    print(f"OK [decision-log]: {len(logs)} log(s), every evidence pointer resolves and no row was rewritten.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
