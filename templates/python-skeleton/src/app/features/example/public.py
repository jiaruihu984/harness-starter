"""Public boundary for the `example` feature slice."""
from __future__ import annotations

from pathlib import Path

from app.contracts.models import ItemRecord
from app.features.example.internal.workflow import publish_and_persist


def publish_item(storage_root: Path, draft: ItemRecord) -> Path:
    return publish_and_persist(storage_root, draft)
