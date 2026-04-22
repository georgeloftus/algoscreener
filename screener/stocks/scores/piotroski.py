"""
Piotroski F-Score: 9-point financial health score.
Score 8-9 = strong, 6-7 = good, 3-5 = average, 0-2 = weak.
Reference: Piotroski (2000) — "Value Investing: The Use of Historical Financial Statement Information"
"""
import numpy as np
import pandas as pd


def compute_fscore(df: pd.DataFrame) -> pd.Series:
    """
    Compute Piotroski F-Score for each ticker.
    Returns pd.Series indexed by ticker with integer scores 0-9.
    """
    scores = pd.DataFrame(index=df.index)

    def col(name, default=np.nan):
        return df[name] if name in df.columns else pd.Series(default, index=df.index)

    ta_t = col("bs_t_Total Assets")
    ta_p = col("bs_p_Total Assets")
    avg_ta = (ta_t + ta_p) / 2

    ni_t = col("inc_t_Net Income")
    ni_p = col("inc_p_Net Income")

    cfo_t = col("cf_t_Operating Cash Flow")

    ltd_t = col("bs_t_Long Term Debt").fillna(0)
    ltd_p = col("bs_p_Long Term Debt").fillna(0)

    ca_t = col("bs_t_Total Current Assets")
    cl_t = col("bs_t_Total Current Liabilities")
    ca_p = col("bs_p_Total Current Assets")
    cl_p = col("bs_p_Total Current Liabilities")

    rev_t = col("inc_t_Total Revenue")
    rev_p = col("inc_p_Total Revenue")
    cogs_t = col("inc_t_Cost Of Revenue")
    cogs_p = col("inc_p_Cost Of Revenue")

    shares_t = col("shares_outstanding")
    shares_p = col("bs_p_Ordinary Shares Number")  # proxy for prior shares

    # --- Profitability signals (4) ---

    # F1: ROA > 0
    roa_t = ni_t / avg_ta
    scores["F1_roa_positive"] = (roa_t > 0).astype(int)

    # F2: Operating Cash Flow > 0
    scores["F2_cfo_positive"] = (cfo_t > 0).astype(int)

    # F3: Change in ROA > 0
    roa_p = ni_p / ta_p
    scores["F3_delta_roa"] = (roa_t > roa_p).astype(int)

    # F4: Accruals: CFO/TA > ROA (cash earnings > accrual-based earnings)
    scores["F4_accruals"] = (cfo_t / avg_ta > roa_t).astype(int)

    # --- Leverage / Liquidity signals (3) ---

    # F5: Long-term debt ratio decreased
    lev_t = ltd_t / ta_t
    lev_p = ltd_p / ta_p
    scores["F5_leverage_down"] = (lev_t < lev_p).astype(int)

    # F6: Current ratio increased
    cr_t = ca_t / cl_t
    cr_p = ca_p / cl_p
    scores["F6_liquidity_up"] = (cr_t > cr_p).astype(int)

    # F7: No share dilution (shares outstanding did not increase)
    # Use shares from info vs prior year balance sheet as proxy
    scores["F7_no_dilution"] = (shares_t <= shares_p * 1.02).astype(int)  # 2% tolerance

    # --- Operating efficiency signals (2) ---

    # F8: Gross margin improved
    gm_t = (rev_t - cogs_t) / rev_t
    gm_p = (rev_p - cogs_p) / rev_p
    scores["F8_gross_margin_up"] = (gm_t > gm_p).astype(int)

    # F9: Asset turnover improved (Revenue / Total Assets)
    at_t = rev_t / avg_ta
    at_p = rev_p / ta_p
    scores["F9_asset_turnover_up"] = (at_t > at_p).astype(int)

    # Replace NaN-driven comparisons with 0
    scores = scores.fillna(0).astype(int)

    f_score = scores.sum(axis=1)
    f_score.name = "f_score"
    return f_score
