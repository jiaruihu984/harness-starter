"""Starter Contract Test Template: Opt-Out Route Security & Privacy Inventory (INV-03).

Copy into `tests/` and point `APP_IMPORT` at your FastAPI/Starlette app.
Every HTTP route MUST appear in an explicit policy bucket (public / admin / guarded-user-read / guarded-mutation).
Any newly added route that forgets to register its auth/privacy policy fails CI immediately.
"""
from __future__ import annotations

from typing import Iterable


PUBLIC_ROUTES: frozenset[tuple[str, str]] = frozenset({
    ("GET", "/health"),
    ("GET", "/health/ready"),
})

ADMIN_ONLY_ROUTES: frozenset[tuple[str, str]] = frozenset({
    # ("POST", "/admin/providers"),
})

PRIVACY_GUARDED_ROUTES: frozenset[tuple[str, str]] = frozenset({
    # ("GET", "/api/items"),
})


def assert_all_routes_classified(routes: Iterable[tuple[str, str]]) -> None:
    known = PUBLIC_ROUTES | ADMIN_ONLY_ROUTES | PRIVACY_GUARDED_ROUTES
    unclassified = sorted(set(routes) - known)
    assert not unclassified, (
        "INV-03 VIOLATION: Unclassified route(s) found without an explicit auth/privacy policy:\n"
        + "\n".join(f"  - {method} {path}" for method, path in unclassified)
        + "\nRegister each route with its single-snapshot privacy/auth guard and add it to the policy matrix."
    )


def test_route_policy_matrix_blocks_unclassified_routes() -> None:
    assert_all_routes_classified([("GET", "/health")])
    try:
        assert_all_routes_classified([("GET", "/health"), ("GET", "/api/unreviewed-leak")])
    except AssertionError as exc:
        assert "INV-03 VIOLATION" in str(exc)
    else:
        raise AssertionError("Expected unclassified route to fail contract check")
