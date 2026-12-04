from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .models import PriceRecord
from .tracker import PriceTracker


def _build_svg_chart(history: list[PriceRecord], width: int = 560, height: int = 160) -> str:
    if len(history) < 2:
        return '<p class="muted">Not enough historical points to render chart yet.</p>'

    prices = [p.price for p in history]
    min_p = min(prices)
    max_p = max(prices)
    span = (max_p - min_p) or 1.0
    pad_x = 36
    pad_y = 20
    plot_w = width - 2 * pad_x
    plot_h = height - 2 * pad_y

    coords: list[tuple[float, float]] = []
    for idx, rec in enumerate(history):
        x = pad_x + (idx / (len(history) - 1)) * plot_w
        y = pad_y + plot_h - ((rec.price - min_p) / span) * plot_h
        coords.append((x, y))

    points_attr = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    circles = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#2563eb">'
        f"<title>{html.escape(rec.store)}: {rec.price:.2f} {html.escape(rec.currency)} "
        f"({rec.recorded_at.date().isoformat()})</title></circle>"
        for (x, y), rec in zip(coords, history)
    )

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px">'
        f'<text x="8" y="{pad_y + 4}" font-size="11" fill="#64748b">{max_p:.2f}</text>'
        f'<text x="8" y="{height - pad_y + 4}" font-size="11" fill="#64748b">{min_p:.2f}</text>'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2.5" points="{points_attr}" />'
        f"{circles}</svg>"
    )


def render_dashboard_html(tracker: PriceTracker, days: int = 30) -> str:
    """Render a standalone HTML dashboard comparing all tracked products."""
    products = tracker.storage.list_products()
    cards: list[str] = []

    for product in products:
        report = tracker.compare(product.sku, days=days)
        history = tracker.storage.get_price_history(product.sku, days=days)
        rows_html = []
        for idx, rec in enumerate(report.latest_by_store):
            badge = ' <span class="badge">Cheapest</span>' if idx == 0 else ""
            link = (
                f'<a href="{html.escape(rec.url)}" target="_blank" rel="noopener">Visit</a>'
                if rec.url
                else "-"
            )
            rows_html.append(
                f"<tr><td>{html.escape(rec.store)}{badge}</td>"
                f"<td><strong>{rec.price:.2f} {html.escape(rec.currency)}</strong></td>"
                f"<td>{rec.recorded_at.date().isoformat()}</td>"
                f"<td>{link}</td></tr>"
            )

        low_text = "No historical data"
        if report.lowest_in_period:
            low = report.lowest_in_period
            low_text = (
                f"{low.price:.2f} {html.escape(low.currency)} at "
                f"{html.escape(low.store)} ({low.recorded_at.date().isoformat()})"
            )

        cards.append(
            f'<section class="card">'
            f"<h2>{html.escape(product.name)} <small>({html.escape(product.sku)})</small></h2>"
            f'<p class="low">Lowest in last {days} days: <strong>{low_text}</strong></p>'
            f"<table><thead><tr><th>Store</th><th>Current Price</th><th>Updated</th><th>Link</th></tr></thead>"
            f"<tbody>{''.join(rows_html) or '<tr><td colspan=4>No offers recorded</td></tr>'}</tbody></table>"
            f'<div class="chart">{_build_svg_chart(history)}</div>'
            f"</section>"
        )

    body = "".join(cards) if cards else '<p class="muted">No products tracked yet.</p>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Open Price Tracker — Dashboard</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f1f5f9; color: #0f172a; }}
    header {{ background: #0f172a; color: #fff; padding: 1.25rem 2rem; }}
    header h1 {{ margin: 0; font-size: 1.4rem; }}
    header p {{ margin: .25rem 0 0; color: #cbd5e1; font-size: .95rem; }}
    main {{ max-width: 960px; margin: 1.5rem auto; padding: 0 1rem; display: grid; gap: 1.25rem; }}
    .card {{ background: #fff; border-radius: 12px; padding: 1.25rem; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
    .card h2 {{ margin: 0 0 .5rem; font-size: 1.2rem; }}
    .card h2 small {{ color: #64748b; font-weight: 400; font-size: .85rem; }}
    .low {{ margin: 0 0 1rem; color: #047857; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 1rem; }}
    th, td {{ text-align: left; padding: .5rem .6rem; border-bottom: 1px solid #e2e8f0; }}
    .badge {{ background: #dcfce7; color: #166534; font-size: .75rem; padding: .15rem .45rem; border-radius: 999px; margin-left: .4rem; }}
    .muted {{ color: #64748b; }}
  </style>
</head>
<body>
  <header>
    <h1>Open Price Tracker</h1>
    <p>Real-time store price comparison &amp; {days}-day historical lows</p>
  </header>
  <main>{body}</main>
</body>
</html>"""


def serve_dashboard(tracker: PriceTracker, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start a local HTTP server rendering the Open Price Tracker web dashboard."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            try:
                days = max(1, int(params.get("days", ["30"])[0]))
            except ValueError:
                days = 30
            content = render_dashboard_html(tracker, days=days).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = HTTPServer((host, port), Handler)
    print(f"Open Price Tracker dashboard running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
