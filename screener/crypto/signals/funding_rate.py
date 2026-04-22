"""
Funding Rate Signal:
- Funding rate = periodic payment between perpetual futures longs and shorts
- Positive rate: longs pay shorts → market overleveraged long → bearish/crowded
- Negative rate: shorts pay longs → market oversold → contrarian bullish
- Extreme negative funding = strong contrarian long signal
"""
import numpy as np
import pandas as pd


def compute_funding_signal(df_funding: pd.DataFrame) -> pd.Series:
    """
    df_funding: DataFrame with index=symbol, column 'lastFundingRate' (as float, e.g. 0.0001)
    Returns: Series indexed by symbol, -1 to +1 (positive = bullish/contrarian long signal)
    """
    if df_funding.empty or "lastFundingRate" not in df_funding.columns:
        return pd.Series(dtype=float)

    rates = df_funding["lastFundingRate"].copy()

    # Invert: negative funding = bullish signal (shorts are overshooting)
    signal = -rates

    # Normalise to -1 to +1 using a sigmoid-like clamp
    # Typical funding range is -0.003 to +0.003 (0.3%), extreme is ±0.01
    signal_norm = signal.clip(-0.01, 0.01) / 0.01  # now -1 to +1

    # Convert to 0-100 scale (50 = neutral, 100 = max bullish)
    signal_0_100 = (signal_norm + 1) / 2 * 100

    signal_0_100.name = "funding_signal"

    # Flag extremes
    extreme_bearish = rates > 0.003    # longs very crowded
    extreme_bullish = rates < -0.001   # shorts very crowded
    df_funding["funding_flag"] = "NEUTRAL"
    df_funding.loc[extreme_bullish, "funding_flag"] = "CROWDED_SHORT"
    df_funding.loc[extreme_bearish, "funding_flag"] = "CROWDED_LONG"

    return signal_0_100
