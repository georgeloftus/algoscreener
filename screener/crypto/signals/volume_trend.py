"""
Volume Trend Signal:
Detects whether volume is expanding relative to its recent average,
and whether that volume aligns with the price direction (confirmation vs divergence).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_volume_trend(
    coins_df: pd.DataFrame,
    klines: dict[str, pd.DataFrame] | None = None,
) -> pd.Series:
    """
    Primary method: uses CoinGecko 24h volume vs market cap ratio (volume turnover).
    Optional: if klines dict {symbol: ohlcv_df} is provided, computes volume vs 20-period average.

    coins_df: CoinGecko markets DataFrame (must have 'total_volume' and 'market_cap').
    klines: optional dict of symbol -> daily klines DataFrame from Binance.
    Returns: Series indexed by symbol, 0-100 (higher = stronger/expanding volume).
    """
    df = coins_df.copy()
    if "symbol" in df.columns:
        df = df.set_index("symbol") if df.index.name != "symbol" else df

    scores = pd.Series(50.0, index=df.index)

    # Volume turnover: 24h volume / market cap
    # High turnover = active trading relative to size
    if "total_volume" in df.columns and "market_cap" in df.columns:
        vol = pd.to_numeric(df["total_volume"], errors="coerce")
        mc = pd.to_numeric(df["market_cap"], errors="coerce")
        turnover = (vol / mc).replace([np.inf, -np.inf], np.nan)
        # Rank as percentile — high turnover is interesting
        scores = turnover.rank(pct=True, na_option="keep") * 100

    # Enhance with klines if available
    if klines:
        klines_scores = {}
        for symbol, kline_df in klines.items():
            if kline_df.empty or len(kline_df) < 25:
                continue
            vol_series = kline_df["volume"].dropna()
            if len(vol_series) < 5:
                continue
            avg_vol = vol_series.iloc[-21:-1].mean()  # 20-day average excluding today
            current_vol = vol_series.iloc[-1]
            if avg_vol > 0:
                vol_ratio = current_vol / avg_vol
                # Score: 100 = volume 2x+ average, 50 = at average, 0 = very low
                klines_scores[symbol] = min(100.0, vol_ratio * 50)

        if klines_scores:
            klines_series = pd.Series(klines_scores)
            common = scores.index.intersection(klines_series.index)
            # Blend: 50% turnover rank, 50% volume ratio score
            scores.loc[common] = (scores.loc[common] + klines_series.loc[common]) / 2

    scores.name = "volume_signal"
    return scores
