"""Scratch git repositories that carry a copy of this harness, for the self-tests."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(repo: Path, *cmd: str, ok: bool = False, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(
        cmd, cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    if ok and res.returncode != 0:
        raise AssertionError(f"{cmd} exited {res.returncode}:\n{res.stdout}\n{res.stderr}")
    return res


def check(what: str, got: object, want: object) -> None:
    if got != want:
        raise AssertionError(f"{what}: expected {want}, got {got}")


def write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(repo: Path) -> str:
    run(repo, "git", "add", "-A", ok=True)
    run(repo, "git", "commit", "-q", "--allow-empty", "-m", "step", ok=True)
    return run(repo, "git", "rev-parse", "HEAD", ok=True).stdout.strip()


def copy_harness(repo: Path) -> None:
    """Copy the harness alone, with neutral settings: the project's code and choices must not sway these tests."""
    shutil.copytree(ROOT / "harness", repo / "harness", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / ".githooks", repo / ".githooks")
    write(repo, "scripts/local-gate.sh", (ROOT / "scripts/local-gate.sh").read_text(encoding="utf-8"))
    write(repo, ".claude/settings.json", (ROOT / "harness/live_hooks.json").read_text(encoding="utf-8"))
    path = repo / "harness/config.json"
    cfg = json.loads(path.read_text(encoding="utf-8"))
    cfg["profile"] = "standard"
    cfg["live_verify"] = {"command": "", "timeout_seconds": 600, "not_applicable_reason": ""}
    cfg["diff_discipline"] = {}
    for section, roots in (("architecture", ["src"]), ("hygiene", ["src"]), ("python", ["src"]), ("typescript", ["src"])):
        cfg[section]["roots"] = roots
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def make_repo(repo: Path) -> Path:
    copy_harness(repo)
    write(repo, ".gitignore", ".harness/evidence/\n__pycache__/\n")
    run(repo, "git", "init", "-q", ok=True)
    for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        run(repo, "git", "config", key, value, ok=True)
    commit(repo)
    return repo
