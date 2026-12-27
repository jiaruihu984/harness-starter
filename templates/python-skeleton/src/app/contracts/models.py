"""Pure domain contracts: branded IDs and immutable value types (zero I/O)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NewType

TenantId = NewType("TenantId", str)
ItemId = NewType("ItemId", str)
ItemStatus = Literal["draft", "published", "archived"]


def parse_tenant_id(raw: str) -> TenantId:
    cleaned = raw.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"Invalid tenant id: {raw!r}")
    return TenantId(cleaned)


def parse_item_id(raw: str) -> ItemId:
    cleaned = raw.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"Invalid item id: {raw!r}")
    return ItemId(cleaned)


@dataclass(frozen=True)
class ItemRecord:
    tenant_id: TenantId
    item_id: ItemId
    title: str
    status: ItemStatus = "draft"
