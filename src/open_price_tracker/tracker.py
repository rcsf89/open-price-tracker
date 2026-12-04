from __future__ import annotations

from datetime import datetime, timezone

from .adapters import StoreAdapter
from .models import ComparisonReport, PriceRecord, Product
from .storage import PriceStorage


class PriceTracker:
    """High-level service to register products, ingest prices, and compare offers."""

    def __init__(self, storage: PriceStorage) -> None:
        self.storage = storage

    def register_product(self, sku: str, name: str, category: str = "") -> Product:
        product = Product(sku=sku, name=name, category=category)
        self.storage.upsert_product(product)
        return product

    def record_price(
        self,
        sku: str,
        store: str,
        price: float,
        currency: str = "EUR",
        url: str = "",
        recorded_at: datetime | None = None,
    ) -> PriceRecord:
        if price < 0:
            raise ValueError("Price must be non-negative")
        if self.storage.get_product(sku) is None:
            raise KeyError(f"Unknown product SKU: {sku}")
        record = PriceRecord(
            sku=sku,
            store=store,
            price=price,
            currency=currency,
            url=url,
            recorded_at=(recorded_at or datetime.now(timezone.utc)).astimezone(
                timezone.utc
            ),
        )
        self.storage.add_price_record(record)
        return record

    def sync_adapter(self, adapter: StoreAdapter) -> int:
        count = 0
        for record in adapter.fetch_prices():
            if self.storage.get_product(record.sku) is not None:
                self.storage.add_price_record(record)
                count += 1
        return count

    def compare(
        self, sku: str, days: int = 30, now: datetime | None = None
    ) -> ComparisonReport:
        product = self.storage.get_product(sku)
        if product is None:
            raise KeyError(f"Unknown product SKU: {sku}")
        latest = self.storage.get_latest_prices_by_store(sku)
        cheapest_current = latest[0] if latest else None
        lowest_in_period = self.storage.get_lowest_price_in_days(
            sku, days=days, now=now
        )
        return ComparisonReport(
            product=product,
            latest_by_store=latest,
            cheapest_current=cheapest_current,
            lowest_in_period=lowest_in_period,
            days=days,
        )
