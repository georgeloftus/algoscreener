"""
12-1 Month Price Momentum:
Return from 12 months ago to 1 month ago, skipping the most recent month
to avoid short-term reversal noise.
"""
import numpy as np
import pandas as pd


def compute_momentum(prices: pd.DataFrame) -> pd.Series:
    """
    prices: DataFrame with DatetimeIndex rows and ticker columns (adjusted close).
    Returns: pd.Series indexed by ticker with momentum (%) and percentile rank.
    """
    if prices.empty:
        return pd.Series(dtype=float)

    # Extract Close prices if MultiIndex columns
    if isinstance(prices.columns, pd.MultiIndex):
        try:
            close = prices["Close"]
        except KeyError:
            close = prices.xs("Close", axis=1, level=0) if "Close" in prices.columns.get_level_values(0) else prices
    else:
        close = prices

    if close.empty:
        return pd.Series(dtype=float)

    close = close.sort_index()

    # We need at least ~252 trading days of data (13 months)
    # Price at T-12 months: index ~-252
    # Price at T-1 month:   index ~-21
    n = len(close)
    if n < 50:
        return pd.Series(np.nan, index=close.columns)

    idx_12m = max(0, n - 252)
    idx_1m = max(0, n - 21)

    if idx_12m >= idx_1m:
        return pd.Series(np.nan, index=close.columns)

    price_12m = close.iloc[idx_12m]
    price_1m = close.iloc[idx_1m]

    mom = (price_1m / price_12m - 1) * 100  # as percentage
    mom.name = "momentum_pct"
    return mom
