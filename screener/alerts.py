"""
Price Alerts — store, check, and notify when price targets are hit.

Alerts are persisted to a JSON file (default: alerts.json).
Email notifications via smtplib (optional, configured via env vars).
"""
from __future__ import annotations

import json
import logging
import os
import smtplib
import time
from dataclasses import asdict, dataclass, field
from email.mime.text import MIMEText
from pathlib import Path
from typing import Literal

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

AlertKind = Literal["above", "below"]


@dataclass
class Alert:
    symbol: str
    kind: AlertKind        # 'above' or 'below'
    target_price: float
    label: str = ""        # e.g. "Target 1", "Stop Loss"
    created_at: str = field(default_factory=lambda: pd.Timestamp.now().isoformat())
    triggered: bool = False
    triggered_at: str | None = None
    asset_type: Literal["stock", "crypto"] = "stock"


# ── Persistence ──────────────────────────────────────────────────────────────

def _path(alerts_file: str) -> Path:
    return Path(alerts_file)


def load_alerts(alerts_file: str = "alerts.json") -> list[Alert]:
    p = _path(alerts_file)
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text())
        return [Alert(**r) for r in raw]
    except Exception as exc:
        logger.warning("Failed to load alerts: %s", exc)
        return []


def save_alerts(alerts: list[Alert], alerts_file: str = "alerts.json") -> None:
    p = _path(alerts_file)
    try:
        p.write_text(json.dumps([asdict(a) for a in alerts], indent=2))
    except Exception as exc:
        logger.warning("Failed to save alerts: %s", exc)


def add_alert(
    symbol: str,
    kind: AlertKind,
    target_price: float,
    label: str = "",
    asset_type: Literal["stock", "crypto"] = "stock",
    alerts_file: str = "alerts.json",
) -> Alert:
    alerts = load_alerts(alerts_file)
    alert = Alert(
        symbol=symbol,
        kind=kind,
        target_price=target_price,
        label=label,
        asset_type=asset_type,
    )
    alerts.append(alert)
    save_alerts(alerts, alerts_file)
    return alert


def delete_alert(index: int, alerts_file: str = "alerts.json") -> None:
    alerts = load_alerts(alerts_file)
    if 0 <= index < len(alerts):
        alerts.pop(index)
        save_alerts(alerts, alerts_file)


def clear_triggered(alerts_file: str = "alerts.json") -> None:
    alerts = [a for a in load_alerts(alerts_file) if not a.triggered]
    save_alerts(alerts, alerts_file)


# ── Price Fetching ────────────────────────────────────────────────────────────

def _get_current_prices(symbols: list[str], asset_type: str) -> dict[str, float]:
    """Fetch current prices for a batch of symbols."""
    prices: dict[str, float] = {}
    if not symbols:
        return prices

    if asset_type == "crypto":
        # Use yfinance for crypto via coin-USDT tickers
        for sym in symbols:
            yf_sym = sym + "-USD" if not sym.endswith("-USD") else sym
            try:
                t = yf.Ticker(yf_sym)
                hist = t.history(period="1d")
                if not hist.empty:
                    prices[sym] = float(hist["Close"].iloc[-1])
            except Exception:
                pass
    else:
        # Batch fetch for stocks
        try:
            batch = " ".join(symbols)
            data = yf.download(batch, period="1d", progress=False, auto_adjust=True)
            if "Close" in data.columns:
                close = data["Close"]
                if isinstance(close, pd.Series):
                    for sym in symbols:
                        prices[sym] = float(close.iloc[-1])
                else:
                    for sym in symbols:
                        if sym in close.columns:
                            val = close[sym].dropna()
                            if not val.empty:
                                prices[sym] = float(val.iloc[-1])
        except Exception as exc:
            logger.warning("Price fetch failed: %s", exc)

    return prices


# ── Alert Checking ────────────────────────────────────────────────────────────

def check_alerts(alerts_file: str = "alerts.json") -> list[Alert]:
    """
    Check all untriggered alerts against current prices.
    Returns list of newly triggered Alerts.
    Updates alerts file in place.
    """
    alerts = load_alerts(alerts_file)
    active = [a for a in alerts if not a.triggered]
    if not active:
        return []

    # Group by asset type for efficient fetching
    stock_syms = list({a.symbol for a in active if a.asset_type == "stock"})
    crypto_syms = list({a.symbol for a in active if a.asset_type == "crypto"})

    prices: dict[str, float] = {}
    if stock_syms:
        prices.update(_get_current_prices(stock_syms, "stock"))
    if crypto_syms:
        prices.update(_get_current_prices(crypto_syms, "crypto"))

    triggered: list[Alert] = []
    now = pd.Timestamp.now().isoformat()

    for alert in alerts:
        if alert.triggered:
            continue
        price = prices.get(alert.symbol)
        if price is None:
            continue
        hit = (alert.kind == "above" and price >= alert.target_price) or \
              (alert.kind == "below" and price <= alert.target_price)
        if hit:
            alert.triggered = True
            alert.triggered_at = now
            triggered.append(alert)

    save_alerts(alerts, alerts_file)
    return triggered


# ── Email Notification ────────────────────────────────────────────────────────

def send_email_notification(alert: Alert) -> bool:
    """
    Send email notification for a triggered alert.
    Requires env vars: ALERT_EMAIL_FROM, ALERT_EMAIL_TO, ALERT_EMAIL_PASSWORD,
    ALERT_EMAIL_SMTP (default smtp.gmail.com), ALERT_EMAIL_PORT (default 587).
    Returns True if sent successfully.
    """
    from_addr = os.environ.get("ALERT_EMAIL_FROM")
    to_addr = os.environ.get("ALERT_EMAIL_TO")
    password = os.environ.get("ALERT_EMAIL_PASSWORD")

    if not all([from_addr, to_addr, password]):
        logger.info("Email alert not sent — ALERT_EMAIL_* env vars not set.")
        return False

    smtp_host = os.environ.get("ALERT_EMAIL_SMTP", "smtp.gmail.com")
    smtp_port = int(os.environ.get("ALERT_EMAIL_PORT", "587"))

    direction = "risen above" if alert.kind == "above" else "fallen below"
    subject = f"🔔 Price Alert: {alert.symbol} has {direction} {alert.target_price:.4f}"
    body = (
        f"Your price alert has been triggered.\n\n"
        f"Symbol: {alert.symbol}\n"
        f"Alert: {alert.label or alert.kind}\n"
        f"Target: {alert.target_price:.4f}\n"
        f"Direction: {direction}\n"
        f"Triggered at: {alert.triggered_at}\n\n"
        f"— Algo Screener"
    )

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(from_addr, password)
            server.send_message(msg)
        logger.info("Alert email sent for %s", alert.symbol)
        return True
    except Exception as exc:
        logger.warning("Failed to send alert email: %s", exc)
        return False
