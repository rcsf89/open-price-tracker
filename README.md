# Open Price Tracker

An open-source price comparison and price history tracker for products across online stores. Discover where a product is currently cheapest and inspect its lowest prices over the last N days.

## Features

- **Cross-store price comparison:** Track the same product across multiple online stores and immediately identify the lowest current price.
- **Historical price tracking:** Store timestamped price snapshots in SQLite and query the lowest price recorded in the last 7, 30, or N days.
- **Extensible store adapters:** Clean `StoreAdapter` interface for integrating store APIs, public JSON price feeds, or custom connectors.
- **Zero-dependency core:** Built with Python 3.12 standard library (`sqlite3`, `dataclasses`, `argparse`).

## Quick Start

```bash
# Run with an interactive demo dataset
PYTHONPATH=src python -m open_price_tracker.cli demo

# Add a product
PYTHONPATH=src python -m open_price_tracker.cli add-product --sku "sony-wh1000xm5" --name "Sony WH-1000XM5"

# Record prices from different stores
PYTHONPATH=src python -m open_price_tracker.cli record-price --sku "sony-wh1000xm5" --store "StoreA" --price 299.99 --currency EUR --url "https://example.com/a"
PYTHONPATH=src python -m open_price_tracker.cli record-price --sku "sony-wh1000xm5" --store "StoreB" --price 279.50 --currency EUR --url "https://example.com/b"

# Compare current prices and lowest price over the last 30 days
PYTHONPATH=src python -m open_price_tracker.cli compare --sku "sony-wh1000xm5" --days 30
```

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Roadmap

- [ ] Official adapters for public e-commerce APIs and product feeds
- [ ] Scheduled background price checks and price-drop alerts (email / webhook)
- [ ] Web dashboard with interactive price history charts
- [ ] Multi-currency normalization

## License

MIT License — see [LICENSE](LICENSE) for details.
