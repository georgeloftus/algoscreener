"""
Multi-Timeframe Momentum Signal:
Weighted composite of 1h, 24h, 7d, 30d price changes.
Longer timeframes weighted higher (trend), shorter lower (noise filter).
"""
import numpy as np
import pandas as pd

# Weights per timeframe (must sum to 1.0)
TF_WEIGHTS = {
    "1h": 0.10,
    "24h": 0.25,
    "7d": 0.35,
    "30d": 0.30,
}


def compute_mtf_momentum(coins_df: pd.DataFrame) -> pd.Series:
    """
    coins_df: CoinGecko markets DataFrame with price change % columns.
    Returns: Series indexed by symbol, 0-100 score (higher = stronger positive momentum).
    """
    col_map = {
        "1h": "price_change_percentage_1h_in_currency",
        "24h": "price_change_percentage_24h",
        "7d": "price_change_percentage_7d_in_currency",
        "30d": "price_change_percentage_30d_in_currency",
    }

    df = coins_df.copy()
    if "symbol" in df.columns:
        df = df.set_index("symbol") if df.index.name != "symbol" else df

    composite = pd.Series(0.0, index=df.index)
    total_weight = 0.0

    for tf, weight in TF_WEIGHTS.items():
        col = col_map.get(tf)
        if col and col in df.columns:
            chg = pd.to_numeric(df[col], errors="coerce")
            composite += weight * chg.fillna(0)
            total_weight += weight

    if total_weight > 0:
        composite /= total_weight

    # Convert to 0-100 percentile rank within the universe
    ranked = composite.rank(pct=True, na_option="keep") * 100
    ranked.name = "momentum_signal"
    return ranked
