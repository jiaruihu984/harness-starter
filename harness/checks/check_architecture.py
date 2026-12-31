#!/usr/bin/env python3
"""Self-explaining path & architecture boundary guard (zero third-party dependencies).

Enforces @poteto's core rule: "Let the directory and path names speak for themselves,
and mechanically block boundary violations before they ever reach human review."

Rules enforced across Python and TypeScript/JavaScript:
  ARCH-NAME-01      Ban junk-drawer filenames (utils, helpers, common, misc, temp, stuff).
  ARCH-SIZE-01      Cap source file length (default 400 lines) to prevent god-files.
  ARCH-INTERNAL-01  Block cross-feature imports into `*/internal/*` or `*/_internal/*`.
  ARCH-BOUNDARY-01  Enforce runtime/trust boundaries from path & suffix (`client`/`*.client.*`
                    vs `server`/`*.server.*`, `renderer` vs `main-process`).
  ARCH-PURE-01      Enforce pure-logic isolation for `contracts/`, `domain/`, and `*.pure.*`.
  ARCH-LAYER-01     Enforce layered DAG: contracts < primitives < domain < store < features < entrypoints.

Audited escape hatch (with expiry date):
  # harness-allow: <RULE_ID> until:YYYY-MM-DD -- <concrete reason>
  // harness-allow: <RULE_ID> until:YYYY-MM-DD -- <concrete reason>
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import posixpath
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from gate_state import files_under

ALLOW_RE = re.compile(
    r"(?:#|//)\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$"
)
TS_IMPORT_RE = re.compile(
    r"""(?:\b(?:import|export)\b[^'"\n;]*?\bfrom\s*['"]([^'"]+)['"]|\bimport\s*\(\s*['"]([^'"]+)['"]\s*\)|\bimport\s+['"]([^'"]+)['"]|\brequire\s*\(\s*['"]([^'"]+)['"]\s*\))"""
)

PY_EXTS = {".py"}
TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

DEFAULT_LAYER_ORDER = ["contracts", "primitives", "domain", "store", "features", "entrypoints"]
DEFAULT_BANNED_STEMS = {"utils", "util", "helpers", "helper", "common", "misc", "temp", "stuff"}
DEFAULT_PURE_BANNED_IMPORTS = [
    "os", "subprocess", "shutil", "pathlib", "socket", "http", "urllib",
    "requests", "httpx", "aiohttp", "sqlalchemy", "psycopg", "psycopg2", "sqlite3",
    "redis", "boto3", "node:fs", "node:http", "node:https", "node:net",
    "node:child_process", "node:tls", "fs", "child_process",
]
DEFAULT_CLIENT_BANNED_IMPORTS = [
    "node:fs", "node:child_process", "node:net", "node:tls", "node:crypto",
    "fs", "child_process", "sqlalchemy", "psycopg", "sqlite3",
]
DEFAULT_SERVER_BANNED_IMPORTS = [
    "react-dom", "obsidian",
]


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str
    remediation: str
    severity: str = "error"  # "error" or "warn"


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


def _has_valid_allow(lines: list[str], lineno: int, rule: str) -> bool:
    idxs = [lineno - 1] if lineno > 0 else list(range(min(5, len(lines))))
    for idx in idxs:
        if 0 <= idx < len(lines):
            m = ALLOW_RE.search(lines[idx])
            if m and m.group(1) == rule and len((m.group(3) or "").strip()) >= 5:
                return True
    return False


def _strip_ts_comments_preserve_lines(src: str) -> list[str]:
    out: list[str] = []
    i = 0
    n = len(src)
    in_s = in_d = in_t = in_lc = in_bc = False
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if in_lc:
            if ch == "\n":
                in_lc = False
                out.append("\n")
            i += 1
            continue
        if in_bc:
            if ch == "*" and nxt == "/":
                in_bc = False
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
            continue
        if in_s:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_s = False
            i += 1
            continue
        if in_d:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_d = False
            i += 1
            continue
        if in_t:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == "`":
                in_t = False
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_lc = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_bc = True
            i += 2
            continue
        if ch == "'":
            in_s = True
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            in_d = True
            out.append(ch)
            i += 1
            continue
        if ch == "`":
            in_t = True
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out).splitlines()


