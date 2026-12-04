from __future__ import annotations

import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path

from .models import PriceRecord


class StoreAdapter(ABC):
    """Base interface for fetching price records from an online store."""

    @property
    @abstractmethod
    def store_name(self) -> str:
        """Human-readable identifier of the store."""

    @abstractmethod
    def fetch_prices(self) -> list[PriceRecord]:
        """Return current price snapshots for tracked products."""


class JsonFeedAdapter(StoreAdapter):
    """Reads product prices from a local JSON feed file."""

    def __init__(self, store: str, feed_path: str | Path) -> None:
        self._store = store
        self._feed_path = Path(feed_path)

    @property
    def store_name(self) -> str:
        return self._store

    def fetch_prices(self) -> list[PriceRecord]:
        data = json.loads(self._feed_path.read_text(encoding="utf-8"))
        now = datetime.now(timezone.utc)
        records: list[PriceRecord] = []
        for item in data:
            ts_raw = item.get("recorded_at")
            recorded_at = datetime.fromisoformat(ts_raw) if ts_raw else now
            records.append(
                PriceRecord(
                    sku=str(item["sku"]),
                    store=self._store,
                    price=float(item["price"]),
                    currency=str(item.get("currency", "EUR")),
                    url=str(item.get("url", "")),
                    recorded_at=recorded_at,
                )
            )
        return records
