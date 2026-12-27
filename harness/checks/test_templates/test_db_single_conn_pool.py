"""Starter Contract Test Template: Single-Connection Pool (`max_size=1`) Deadlock Detector (INV-02).

Copy into `tests/` and wire your app's DB pool factory.
Any code path that holds Conn #1 in a transaction and opens a nested raw `pool.connection()`
will hang/fail immediately under `max_size=1` instead of deadlocking silently in production.
"""
from __future__ import annotations

import contextlib
import threading
import time
from typing import Iterator


class SingleConnPool:
    """Minimal 1-slot pool wrapper to detect nested connection checkouts in unit/integration tests."""

    def __init__(self, inner_pool, *, timeout: float = 1.0) -> None:
        self._inner = inner_pool
        self._timeout = timeout
        self._sem = threading.BoundedSemaphore(1)

    @contextlib.contextmanager
    def connection(self) -> Iterator[object]:
        if not self._sem.acquire(timeout=self._timeout):
            raise AssertionError(
                "INV-02 VIOLATION: Nested `pool.connection()` detected while a connection is already held! "
                "Use `pinned.connection(pool)` inside active transactions or move reads/callbacks outside."
            )
        try:
            with self._inner.connection() as conn:
                yield conn
        finally:
            self._sem.release()


def test_single_conn_pool_catches_nested_checkout() -> None:
    class _Dummy:
        @contextlib.contextmanager
        def connection(self):
            yield object()

    pool = SingleConnPool(_Dummy(), timeout=0.05)
    t0 = time.monotonic()
    with pool.connection():
        try:
            with pool.connection():
                raise AssertionError("Nested checkout should have failed")
        except AssertionError as exc:
            assert "INV-02 VIOLATION" in str(exc)
    assert time.monotonic() - t0 < 1.0
