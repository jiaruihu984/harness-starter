"""Store adapter: routes all file writes through `primitives/atomic_io`."""
from __future__ import annotations

import json
from pathlib import Path

from app.contracts.models import ItemRecord
from app.primitives.atomic_io import atomic_write_text


def save_item_snapshot(root: Path, record: ItemRecord) -> Path:
    dest = root / str(record.tenant_id) / f"{record.item_id}.json"
    payload = json.dumps(
        {
            "tenant_id": str(record.tenant_id),
            "item_id": str(record.item_id),
            "title": record.title,
            "status": record.status,
        },
        indent=2,
        sort_keys=True,
    )
    atomic_write_text(dest, payload + "\n")
    return dest
