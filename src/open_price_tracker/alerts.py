from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from datetime import datetime

from .models import ComparisonReport, PriceRecord


@dataclass(frozen=True)
class AlertRule:
    sku: str
    target_price: float | None = None
    min_drop_percent: float | None = None


@dataclass(frozen=True)
class PriceAlert:
    sku: str
    product_name: str
    store: str
    current_price: float
    currency: str
    reason: str
    url: str
    triggered_at: datetime


class AlertEvaluator:
    """Evaluates price-drop and target-price alert rules against comparison reports."""

    def evaluate(
        self,
        report: ComparisonReport,
        rule: AlertRule,
        previous_records: list[PriceRecord] | None = None,
    ) -> list[PriceAlert]:
        alerts: list[PriceAlert] = []
        current = report.cheapest_current
        if current is None:
            return alerts

        if rule.target_price is not None and current.price <= rule.target_price:
            alerts.append(
                PriceAlert(
                    sku=report.product.sku,
                    product_name=report.product.name,
                    store=current.store,
                    current_price=current.price,
                    currency=current.currency,
                    reason=(
                        f"Price {current.price:.2f} {current.currency} reached target "
                        f"<= {rule.target_price:.2f} {current.currency}"
                    ),
                    url=current.url,
                    triggered_at=current.recorded_at,
                )
            )

        if rule.min_drop_percent is not None and previous_records:
            highest_recent = max(r.price for r in previous_records)
            if highest_recent > 0:
                drop_pct = ((highest_recent - current.price) / highest_recent) * 100.0
                if drop_pct >= rule.min_drop_percent:
                    alerts.append(
                        PriceAlert(
                            sku=report.product.sku,
                            product_name=report.product.name,
                            store=current.store,
                            current_price=current.price,
                            currency=current.currency,
                            reason=(
                                f"Price dropped {drop_pct:.1f}% from recent high "
                                f"{highest_recent:.2f} {current.currency}"
                            ),
                            url=current.url,
                            triggered_at=current.recorded_at,
                        )
                    )

        return alerts


class WebhookNotifier:
    """Sends triggered price alerts as JSON payloads to a webhook URL."""

    def __init__(self, webhook_url: str, timeout: float = 10.0) -> None:
        self.webhook_url = webhook_url
        self.timeout = timeout

    def send(self, alert: PriceAlert) -> int:
        payload = json.dumps(
            {
                "sku": alert.sku,
                "product_name": alert.product_name,
                "store": alert.store,
                "current_price": alert.current_price,
                "currency": alert.currency,
                "reason": alert.reason,
                "url": alert.url,
                "triggered_at": alert.triggered_at.isoformat(),
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return int(resp.status)
