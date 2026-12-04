from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    category: str = ""


@dataclass(frozen=True)
class PriceRecord:
    sku: str
    store: str
    price: float
    currency: str
    url: str
    recorded_at: datetime


@dataclass(frozen=True)
class ComparisonReport:
    product: Product
    latest_by_store: list[PriceRecord]
    cheapest_current: PriceRecord | None
    lowest_in_period: PriceRecord | None
    days: int
