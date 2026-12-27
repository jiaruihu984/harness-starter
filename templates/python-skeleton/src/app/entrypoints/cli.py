"""Thin boundary entrypoint: parses untrusted input once into typed contracts."""
from __future__ import annotations

from pathlib import Path

from app.contracts.models import ItemRecord, parse_item_id, parse_tenant_id
from app.features.example.public import publish_item


def handle_publish_request(storage_root: Path, raw_tenant: str, raw_item: str, title: str) -> Path:
    record = ItemRecord(
        tenant_id=parse_tenant_id(raw_tenant),
        item_id=parse_item_id(raw_item),
        title=title.strip(),
    )
    return publish_item(storage_root, record)
