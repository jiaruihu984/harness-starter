"""Starter Property Test Template: Apply -> Undo Metadata Round-Trip & Historical Payload Compat (INV-05).

Copy into `tests/` and register every state-mutating executor / command handler.
Catches partial-write undo handlers that forget to restore metadata fields (written/changed/summary/etc.)
or crash on pre-upgrade historical undo payloads missing newly added keys.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class RoundTripCase:
    name: str
    snapshot_fields: Callable[[], dict[str, Any]]
    apply_op: Callable[[], None]
    undo_op: Callable[[], None]


def assert_undo_restores_all_fields(case: RoundTripCase) -> None:
    before = case.snapshot_fields()
    case.apply_op()
    after_apply = case.snapshot_fields()
    assert after_apply != before, f"{case.name}: apply_op did not mutate tracked state"
    case.undo_op()
    after_undo = case.snapshot_fields()
    assert after_undo == before, (
        f"INV-05 VIOLATION in `{case.name}`: apply -> undo failed to restore all fields.\n"
        f"  before:     {before}\n"
        f"  after_undo: {after_undo}\n"
        "See .harness/pitfalls/05-state-machines-undo-and-workflows.md (PF-16)."
    )
