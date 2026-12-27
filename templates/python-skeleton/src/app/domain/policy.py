"""Pure domain transition rules (zero I/O, zero store/entrypoint imports)."""
from __future__ import annotations

from app.contracts.models import ItemRecord, ItemStatus

ALLOWED_TRANSITIONS: dict[ItemStatus, frozenset[ItemStatus]] = {
    "draft": frozenset({"published", "archived"}),
    "published": frozenset({"archived"}),
    "archived": frozenset(),
}


def transition_item(record: ItemRecord, target_status: ItemStatus) -> ItemRecord:
    if target_status not in ALLOWED_TRANSITIONS[record.status]:
        raise ValueError(f"Illegal transition: {record.status} -> {target_status}")
    return ItemRecord(
        tenant_id=record.tenant_id,
        item_id=record.item_id,
        title=record.title,
        status=target_status,
    )
