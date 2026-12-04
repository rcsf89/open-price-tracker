from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from open_price_tracker.adapters import JsonFeedAdapter
from open_price_tracker.alerts import AlertEvaluator, AlertRule
from open_price_tracker.dashboard import render_dashboard_html
from open_price_tracker.storage import PriceStorage
from open_price_tracker.tracker import PriceTracker


class PriceTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = PriceStorage(":memory:")
        self.tracker = PriceTracker(self.storage)
        self.now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    def tearDown(self) -> None:
        self.storage.close()

    def test_compare_finds_cheapest_current_and_period_lowest(self) -> None:
        self.tracker.register_product("sku-1", "Mechanical Keyboard", "Peripherals")
        # Old promo 40 days ago (outside 30-day window)
        self.tracker.record_price(
            "sku-1", "StoreA", 49.99, "EUR", "https://a.example", self.now - timedelta(days=40)
        )
        # Lowest in last 30 days (10 days ago)
        self.tracker.record_price(
            "sku-1", "StoreA", 65.00, "EUR", "https://a.example", self.now - timedelta(days=10)
        )
        # Current prices
        self.tracker.record_price(
            "sku-1", "StoreA", 79.90, "EUR", "https://a.example", self.now
        )
        self.tracker.record_price(
            "sku-1", "StoreB", 72.50, "EUR", "https://b.example", self.now
        )

        report = self.tracker.compare("sku-1", days=30, now=self.now)
        self.assertIsNotNone(report.cheapest_current)
        self.assertEqual(report.cheapest_current.store, "StoreB")
        self.assertAlmostEqual(report.cheapest_current.price, 72.50)

        self.assertIsNotNone(report.lowest_in_period)
        self.assertEqual(report.lowest_in_period.store, "StoreA")
        self.assertAlmostEqual(report.lowest_in_period.price, 65.00)

    def test_negative_price_raises(self) -> None:
        self.tracker.register_product("sku-2", "Mouse")
        with self.assertRaises(ValueError):
            self.tracker.record_price("sku-2", "StoreA", -5.0)

    def test_json_feed_adapter_sync(self) -> None:
        self.tracker.register_product("sku-3", "USB-C Hub")
        with tempfile.TemporaryDirectory() as tmp:
            feed = Path(tmp) / "feed.json"
            feed.write_text(
                json.dumps(
                    [
                        {
                            "sku": "sku-3",
                            "price": 24.99,
                            "currency": "EUR",
                            "url": "https://feed.example/hub",
                            "recorded_at": self.now.isoformat(),
                        }
                    ]
                ),
                encoding="utf-8",
            )
            adapter = JsonFeedAdapter("FeedStore", feed)
            synced = self.tracker.sync_adapter(adapter)
            self.assertEqual(synced, 1)

        report = self.tracker.compare("sku-3", days=7, now=self.now)
        self.assertEqual(len(report.latest_by_store), 1)
        self.assertEqual(report.latest_by_store[0].store, "FeedStore")

    def test_alert_evaluator_triggers_target_and_drop(self) -> None:
        self.tracker.register_product("sku-4", "4K Monitor")
        self.tracker.record_price(
            "sku-4", "StoreA", 400.00, "EUR", "https://a.example", self.now - timedelta(days=5)
        )
        self.tracker.record_price(
            "sku-4", "StoreB", 300.00, "EUR", "https://b.example", self.now
        )
        report = self.tracker.compare("sku-4", days=30, now=self.now)
        history = self.storage.get_price_history("sku-4", days=30, now=self.now)
        alerts = AlertEvaluator().evaluate(
            report,
            AlertRule(sku="sku-4", target_price=320.00, min_drop_percent=20.0),
            previous_records=history,
        )
        self.assertEqual(len(alerts), 2)
        self.assertTrue(any("reached target" in a.reason for a in alerts))
        self.assertTrue(any("dropped 25.0%" in a.reason for a in alerts))

    def test_dashboard_renders_html_and_svg_chart(self) -> None:
        self.tracker.register_product("sku-5", "Gaming Laptop")
        self.tracker.record_price(
            "sku-5", "ShopOne", 1199.00, "EUR", "https://one.example", self.now - timedelta(days=3)
        )
        self.tracker.record_price(
            "sku-5", "ShopTwo", 1099.00, "EUR", "https://two.example", self.now
        )
        page = render_dashboard_html(self.tracker, days=30)
        self.assertIn("Gaming Laptop", page)
        self.assertIn("ShopTwo", page)
        self.assertIn("Cheapest", page)
        self.assertIn("<svg", page)


if __name__ == "__main__":
    unittest.main()
