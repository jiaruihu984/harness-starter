#!/usr/bin/env python3
"""Stack freshness & obsolete-dependency mechanical guard (zero third-party dependencies).

Prevents AI agents from introducing deprecated, archived, or obsolete packages,
legacy linter configs, or removed Python stdlib modules from stale training priors.

Rules:
  STACK-OBS-01  Obsolete/deprecated dependency in package.json, pyproject.toml,
                requirements*.txt, or legacy config file (.eslintrc.*, tslint.json).
  STACK-OBS-02  Removed/deprecated Python stdlib module import (distutils, imp,
                optparse, pkg_resources, cgi, asyncore, asynchat).

Audited escape hatch (with expiry date):
  # harness-allow: STACK-OBS-02 until:YYYY-MM-DD -- <concrete reason>
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
from dataclasses import dataclass
from pathlib import Path

ALLOW_RE = re.compile(
    r"#\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$"
)
REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)")

DEFAULT_OBSOLETE_JS_PACKAGES: dict[str, str] = {
    "moment": "Use native `Intl.DateTimeFormat`, `Temporal`, or `date-fns` / `luxon`.",
    "request": "Archived HTTP client. Use native `fetch` or `undici`.",
    "react-scripts": "Create React App is deprecated. Use `vite` or a modern framework (`next`, `react-router`).",
    "tslint": "Deprecated since 2019. Use `eslint` flat config + `typescript-eslint`.",
    "node-sass": "Deprecated native binding. Use Dart `sass`.",
    "enzyme": "Unmaintained for modern React. Use `@testing-library/react`.",
    "bower": "Deprecated package manager. Use `pnpm` or `npm`.",
}

DEFAULT_OBSOLETE_PY_PACKAGES: dict[str, str] = {
    "nose": "Unmaintained test runner. Use `pytest`.",
    "pycrypto": "Unmaintained & vulnerable crypto lib. Use `cryptography`.",
    "python-jose": "Stagnant JWT library with open CVEs. Use `pyjwt` or `joserfc`.",
    "six": "Python 2/3 bridge is obsolete on Python 3.11+.",
    "mock": "Backport is obsolete. Use stdlib `unittest.mock`.",
}

DEFAULT_OBSOLETE_PY_IMPORTS: dict[str, str] = {
    "distutils": "Removed in Python 3.12. Use `setuptools`, `packaging`, or `sysconfig`.",
    "imp": "Removed in Python 3.12. Use `importlib`.",
    "optparse": "Deprecated CLI parser. Use `argparse`, `typer`, or `click`.",
    "pkg_resources": "Deprecated setuptools API. Use stdlib `importlib.metadata` / `importlib.resources`.",
    "cgi": "Removed in Python 3.13. Use `urllib.parse` / `email.message` / framework parsers.",
    "asyncore": "Removed in Python 3.12. Use `asyncio`.",
    "asynchat": "Removed in Python 3.12. Use `asyncio`.",
}

DEFAULT_OBSOLETE_CONFIG_FILES: dict[str, str] = {
    ".eslintrc": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    ".eslintrc.json": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    ".eslintrc.js": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    ".eslintrc.cjs": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    ".eslintrc.yml": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    ".eslintrc.yaml": "Legacy ESLint config format. Use modern flat config `eslint.config.mjs` (see `configs/eslint.config.mjs`).",
    "tslint.json": "TSLint is deprecated. Use `eslint.config.mjs` + `typescript-eslint`.",
}


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str
    remediation: str


def _norm(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _matches_any(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or rel.endswith(pat) or f"/{pat}" in f"/{rel}":
            return True
    return False


def _has_allow(lines: list[str], lineno: int, rule: str) -> bool:
    if 1 <= lineno <= len(lines):
        m = ALLOW_RE.search(lines[lineno - 1])
        if m and m.group(1) == rule and len((m.group(3) or "").strip()) >= 5:
            return True
    return False


def check_manifest_dir(scan_root: Path, repo_root: Path, cfg: dict) -> list[Violation]:
    violations: list[Violation] = []
    ignore = cfg.get("ignore_globs", ["**/node_modules/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**", "**/.git/**"])
    obs_js = {k.lower(): v for k, v in cfg.get("obsolete_js_packages", DEFAULT_OBSOLETE_JS_PACKAGES).items()}
    obs_py = {k.lower(): v for k, v in cfg.get("obsolete_py_packages", DEFAULT_OBSOLETE_PY_PACKAGES).items()}
    obs_cfg = cfg.get("obsolete_config_files", DEFAULT_OBSOLETE_CONFIG_FILES)

    for p in sorted(scan_root.rglob("*")):
        if not p.is_file():
            continue
        rel = _norm(p, repo_root)
        if _matches_any(rel, ignore):
            continue

        # 1. Legacy config files
        if p.name in obs_cfg:
            violations.append(
                Violation(
                    rel,
                    1,
                    "STACK-OBS-01",
                    f"Legacy config file `{p.name}` detected.",
                    obs_cfg[p.name],
                )
            )

        # 2. package.json dependencies
        if p.name == "package.json":
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                deps = data.get(section)
                if isinstance(deps, dict):
                    for dep in deps:
                        low = str(dep).lower()
                        if low in obs_js:
                            violations.append(
                                Violation(
                                    rel,
                                    1,
                                    "STACK-OBS-01",
                                    f"Obsolete JS/TS package `{dep}` in `{section}`.",
                                    obs_js[low],
                                )
                            )

        # 3. requirements*.txt
        if p.name.startswith("requirements") and p.suffix == ".txt":
            for idx, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
                stripped = line.split("#", 1)[0].strip()
                if not stripped or stripped.startswith("-"):
                    continue
                m = REQ_NAME_RE.match(stripped)
                if m:
                    pkg = m.group(1).lower().replace("_", "-")
                    if pkg in obs_py:
                        violations.append(
                            Violation(
                                rel,
                                idx,
                                "STACK-OBS-01",
                                f"Obsolete Python package `{m.group(1)}` in `{p.name}`.",
                                obs_py[pkg],
                            )
                        )

        # 4. pyproject.toml dependency strings (regex-based for zero external deps across Python versions)
        if p.name == "pyproject.toml":
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            for idx, line in enumerate(lines, start=1):
                if line.lstrip().startswith("#"):
                    continue
                for q in re.findall(r"""['"]([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?(?:\s*(?:==|>=|<=|~=|!=|<|>).*)?['"]""", line):
                    pkg = q.lower().replace("_", "-")
                    if pkg in obs_py:
                        violations.append(
                            Violation(
                                rel,
                                idx,
                                "STACK-OBS-01",
                                f"Obsolete Python package `{q}` in `pyproject.toml`.",
                                obs_py[pkg],
                            )
                        )

    return violations


