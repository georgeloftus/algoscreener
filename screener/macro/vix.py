"""
VIX Macro Filter — fetches current VIX and returns a position-size multiplier.

Multipliers (configurable in Config):
  VIX < 25   → 1.00  (full size)
  VIX 25-35  → 0.70  (reduce 30%)
  VIX > 35   → 0.50  (reduce 50%)
"""
from __future__ import annotations

import logging

import yfinance as yf

logger = logging.getLogger(__name__)

_VIX_SYMBOL = "^VIX"


def fetch_vix() -> float | None:
    """
    Returns current VIX level as a float, or None if unavailable.
    """
    try:
        ticker = yf.Ticker(_VIX_SYMBOL)
        hist = ticker.history(period="2d")
        if hist.empty:
            return None
        return float(hist["Close"].iloc[-1])
    except Exception as exc:
        logger.warning("VIX fetch failed: %s", exc)
        return None


def get_position_multiplier(
    vix: float | None,
    high_threshold: float = 25.0,
    extreme_threshold: float = 35.0,
    high_multiplier: float = 0.70,
    extreme_multiplier: float = 0.50,
) -> float:
    """
    Returns a multiplier (0-1) to scale down position sizes when VIX is elevated.
    """
    if vix is None:
        return 1.0
    if vix >= extreme_threshold:
        return extreme_multiplier
    if vix >= high_threshold:
        return high_multiplier
    return 1.0


def vix_label(vix: float | None) -> tuple[str, str]:
    """
    Returns (label, colour) for UI display.
    colour is a Streamlit-compatible colour name / hex.
    """
    if vix is None:
        return "VIX: N/A", "gray"
    if vix >= 35:
        return f"VIX: {vix:.1f}  ⚠️  EXTREME FEAR", "#e74c3c"
    if vix >= 25:
        return f"VIX: {vix:.1f}  ⚠️  HIGH VOLATILITY", "#e67e22"
    if vix >= 18:
        return f"VIX: {vix:.1f}  🟡  ELEVATED", "#f1c40f"
    return f"VIX: {vix:.1f}  🟢  NORMAL", "#2ecc71"
