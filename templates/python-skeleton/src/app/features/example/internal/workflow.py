"""Private implementation for the `example` vertical slice.

External features MUST NOT import this module; call `features/example/public.py`.
"""
from __future__ import annotations

from pathlib import Path

from app.contracts.models import ItemRecord
from app.domain.policy import transition_item
from app.store.record_store import save_item_snapshot


def publish_and_persist(root: Path, draft: ItemRecord) -> Path:
    published = transition_item(draft, "published")
    return save_item_snapshot(root, published)