def check_python_obsolete_imports(py_files: list[Path], repo_root: Path, cfg: dict) -> list[Violation]:
    obs_imports = cfg.get("obsolete_py_imports", DEFAULT_OBSOLETE_PY_IMPORTS)
    violations: list[Violation] = []
    for f in py_files:
        rel = _norm(f, repo_root)
        raw = f.read_text(encoding="utf-8", errors="replace")
        lines = raw.splitlines()
        try:
            tree = ast.parse(raw, filename=str(f))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            names: list[tuple[int, str]] = []
            if isinstance(node, ast.Import):
                names = [(node.lineno, a.name.split(".")[0]) for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [(node.lineno, node.module.split(".")[0])]
            for lineno, top in names:
                if top in obs_imports and not _has_allow(lines, lineno, "STACK-OBS-02"):
                    violations.append(
                        Violation(
                            rel,
                            lineno,
                            "STACK-OBS-02",
                            f"Obsolete/removed Python stdlib module `{top}` imported.",
                            obs_imports[top],
                        )
                    )
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check for obsolete packages, legacy configs, and removed stdlib imports.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--roots", nargs="*", help="Override scan roots")
    args = parser.parse_args(argv)

    repo_root = Path.cwd()
    cfg_path = Path(args.config)
    full_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    stack_cfg = full_cfg.get("stack_freshness", {})

    manifest_roots = [Path(r) for r in args.roots] if args.roots is not None else [repo_root]
    py_roots = (
        args.roots
        if args.roots is not None
        else full_cfg.get("python", {}).get("roots", ["src", "scripts"])
    )
    ignore = stack_cfg.get(
        "ignore_globs",
        ["**/node_modules/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**", "**/.git/**", "**/tests/**"],
    )

    violations: list[Violation] = []
    for mr in manifest_roots:
        if mr.is_dir():
            violations.extend(check_manifest_dir(mr, repo_root, stack_cfg))

    py_files: list[Path] = []
    for r in py_roots:
        p = Path(r)
        if not p.exists():
            continue
        if p.is_file() and p.suffix == ".py":
            py_files.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*.py")):
                if not _matches_any(_norm(f, repo_root), ignore):
                    py_files.append(f)

    violations.extend(check_python_obsolete_imports(py_files, repo_root, stack_cfg))

    if violations:
        print(f"FAIL [stack-freshness]: {len(violations)} violation(s):\n")
        for v in violations:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Remediation: {v.remediation}\n")
        return 1

    print(f"OK [stack-freshness]: 0 obsolete dependencies, legacy configs, or deprecated imports found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
