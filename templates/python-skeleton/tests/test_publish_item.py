from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.contracts.models import ItemRecord, parse_item_id, parse_tenant_id
from app.domain.policy import transition_item
from app.entrypoints.cli import handle_publish_request


def test_publish_request_persists_published_item(tmp_path: Path) -> None:
    saved = handle_publish_request(tmp_path, " acme ", "item-1", " Hello ")

    assert saved == tmp_path / "acme" / "item-1.json"
    assert json.loads(saved.read_text(encoding="utf-8")) == {
        "tenant_id": "acme",
        "item_id": "item-1",
        "title": "Hello",
        "status": "published",
    }


def test_path_traversal_ids_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Invalid tenant id"):
        handle_publish_request(tmp_path, "../evil", "item-1", "Hello")
    assert list(tmp_path.iterdir()) == []


def test_archived_item_cannot_be_published() -> None:
    archived = ItemRecord(parse_tenant_id("acme"), parse_item_id("item-1"), "Hello", "archived")
    with pytest.raises(ValueError, match="Illegal transition"):
        transition_item(archived, "published")
