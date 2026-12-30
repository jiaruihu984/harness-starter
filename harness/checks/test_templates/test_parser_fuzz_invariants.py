"""Starter Fuzz / Security Test Template: NUL Bytes, Zip-Bombs & Windows Reserved Names (INV-04).

Copy into `tests/` and register every parser, URL fetcher, search adapter, and filename sanitizer.
CI will automatically feed hostile payloads into every registered adapter.
"""
from __future__ import annotations

import io
import time
import zipfile
from typing import Callable

WINDOWS_RESERVED = (
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "COM1",
    "LPT1",
    "CON.v2.pdf",
    "aux.md",
    "folder/../../escape",
)


def make_lzma_zip_bomb_sample() -> bytes:
    """Small ZIP_LZMA archive with high expansion ratio for testing decompression method/size guards."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_LZMA) as zf:
        zf.writestr("word/document.xml", b"A" * (2 * 1024 * 1024))
    return buf.getvalue()


def assert_no_nul_bytes(output: str, *, parser_name: str) -> None:
    assert "\x00" not in output, (
        f"INV-04 VIOLATION: `{parser_name}` emitted raw `\\x00` NUL byte(s), "
        "which crash PostgreSQL TEXT/JSONB writes (see .harness/pitfalls/04 PF-12)."
    )


def assert_sanitizer_blocks_windows_hazards(sanitize: Callable[[str], str]) -> None:
    for raw in WINDOWS_RESERVED:
        clean = sanitize(raw)
        stem = clean.split("/")[-1].split(".")[0].upper()
        assert ".." not in clean, f"Path traversal survived sanitizer: {raw!r} -> {clean!r}"
        assert stem not in {"CON", "PRN", "AUX", "NUL", "COM1", "LPT1"}, (
            f"Windows reserved device name survived sanitizer: {raw!r} -> {clean!r}"
        )


def assert_no_redos_freeze(
    transform: Callable[[str], str],
    *,
    name: str,
    budget_seconds: float = 0.05,
) -> None:
    """Feed classic 300-char catastrophic backtracking payloads into any parser/sanitizer."""
    payloads = (
        "    " * 75 + "<img src=x onerror=alert(1)",
        "<" + "a " * 150 + "!",
        "[" + "x" * 300 + "](" + "a" * 300,
        "a" * 300 + "!",
        "\n    \t" * 60 + "<script>",
    )
    for sample in payloads:
        t0 = time.perf_counter()
        transform(sample)
        elapsed = time.perf_counter() - t0
        assert elapsed < budget_seconds, (
            f"INV-04 ReDoS VIOLATION: `{name}` took {elapsed:.3f}s (budget {budget_seconds:.3f}s) "
            f"on 300-char hostile payload {sample[:40]!r} (see PF-16)."
        )
