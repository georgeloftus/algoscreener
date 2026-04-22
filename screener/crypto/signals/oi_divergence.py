"""
Open Interest Divergence Signal:

OI rising + price rising   → genuine momentum, longs entering  → BULLISH continuation
OI falling + price rising  → short squeeze / weak move         → NEUTRAL/FADING
OI rising + price falling  → new shorts entering               → BEARISH
OI falling + price falling → capitulation / longs exiting      → POTENTIAL REVERSAL (bullish)

For a long screener, we score highest:
1. OI down + price down (capitulation reversal candidate)
2. OI up + price up   (genuine trend strength)
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_oi_divergence(
    oi_histories: dict[str, pd.DataFrame],
    price_changes_24h: pd.Series,
) -> pd.Series:
    """
    oi_histories: dict of symbol -> OI history DataFrame (from binance_client)
    price_changes_24h: Series indexed by symbol, 24h price change as %
    Returns: Series indexed by symbol, 0-100 score (higher = more interesting long setup)
    """
    scores = {}

    for symbol, oi_df in oi_histories.items():
        if oi_df.empty or len(oi_df) < 2:
            scores[symbol] = 50.0  # neutral if no data
            continue

        oi_vals = oi_df["sumOpenInterest"].dropna()
        if len(oi_vals) < 2:
            scores[symbol] = 50.0
            continue

        # 24h OI change
        oi_change_pct = (oi_vals.iloc[-1] / oi_vals.iloc[0] - 1) * 100

        price_chg = price_changes_24h.get(symbol, 0.0) or 0.0

        # Classify regime
        oi_up = oi_change_pct > 1.0
        oi_down = oi_change_pct < -1.0
        price_up = price_chg > 0.5
        price_down = price_chg < -0.5

        if oi_down and price_down:
            # Capitulation: potential reversal → high long score
            score = 80.0 + min(20.0, abs(price_chg) * 0.5)
        elif oi_up and price_up:
            # Genuine trend strength → good long score
            score = 65.0 + min(15.0, oi_change_pct * 0.5)
        elif oi_up and price_down:
            # New shorts entering → bearish → low score
            score = 20.0
        elif oi_down and price_up:
            # Short squeeze / weak pump → neutral
            score = 40.0
        else:
            score = 50.0

        scores[symbol] = min(100.0, max(0.0, score))

    result = pd.Series(scores)
    result.name = "oi_signal"
    return result