def _extract_py_imports(raw: str, rel: str) -> list[tuple[int, str, str]]:
    """Return list of (lineno, raw_import, resolved_posix_hint)."""
    try:
        tree = ast.parse(raw, filename=rel)
    except SyntaxError:
        return []
    cur_dir = posixpath.dirname(rel)
    results: list[tuple[int, str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name
                results.append((node.lineno, mod, mod.replace(".", "/")))
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            level = node.level or 0
            if level > 0:
                base = cur_dir
                for _ in range(level - 1):
                    base = posixpath.dirname(base)
                sub = mod.replace(".", "/")
                resolved = posixpath.normpath(posixpath.join(base, sub)) if sub else base
                raw_name = "." * level + mod
                results.append((node.lineno, raw_name, resolved))
                for alias in node.names:
                    if alias.name != "*":
                        results.append((
                            node.lineno,
                            f"{raw_name}.{alias.name}" if mod else f"{raw_name}{alias.name}",
                            posixpath.normpath(posixpath.join(resolved, alias.name)),
                        ))
            else:
                results.append((node.lineno, mod, mod.replace(".", "/")))
                for alias in node.names:
                    if alias.name != "*":
                        full = f"{mod}.{alias.name}" if mod else alias.name
                        results.append((node.lineno, full, full.replace(".", "/")))
    return results


def _extract_ts_imports(raw: str, rel: str) -> list[tuple[int, str, str]]:
    code_lines = _strip_ts_comments_preserve_lines(raw)
    cur_dir = posixpath.dirname(rel)
    results: list[tuple[int, str, str]] = []
    for idx, line in enumerate(code_lines, start=1):
        for m in TS_IMPORT_RE.finditer(line):
            spec = m.group(1) or m.group(2) or m.group(3) or m.group(4) or ""
            if not spec:
                continue
            if spec.startswith("."):
                resolved = posixpath.normpath(posixpath.join(cur_dir, spec))
            else:
                resolved = spec
            results.append((idx, spec, resolved))
    return results


def _path_segments(rel: str) -> list[str]:
    return [seg for seg in rel.replace("\\", "/").split("/") if seg]


def _feature_owner(rel: str) -> tuple[str, str] | None:
    """Return (container, feature_name) if path is inside features/<x>/ or modules/<x>/."""
    segs = _path_segments(rel)
    for i, seg in enumerate(segs[:-1]):
        if seg in {"features", "modules"} and i + 1 < len(segs):
            return (seg, segs[i + 1])
    return None


def _target_internal_owner(resolved: str) -> tuple[str, str] | None:
    segs = _path_segments(resolved)
    for i, seg in enumerate(segs):
        if seg in {"features", "modules"} and i + 2 < len(segs):
            if segs[i + 2] in {"internal", "_internal"}:
                return (seg, segs[i + 1])
    return None


def _layer_of(path_or_import: str, layer_order: list[str]) -> str | None:
    segs = _path_segments(path_or_import)
    for layer in layer_order:
        if layer in segs:
            return layer
    return None


def _is_client_path(rel: str) -> bool:
    segs = _path_segments(rel)
    name = segs[-1] if segs else ""
    stem = name.rsplit(".", 1)[0]
    return (
        any(s in {"client", "renderer", "electron-renderer", "ui"} for s in segs[:-1])
        or ".client." in name
        or ".renderer." in name
        or stem.endswith("_client")
        or stem.endswith("_renderer")
    )


def _is_server_path(rel: str) -> bool:
    segs = _path_segments(rel)
    name = segs[-1] if segs else ""
    stem = name.rsplit(".", 1)[0]
    return (
        any(s in {"server", "main-process", "electron-main"} for s in segs[:-1])
        or ".server." in name
        or ".main." in name
        or stem.endswith("_server")
    )


def _is_pure_path(rel: str) -> bool:
    segs = _path_segments(rel)
    name = segs[-1] if segs else ""
    stem = name.rsplit(".", 1)[0]
    return (
        any(s in {"contracts", "domain"} for s in segs[:-1])
        or ".pure." in name
        or stem.endswith("_pure")
    )


def _matches_module_ban(raw_imp: str, resolved: str, banned: list[str]) -> str | None:
    low_raw = raw_imp.lower()
    low_res = resolved.lower()
    for b in banned:
        bl = b.lower()
        if (
            low_raw == bl
            or low_raw.startswith(f"{bl}.")
            or low_raw.startswith(f"{bl}/")
            or low_res == bl
            or low_res.startswith(f"{bl}/")
            or f"/{bl}/" in f"/{low_res}/"
        ):
            return b
    return None


def check_file(path: Path, rel: str, cfg: dict, profile: str = "standard") -> list[Violation]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    violations: list[Violation] = []

    allowed_paths = cfg.get("allowed_paths", {})
    layer_order = cfg.get("layer_order", DEFAULT_LAYER_ORDER)
    banned_stems = {s.lower() for s in cfg.get("banned_filenames", DEFAULT_BANNED_STEMS)}
    max_lines = int(
        cfg.get("strict_max_source_lines", 400)
        if profile == "strict"
        else cfg.get("max_source_lines", 500)
    )
    pure_banned = cfg.get("pure_banned_imports", DEFAULT_PURE_BANNED_IMPORTS)
    client_banned = cfg.get("client_banned_imports", DEFAULT_CLIENT_BANNED_IMPORTS)
    server_banned = cfg.get("server_banned_imports", DEFAULT_SERVER_BANNED_IMPORTS)

    def report(lineno: int, rule: str, message: str, remediation: str, severity: str = "error") -> None:
        if _matches_any(rel, allowed_paths.get(rule, [])):
            return
        if _has_valid_allow(lines, lineno, rule):
            return
        violations.append(Violation(rel, lineno, rule, message, remediation, severity))

    # 1. ARCH-NAME-01: Junk-drawer filenames (strict=error, standard=warn, lean=off)
    if profile != "lean":
        base_stem = path.name.split(".")[0].lower()
        if base_stem in banned_stems and base_stem != "__init__":
            report(
                1,
                "ARCH-NAME-01",
                f"Junk-drawer filename `{path.name}` hides domain ownership and encourages unrelated dumping.",
                "Rename after the domain responsibility and place it in `domain/`, `primitives/`, or `features/<name>/internal/`.",
                severity="error" if profile == "strict" else "warn",
            )

    # 2. ARCH-SIZE-01: God-file line cap (strict=error@400, standard=warn@500, lean=off)
    if profile != "lean" and max_lines > 0 and len(lines) > max_lines:
        report(
            1,
            "ARCH-SIZE-01",
            f"File `{rel}` has {len(lines)} lines (limit: {max_lines}). Oversized files blur boundaries and degrade agent edits.",
            f"Split into cohesive modules under <= {max_lines} lines each (pure logic in `domain/`, I/O in `store/`, private helpers in `internal/`).",
            severity="error" if profile == "strict" else "warn",
        )

    imports = _extract_py_imports(raw, rel) if path.suffix in PY_EXTS else _extract_ts_imports(raw, rel)
    src_feature = _feature_owner(rel)
    src_layer = _layer_of(rel, layer_order)
    is_client = _is_client_path(rel)
    is_server = _is_server_path(rel)
    is_pure = _is_pure_path(rel)

    seen_report_keys: set[tuple[int, str, str]] = set()

    for lineno, raw_imp, resolved in imports:
        # 3. ARCH-INTERNAL-01: Cross-feature internal/ isolation
        target_internal = _target_internal_owner(resolved)
        if target_internal and src_feature != target_internal:
            container, feat = target_internal
            key = (lineno, "ARCH-INTERNAL-01", f"{container}/{feat}")
            if key not in seen_report_keys:
                seen_report_keys.add(key)
                report(
                    lineno,
                    "ARCH-INTERNAL-01",
                    f"Cross-module import into private `{container}/{feat}/internal/` via `{raw_imp}`.",
                    f"Import only from `{container}/{feat}/public` (or `api.py`). Never cross into another feature's `internal/` directory.",
                )

        # 4. ARCH-BOUNDARY-01: Client <-> Server path/suffix isolation
        if is_client:
            if _is_server_path(resolved) or _matches_module_ban(raw_imp, resolved, client_banned):
                key = (lineno, "ARCH-BOUNDARY-01", raw_imp)
                if key not in seen_report_keys:
                    seen_report_keys.add(key)
                    report(
                        lineno,
                        "ARCH-BOUNDARY-01",
                        f"Client/renderer path `{rel}` imports server/privileged target `{raw_imp}`.",
                        "Keep `*.client.*`/`client/`/`renderer/` isolated from `*.server.*`/`server/`/DB/filesystem. Communicate through typed RPC or `contracts/`.",
                    )
            if _layer_of(resolved, layer_order) == "store":
                key = (lineno, "ARCH-BOUNDARY-01", f"store:{raw_imp}")
                if key not in seen_report_keys:
                    seen_report_keys.add(key)
                    report(
                        lineno,
                        "ARCH-BOUNDARY-01",
                        f"Client path `{rel}` imports persistence `store/` via `{raw_imp}`.",
                        "Route client requests through server/API entrypoints and share only `contracts/` types.",
                    )
        if is_server:
            if _is_client_path(resolved) or _matches_module_ban(raw_imp, resolved, server_banned):
                key = (lineno, "ARCH-BOUNDARY-01", raw_imp)
                if key not in seen_report_keys:
                    seen_report_keys.add(key)
                    report(
                        lineno,
                        "ARCH-BOUNDARY-01",
                        f"Server/main-process path `{rel}` imports client/UI target `{raw_imp}`.",
                        "Keep `*.server.*`/`server/` isolated from `*.client.*`/`renderer/`/`ui/`. Share data shapes via `contracts/`.",
                    )

        # 5. ARCH-PURE-01: Pure path/suffix isolation
        if is_pure:
            banned_hit = _matches_module_ban(raw_imp, resolved, pure_banned)
            target_layer = _layer_of(resolved, layer_order)
            if banned_hit or target_layer in {"store", "entrypoints"}:
                key = (lineno, "ARCH-PURE-01", raw_imp)
                if key not in seen_report_keys:
                    seen_report_keys.add(key)
                    report(
                        lineno,
                        "ARCH-PURE-01",
                        f"Pure module `{rel}` imports side-effect/I/O module `{raw_imp}`.",
                        "Keep `contracts/`, `domain/`, and `*.pure.*` pure with zero I/O or adapter imports. Pass data or ports in from `features/` or `entrypoints/`.",
                    )

        # 6. ARCH-LAYER-01: Strict Layered DAG
        if src_layer is not None:
            target_layer = _layer_of(resolved, layer_order)
            if target_layer is not None and target_layer != src_layer:
                src_rank = layer_order.index(src_layer)
                tgt_rank = layer_order.index(target_layer)
                if tgt_rank > src_rank:
                    key = (lineno, "ARCH-LAYER-01", f"{src_layer}->{target_layer}:{raw_imp}")
                    if key not in seen_report_keys:
                        seen_report_keys.add(key)
                        report(
                            lineno,
                            "ARCH-LAYER-01",
                            f"Upward layer import: `{src_layer}/` imports upper layer `{target_layer}/` via `{raw_imp}`.",
                            f"Respect the DAG ({' < '.join(layer_order)}). Move shared types down to `contracts/` or pass callbacks/data from `{target_layer}/`.",
                        )

    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check path-based architecture & isolation boundaries.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--roots", nargs="*", help="Override scan roots")
    parser.add_argument("--profile", choices=["lean", "standard", "strict"], help="Override enforcement profile")
    args = parser.parse_args(argv)

    repo_root = Path.cwd()
    cfg_path = Path(args.config)
    full_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    arch_cfg = full_cfg.get("architecture", {})
    profile = args.profile or full_cfg.get("profile", "standard")

    if args.roots is not None:
        roots = args.roots
    else:
        roots = arch_cfg.get("roots")
        if roots is None:
            py_roots = full_cfg.get("python", {}).get("roots", ["src"])
            ts_roots = full_cfg.get("typescript", {}).get("roots", ["web/src", "frontend/src", "packages"])
            roots = list(dict.fromkeys([*py_roots, *ts_roots]))

    ignore = arch_cfg.get(
        "ignore_globs",
        [
            "**/__pycache__/**", "**/.venv/**", "**/node_modules/**",
            "**/dist/**", "**/build/**", "**/migrations/**",
            "**/tests/**", "**/*.test.*", "**/*.spec.*",
        ],
    )

    files: list[Path] = []
    for r in roots:
        p = Path(r)
        if not p.exists():
            continue
        if p.is_file() and p.suffix in (PY_EXTS | TS_EXTS):
            files.append(p)
        elif p.is_dir():
            for f in files_under(p):
                if f.suffix in (PY_EXTS | TS_EXTS):
                    rel = _norm(f, repo_root)
                    if not _matches_any(rel, ignore):
                        files.append(f)

    all_violations: list[Violation] = []
    for f in files:
        all_violations.extend(check_file(f, _norm(f, repo_root), arch_cfg, profile=profile))

    errors = [v for v in all_violations if v.severity == "error"]
    warns = [v for v in all_violations if v.severity == "warn"]

    if warns:
        print(f"WARN [architecture:{profile}]: {len(warns)} advisory notice(s) across {len(files)} file(s):\n")
        for v in warns:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Suggestion: {v.remediation}\n")

    if errors:
        print(f"FAIL [architecture:{profile}]: {len(errors)} violation(s) across {len(files)} file(s):\n")
        for v in errors:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Remediation: {v.remediation}\n")
        return 1

    print(f"OK [architecture:{profile}]: 0 errors, {len(warns)} warning(s) ({len(files)} file(s) scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
