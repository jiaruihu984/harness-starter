#!/usr/bin/env python3
"""What code state has been verified? Shared by the gate, the live hooks and the PR checks (zero deps).

A state is the git tree of the working directory: tracked, changed and new files, minus ignored ones.
It follows content, so committing, deleting, or adding a folder cannot hide unverified work, and an
unchanged state never needs a second run. Records live in the git directory and are never committed.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

NOT_CODE_SUFFIXES = {".md", ".rst", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".pdf"}
NOT_CODE_DIRS = {".harness", ".agents", ".cursor"}
PROTOTYPE_DIRS = {"prototype", "prototypes"}
SHIPPED_DIRS = {"src", "lib", "app", "apps", "packages", "server", "backend", "api", "components", "pages"}
GENERATED_DIRS = {"__pycache__", ".pytest_cache", ".venv", ".worktrees", "node_modules"}
BASELINE = ".harness/ratchet-baseline.json"
HARNESS_DIRS = (".claude/", ".githooks/", ".github/", "configs/", "harness/", "templates/")
HARNESS_FILES = {
    ".gitignore", "scripts/bootstrap.ps1", "scripts/bootstrap.sh", "scripts/local-gate.ps1",
    "scripts/local-gate.sh", "scripts/worktree.ps1", "scripts/worktree.sh",
}
SECRET_ENV_SUFFIXES = ("", ".local", ".*.local", ".development", ".test", ".staging", ".production")


class GitError(RuntimeError):
    """Git could not answer, so no conclusion about the code state is possible."""


def git(root: Path, *args: str, env: dict[str, str] | None = None) -> str:
    # Fixed settings, so that one person's git configuration cannot change a diff or its digest.
    fixed = ("core.quotePath=false", "diff.noprefix=false", "diff.mnemonicPrefix=false", "diff.orderFile=/dev/null")
    cmd = ["git", *(part for setting in fixed for part in ("-c", setting)), *args]
    try:
        proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, check=False)
    except OSError as exc:
        raise GitError(f"git could not start: {exc}") from exc
    if proc.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout.decode("utf-8", "replace").strip("\n")


def main_branch(root: Path) -> str | None:
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        try:
            git(root, "rev-parse", "--verify", "--quiet", ref)
        except GitError:
            continue
        return ref
    return None


def find_root(start: Path) -> Path:
    """The harness checkout containing `start` (so worktrees resolve to themselves), else this one."""
    for folder in (start, *start.parents):
        if (folder / "harness" / "checks" / "gate_state.py").is_file() and (folder / ".git").exists():
            return folder
    return Path(__file__).resolve().parents[2]


def is_code(path: str) -> bool:
    """Everything that can change behavior or loosen a gate; only prose, media, prototypes and generated files are excluded."""
    pure = PurePosixPath(path)
    if path == BASELINE:
        return True
    folders = set(pure.parts[:-1])
    if GENERATED_DIRS & set(pure.parts) or (PROTOTYPE_DIRS & folders and not SHIPPED_DIRS & folders):
        return False
    return pure.suffix.lower() not in NOT_CODE_SUFFIXES and pure.parts[0] not in NOT_CODE_DIRS


def is_product(path: str) -> bool:
    """Code of the project itself, as opposed to the harness that guards it."""
    return is_code(path) and not path.startswith(HARNESS_DIRS) and path not in HARNESS_FILES


def worktree_tree(root: Path) -> str:
    """Tree id of the working directory, computed in a throwaway index so staging is untouched."""
    index = root / git(root, "rev-parse", "--git-path", "index")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "index"
        if index.is_file():
            scratch.write_bytes(index.read_bytes())
        env = {**os.environ, "GIT_INDEX_FILE": str(scratch)}
        # Secrets must not be copied into git objects even when .gitignore forgot them.
        skip = [f":(exclude,glob)**/.env{end}" for end in SECRET_ENV_SUFFIXES]
        skip += [f":(exclude,glob)**/{name}/**" for name in sorted(GENERATED_DIRS)]
        git(root, "add", "-A", "--", ".", *skip, env=env)
        return git(root, "write-tree", env=env)


def list_files(root: Path) -> list[str]:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    return sorted({p for p in listed if p and (root / p).is_file()})


def files_under(folder: Path) -> list[Path]:
    """Files a checker should look at: what git tracks or would add, so ignored copies and records cost nothing."""
    try:
        listed = git(Path.cwd(), "--literal-pathspecs", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", str(folder))
    except GitError:
        return sorted(p for p in folder.rglob("*") if p.is_file())
    return sorted({Path(p) for p in listed.split("\0") if p and Path(p).is_file()})


def changed_paths(root: Path, old: str, new: str) -> list[str]:
    return [p for p in git(root, "diff", "--name-only", "--no-renames", "-z", old, new).split("\0") if p]


def patch_digest(root: Path, base: str, head: str, tree: str | None = None) -> tuple[str, list[str]]:
    """(digest, files) of the code changed since the merge base; `tree` stands in for uncommitted work on `head`.

    Line numbers are left out, so merging the base branch in keeps the digest unless the change moved.
    """
    fork = git(root, "merge-base", base, head)
    head = tree or head
    files = sorted(p for p in changed_paths(root, fork, head) if is_code(p))
    if not files:
        return "", []
    options = ("--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "--full-index", "-U3", "--diff-algorithm=myers")
    digest = hashlib.sha256()
    blob_ids = ""
    for line in git(root, "diff", *options, fork, head, "--", *(f":(literal){p}" for p in files)).split("\n"):
        if line.startswith("index "):
            blob_ids = line
        elif line.startswith("Binary files "):
            digest.update(blob_ids.encode() + b"\n")
        elif not line.startswith("@@"):
            digest.update(line.encode() + b"\n")
    return digest.hexdigest()[:12], files


def _record_path(root: Path, name: str) -> Path:
    return root / git(root, "rev-parse", "--git-path", f"harness/{name}.json")


def read_record(root: Path, name: str) -> dict:
    try:
        data = json.loads(_record_path(root, name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_record(root: Path, name: str, data: dict) -> None:
    path = _record_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")


def record_pass(root: Path, tree: str, level: str) -> None:
    passed = read_record(root, "gate")
    passed[level] = tree
    if level == "full":
        passed["fast"] = tree
    write_record(root, "gate", passed)


def passed_tree(root: Path, level: str) -> str:
    return str(read_record(root, "gate").get(level, ""))


def start_session(root: Path, session_id: str) -> None:
    """Remember where a session began. Resuming or compacting keeps the original starting point."""
    sessions = read_record(root, "sessions")
    if session_id and session_id not in sessions:
        sessions[session_id] = worktree_tree(root)
        write_record(root, "sessions", dict(list(sessions.items())[-50:]))


def _fallback_start(root: Path) -> str:
    """Without a session record, everything not on the main branch counts as unverified."""
    for ref in ("origin/HEAD", "origin/main", "origin/master", "HEAD"):
        try:
            return git(root, "merge-base", ref, "HEAD")
        except GitError:
            continue
    return git(root, "hash-object", "-t", "tree", os.devnull)


def session_start(root: Path, session_id: str) -> str:
    return read_record(root, "sessions").get(session_id) or _fallback_start(root)


def unverified_files(root: Path, session_id: str) -> list[str]:
    """Code that differs both from the last passing gate and from the start of this session."""
    now = worktree_tree(root)
    since_start = changed_paths(root, session_start(root, session_id), now)
    passed = passed_tree(root, "fast")
    try:
        since_pass = changed_paths(root, passed, now) if passed else since_start
    except GitError:
        since_pass = since_start
    if not any(map(is_code, since_start)):
        return []
    return [p for p in since_pass if is_code(p)]
