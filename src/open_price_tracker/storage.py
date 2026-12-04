from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import PriceRecord, Product


class PriceStorage:
    """SQLite-backed storage for products and historical store price snapshots."""

    def __init__(self, db_path: str | Path = "prices.db") -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                sku TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS price_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL,
                store TEXT NOT NULL,
                price REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'EUR',
                url TEXT NOT NULL DEFAULT '',
                recorded_at TEXT NOT NULL,
                FOREIGN KEY (sku) REFERENCES products(sku)
            );

            CREATE INDEX IF NOT EXISTS idx_price_records_sku_date
                ON price_records (sku, recorded_at);
            """
        )
        self._conn.commit()

    def upsert_product(self, product: Product) -> None:
        self._conn.execute(
            """
            INSERT INTO products (sku, name, category)
            VALUES (?, ?, ?)
            ON CONFLICT(sku) DO UPDATE SET
                name = excluded.name,
                category = excluded.category
            """,
            (product.sku, product.name, product.category),
        )
        self._conn.commit()

    def get_product(self, sku: str) -> Product | None:
        row = self._conn.execute(
            "SELECT sku, name, category FROM products WHERE sku = ?", (sku,)
        ).fetchone()
        if row is None:
            return None
        return Product(sku=row["sku"], name=row["name"], category=row["category"])

    def list_products(self) -> list[Product]:
        rows = self._conn.execute(
            "SELECT sku, name, category FROM products ORDER BY name ASC"
        ).fetchall()
        return [
            Product(sku=r["sku"], name=r["name"], category=r["category"]) for r in rows
        ]

    def add_price_record(self, record: PriceRecord) -> None:
        ts = record.recorded_at.astimezone(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT INTO price_records (sku, store, price, currency, url, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (record.sku, record.store, record.price, record.currency, record.url, ts),
        )
        self._conn.commit()

    def get_latest_prices_by_store(self, sku: str) -> list[PriceRecord]:
        rows = self._conn.execute(
            """
            SELECT p.sku, p.store, p.price, p.currency, p.url, p.recorded_at
            FROM price_records p
            INNER JOIN (
                SELECT store, MAX(recorded_at) AS max_ts
                FROM price_records
                WHERE sku = ?
                GROUP BY store
            ) latest
                ON p.store = latest.store AND p.recorded_at = latest.max_ts
            WHERE p.sku = ?
            ORDER BY p.price ASC
            """,
            (sku, sku),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_price_history(
        self, sku: str, days: int = 30, now: datetime | None = None
    ) -> list[PriceRecord]:
        ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        cutoff = (ref_now - timedelta(days=days)).isoformat()
        rows = self._conn.execute(
            """
            SELECT sku, store, price, currency, url, recorded_at
            FROM price_records
            WHERE sku = ? AND recorded_at >= ?
            ORDER BY recorded_at ASC
            """,
            (sku, cutoff),
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_lowest_price_in_days(
        self, sku: str, days: int = 30, now: datetime | None = None
    ) -> PriceRecord | None:
        ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        cutoff = (ref_now - timedelta(days=days)).isoformat()
        row = self._conn.execute(
            """
            SELECT sku, store, price, currency, url, recorded_at
            FROM price_records
            WHERE sku = ? AND recorded_at >= ?
            ORDER BY price ASC, recorded_at DESC
            LIMIT 1
            """,
            (sku, cutoff),
        ).fetchone()
        return self._row_to_record(row) if row is not None else None

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> PriceRecord:
        return PriceRecord(
            sku=row["sku"],
            store=row["store"],
            price=float(row["price"]),
            currency=row["currency"],
            url=row["url"],
            recorded_at=datetime.fromisoformat(row["recorded_at"]),
        )

    def close(self) -> None:
        self._conn.close()
