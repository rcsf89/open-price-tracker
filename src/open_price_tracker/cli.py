from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from .storage import PriceStorage
from .tracker import PriceTracker


def _print_report(tracker: PriceTracker, sku: str, days: int) -> None:
    report = tracker.compare(sku, days=days)
    print(f"\nProduct: {report.product.name} ({report.product.sku})")
    print("-" * 56)
    if not report.latest_by_store:
        print("No price records found.")
        return

    print("Current prices by store (cheapest first):")
    for rec in report.latest_by_store:
        print(
            f"  - {rec.store:<16} {rec.price:>8.2f} {rec.currency}  "
            f"[{rec.recorded_at.date().isoformat()}] {rec.url}"
        )

    if report.cheapest_current:
        c = report.cheapest_current
        print(
            f"\nBest current price: {c.price:.2f} {c.currency} at {c.store}"
        )
    if report.lowest_in_period:
        low = report.lowest_in_period
        print(
            f"Lowest in last {report.days} days: {low.price:.2f} {low.currency} "
            f"at {low.store} on {low.recorded_at.date().isoformat()}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="open-price-tracker",
        description="Compare product prices across online stores and track recent lows.",
    )
    parser.add_argument(
        "--db", default="prices.db", help="Path to SQLite database file (default: prices.db)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add-product", help="Register a product to track")
    p_add.add_argument("--sku", required=True)
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--category", default="")

    p_rec = sub.add_parser("record-price", help="Record a store price snapshot")
    p_rec.add_argument("--sku", required=True)
    p_rec.add_argument("--store", required=True)
    p_rec.add_argument("--price", type=float, required=True)
    p_rec.add_argument("--currency", default="EUR")
    p_rec.add_argument("--url", default="")

    p_cmp = sub.add_parser("compare", help="Compare current prices and recent lows")
    p_cmp.add_argument("--sku", required=True)
    p_cmp.add_argument("--days", type=int, default=30)

    sub.add_parser("demo", help="Run an in-memory demonstration")

    args = parser.parse_args(argv)

    if args.command == "demo":
        storage = PriceStorage(":memory:")
        tracker = PriceTracker(storage)
        now = datetime.now(timezone.utc)
        tracker.register_product("sony-wh1000xm5", "Sony WH-1000XM5", "Audio")
        tracker.record_price(
            "sony-wh1000xm5", "TechStore", 319.00, "EUR", "https://example.com/tech", now - timedelta(days=12)
        )
        tracker.record_price(
            "sony-wh1000xm5", "MegaShop", 269.90, "EUR", "https://example.com/mega", now - timedelta(days=5)
        )
        tracker.record_price(
            "sony-wh1000xm5", "TechStore", 289.00, "EUR", "https://example.com/tech", now - timedelta(days=1)
        )
        tracker.record_price(
            "sony-wh1000xm5", "MegaShop", 295.00, "EUR", "https://example.com/mega", now
        )
        tracker.record_price(
            "sony-wh1000xm5", "ElectroHub", 279.50, "EUR", "https://example.com/hub", now
        )
        _print_report(tracker, "sony-wh1000xm5", days=30)
        storage.close()
        return 0

    storage = PriceStorage(args.db)
    tracker = PriceTracker(storage)
    try:
        if args.command == "add-product":
            product = tracker.register_product(args.sku, args.name, args.category)
            print(f"Registered product: {product.name} ({product.sku})")
        elif args.command == "record-price":
            rec = tracker.record_price(
                args.sku, args.store, args.price, args.currency, args.url
            )
            print(
                f"Recorded {rec.price:.2f} {rec.currency} for {rec.sku} at {rec.store}"
            )
        elif args.command == "compare":
            _print_report(tracker, args.sku, args.days)
    finally:
        storage.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
