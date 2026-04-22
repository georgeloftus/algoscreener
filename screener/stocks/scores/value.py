"""
Composite Value Score: ranks stocks on 4 valuation metrics simultaneously.
Lower multiples = better value. Final score is the average percentile rank (0-100).
Metrics: EV/EBIT, P/FCF, P/B, P/S
"""
import numpy as np
import pandas as pd


def compute_composite_value(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a DataFrame with individual metric columns and a composite value_score.
    All scores are 0-100 where higher = cheaper relative to universe peers.
    """
    result = pd.DataFrame(index=df.index)

    mc = df.get("market_cap", pd.Series(np.nan, index=df.index))
    ev = df.get("enterprise_value", pd.Series(np.nan, index=df.index))
    bv = df.get("book_value", pd.Series(np.nan, index=df.index))
    price = df.get("price", pd.Series(np.nan, index=df.index))
    shares = df.get("shares_outstanding", pd.Series(np.nan, index=df.index))
    revenue = df.get("inc_t_Total Revenue", pd.Series(np.nan, index=df.index))
    ebit = df.get("inc_t_Operating Income", pd.Series(np.nan, index=df.index))
    fcf = df.get("cf_t_Free Cash Flow", pd.Series(np.nan, index=df.index))

    # Compute raw ratios
    result["ev_ebit"] = ev / ebit
    result["p_fcf"] = mc / fcf
    result["p_b"] = price / bv
    result["p_s"] = mc / revenue

    # Only use positive values (negative multiples are meaningless for ranking)
    metrics = ["ev_ebit", "p_fcf", "p_b", "p_s"]
    rank_cols = []
    for metric in metrics:
        col = result[metric].copy()
        col[col <= 0] = np.nan  # mask negative / zero values
        # Lower ratio = higher rank (inverse rank)
        ranked = col.rank(ascending=True, pct=True, na_option="keep") * 100
        result[f"{metric}_pct"] = ranked
        rank_cols.append(f"{metric}_pct")

    # Composite: average of available percentile ranks per stock
    result["value_score"] = result[rank_cols].mean(axis=1, skipna=True)

    return result
