#!/usr/bin/env python3
"""Live verification gate (LIVE-VERIFY-01/02): the real app must run, not just compile (zero deps).

`harness/config.json` names one command that launches the app, drives it like a user, checks what
happens, and saves proof into $HARNESS_EVIDENCE_DIR. This script runs it and trusts only two facts:
it exited 0, and it left non-empty proof behind. `/create-verification-skill` writes the command.

  LIVE-VERIFY-01  Product code exists but nothing runs the app, the run failed, or it left no proof.
  LIVE-VERIFY-02  The feature map (`verify-*/features/`) has unlisted, missing, or dead entries.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

from gate_state import GitError, find_root, is_product, list_files

EVIDENCE_DIR = ".harness/evidence"
SKILL_DIR = ".agents/skills"
SOURCE_RE = re.compile(r"^- Source:\s*(.+)$", re.MULTILINE)
LINK_RE = re.compile(r"\]\(\.?/?([\w.-]+\.md)\)")
MIN_REASON_CHARS = 15


def _product_files(root: Path) -> list[str]:
    source = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".go", ".rs", ".java", ".kt",
              ".swift", ".rb", ".php", ".cs", ".html", ".sql", ".sh"}
    return [p for p in list_files(root) if is_product(p) and Path(p).suffix in source]


def feature_map_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for folder in sorted((root / SKILL_DIR).glob("verify-*/features")):
        where = folder.relative_to(root).as_posix()
        index = folder / "README.md"
        if not index.is_file():
            problems.append(f"{where}: no README.md index")
            continue
        listed = set(LINK_RE.findall(index.read_text(encoding="utf-8")))
        present = {p.name for p in folder.glob("*.md")} - {"README.md"}
        problems += [f"{where}/{name}: not linked from README.md" for name in sorted(present - listed)]
        problems += [f"{where}/README.md: links to missing {name}" for name in sorted(listed - present - {"README.md"})]
        for name in sorted(present):
            sources = SOURCE_RE.findall((folder / name).read_text(encoding="utf-8"))
            if not sources:
                problems.append(f"{where}/{name}: no `- Source: <path>` line, so nobody can tell when it is stale")
            for path in (s.strip().strip("`") for line in sources for s in line.split(",")):
                if not (root / path).exists():
                    problems.append(f"{where}/{name}: source `{path}` no longer exists")
    return problems


def _fail(rule: str, message: str, fix: str) -> int:
    print(f"FAIL [live-verify]: [{rule}] {message}\n    -> Remediation: {fix}")
    return 1


def _stop_everything(app: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(app.pid)], capture_output=True, check=False)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(app.pid, signal.SIGKILL)
    app.wait()


def _run(root: Path, command: str, timeout: int) -> int:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    base = root / EVIDENCE_DIR
    proof = base / stamp
    proof.mkdir(parents=True)
    (base / ".gitignore").write_text("*\n", encoding="utf-8")
    print(f"Running the app: {command}", flush=True)
    log = base / f"{stamp}.log"
    env = {**os.environ, "HARNESS_EVIDENCE_DIR": str(proof)}
    with log.open("wb") as out:
        # Its own process group, so a server the command left behind cannot answer for the next version.
        app = subprocess.Popen(
            command, shell=True, cwd=root, env=env, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
        )
        try:
            code = app.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = -1
        _stop_everything(app)
    tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-25:])
    fix = "Fix the app, not the check. If the check itself is stale, use `/maintain-verification-skill`."
    if code != 0:
        why = f"timed out after {timeout}s" if code == -1 else f"exited {code}"
        return _fail("LIVE-VERIFY-01", f"live verification {why}. Last output:\n{tail}", fix)
    saved = [p for p in sorted(proof.rglob("*")) if p.is_file() and p.stat().st_size]
    if not saved:
        return _fail(
            "LIVE-VERIFY-01", "the command passed but saved no proof.",
            "Save what the app really did (screenshot, response, read-back data) into $HARNESS_EVIDENCE_DIR.",
        )
    print(f"OK [live-verify]: the app ran and left {len(saved)} proof file(s):")
    for path in saved[:10]:
        print(f"  {path.relative_to(root).as_posix()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the real app and require proof.")
    parser.add_argument("--config", default="harness/config.json")
    args = parser.parse_args()
    root = find_root(Path.cwd())
    full = json.loads((root / args.config).read_text(encoding="utf-8"))
    cfg = full.get("live_verify", {})
    try:
        product = _product_files(root)
    except GitError as exc:
        print(f"ERROR [live-verify]: {exc}")
        return 2

    if problems := feature_map_problems(root):
        return _fail(
            "LIVE-VERIFY-02", "the feature map is out of date:\n  " + "\n  ".join(problems),
            "Run `/maintain-verification-skill`.",
        )
    if command := str(cfg.get("command", "")).strip():
        return _run(root, command, int(cfg.get("timeout_seconds", 600)))
    if not product:
        print("OK [live-verify]: no product code yet, nothing to run.")
        return 0
    reason = str(cfg.get("not_applicable_reason", "")).strip()
    if len(reason) >= MIN_REASON_CHARS:
        print(f"WARN [live-verify]: the app is NOT run here. Reason on record: {reason}")
        return 0
    message = f"{len(product)} product file(s), but `live_verify.command` in harness/config.json is empty."
    if full.get("profile") == "lean":
        print(f"WARN [live-verify]: [LIVE-VERIFY-01] {message} Behavior is UNVERIFIED.")
        return 0
    return _fail(
        "LIVE-VERIFY-01", message,
        "Run `/create-verification-skill` and set the command. Only if nothing can be run at all, "
        "set `live_verify.not_applicable_reason` and tell the owner.",
    )


if __name__ == "__main__":
    sys.exit(main())
