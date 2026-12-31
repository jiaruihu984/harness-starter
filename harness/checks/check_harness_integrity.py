#!/usr/bin/env python3
"""Meta-integrity checker for the Harness Workspace itself.

Enforces @poteto & OpenAI Harness Engineering discipline:
  1. AGENTS.md and CLAUDE.md stay concise (hard line caps from harness/config.json).
  2. Every INV-XX row in .harness/invariants.md references an existing pitfall file.
  3. .agents/skills/ and .claude/skills/ remain byte-for-byte identical (zero agent drift).
  4. Required governance files (.harness/evolution-log.md, CODEOWNERS, PR template) exist.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

INV_ROW_RE = re.compile(r"^\|\s*`(INV-\d+)`\s*\|([^|]+)\|([^|]+)\|\s*`([^`]+)`\s*\|$")


def main() -> int:
    root = Path.cwd()
    errors: list[str] = []

    cfg_path = root / "harness" / "config.json"
    if not cfg_path.is_file():
        errors.append("Missing harness/config.json")
        cfg = {}
    else:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    # 1. Entrypoint line caps (prevent prose bloat)
    for rel, cap in (cfg.get("max_lines") or {"AGENTS.md": 80, "CLAUDE.md": 40}).items():
        p = root / rel
        if not p.is_file():
            errors.append(f"Missing entrypoint file: {rel}")
            continue
        count = len(p.read_text(encoding="utf-8").splitlines())
        if count > cap:
            errors.append(
                f"{rel} has {count} lines (cap: {cap}). "
                "Prune prose and graduate enforceable rules into harness/checks/ (/no-prose)."
            )

    # 2. Required workspace & governance files
    for req in (
        ".harness/invariants.md",
        ".harness/boundaries.md",
        ".harness/principles.md",
        ".harness/engineering-workflow.md",
        ".harness/evolution-log.md",
        ".harness/playbooks/bug-fix.md",
        ".harness/playbooks/feature.md",
        ".harness/templates/resume.md",
        "harness/live_hooks.json",
        "harness/checks/session_change.py",
        "harness/checks/before_edit_hook.py",
        ".github/workflows/live-verify.yml",
        ".githooks/pre-commit",
        ".github/CODEOWNERS",
        ".github/PULL_REQUEST_TEMPLATE.md",
    ):
        if not (root / req).is_file():
            errors.append(f"Missing required harness governance file: {req}")

    # 3. Every INV-XX in .harness/invariants.md binds to a real pitfall file
    inv_path = root / ".harness" / "invariants.md"
    if inv_path.is_file():
        inv_count = 0
        for line in inv_path.read_text(encoding="utf-8").splitlines():
            m = INV_ROW_RE.match(line.strip())
            if not m:
                continue
            inv_count += 1
            inv_id, _desc, sensor, pitfall_ref = m.groups()
            if not re.search(r"`[^`]+`", sensor):
                errors.append(f"{inv_id} in .harness/invariants.md has no mechanical sensor/gate bound.")
            if not (root / pitfall_ref).is_file():
                errors.append(f"{inv_id} references missing pitfall file: {pitfall_ref}")
        if inv_count == 0:
            errors.append(".harness/invariants.md defines 0 `INV-XX` invariants.")

    # 4. .agents/skills and .claude/skills byte-identical sync
    agents_dir = root / ".agents" / "skills"
    claude_dir = root / ".claude" / "skills"
    if not agents_dir.is_dir() or not claude_dir.is_dir():
        errors.append("Both .agents/skills/ and .claude/skills/ must exist for multi-agent compatibility.")
    else:
        agents_files = {p.relative_to(agents_dir).as_posix(): p for p in agents_dir.rglob("*") if p.is_file()}
        claude_files = {p.relative_to(claude_dir).as_posix(): p for p in claude_dir.rglob("*") if p.is_file()}
        only_agents = sorted(set(agents_files) - set(claude_files))
        only_claude = sorted(set(claude_files) - set(agents_files))
        if only_agents:
            errors.append(f"Skills only in .agents/skills/ (sync to .claude/skills/): {only_agents}")
        if only_claude:
            errors.append(f"Skills only in .claude/skills/ (sync to .agents/skills/): {only_claude}")
        for rel in sorted(set(agents_files) & set(claude_files)):
            a_bytes = agents_files[rel].read_bytes().replace(b"\r\n", b"\n")
            c_bytes = claude_files[rel].read_bytes().replace(b"\r\n", b"\n")
            if a_bytes != c_bytes:
                errors.append(f"Skill drift between .agents/skills/{rel} and .claude/skills/{rel}.")

    if errors:
        print(f"FAIL [harness-integrity]: {len(errors)} issue(s):\n")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("OK [harness-integrity]: doc caps, invariant bindings, governance files, and dual skills are in sync.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
