"""
Beneish M-Score: detects potential earnings manipulation.
Score > -1.78 flags a potential manipulator.
Reference: Beneish (1999) — "The Detection of Earnings Manipulation"
"""
import numpy as np
import pandas as pd


def _col(df: pd.DataFrame, base: str, period: str) -> pd.Series:
    """Helper to select a prefixed column, returning NaN series if missing."""
    col = f"{period}_{base}"
    return df[col] if col in df.columns else pd.Series(np.nan, index=df.index)


def compute_mscore(df: pd.DataFrame) -> pd.Series:
    """
    Compute Beneish M-Score for each ticker in df.
    df must contain prefixed columns as produced by data_loader.load_fundamentals().
    Returns a pd.Series indexed by ticker. Higher (less negative) = more suspicious.
    """
    inc = lambda field: _col(df, f"inc_t_{field}", "")
    inc_p = lambda field: _col(df, f"inc_p_{field}", "")
    bs = lambda field: _col(df, f"bs_t_{field}", "")
    bs_p = lambda field: _col(df, f"bs_p_{field}", "")
    cf = lambda field: _col(df, f"cf_t_{field}", "")

    # Raw fields — current year
    rev_t = df.get("inc_t_Total Revenue", pd.Series(np.nan, index=df.index))
    cogs_t = df.get("inc_t_Cost Of Revenue", pd.Series(np.nan, index=df.index))
    ni_t = df.get("inc_t_Net Income", pd.Series(np.nan, index=df.index))
    sga_t = df.get("inc_t_Selling General Administrative", pd.Series(np.nan, index=df.index))
    dep_t = df.get("cf_t_Depreciation And Amortization", pd.Series(np.nan, index=df.index))
    cfo_t = df.get("cf_t_Operating Cash Flow", pd.Series(np.nan, index=df.index))

    rec_t = df.get("bs_t_Net Receivables", pd.Series(np.nan, index=df.index))
    ta_t = df.get("bs_t_Total Assets", pd.Series(np.nan, index=df.index))
    ca_t = df.get("bs_t_Total Current Assets", pd.Series(np.nan, index=df.index))
    ppe_t = df.get("bs_t_Net PPE", pd.Series(np.nan, index=df.index))
    ltd_t = df.get("bs_t_Long Term Debt", pd.Series(np.nan, index=df.index)).fillna(0)
    cl_t = df.get("bs_t_Total Current Liabilities", pd.Series(np.nan, index=df.index))

    # Prior year
    rev_p = df.get("inc_p_Total Revenue", pd.Series(np.nan, index=df.index))
    cogs_p = df.get("inc_p_Cost Of Revenue", pd.Series(np.nan, index=df.index))
    sga_p = df.get("inc_p_Selling General Administrative", pd.Series(np.nan, index=df.index))
    dep_p = df.get("cf_p_Depreciation And Amortization", pd.Series(np.nan, index=df.index))

    rec_p = df.get("bs_p_Net Receivables", pd.Series(np.nan, index=df.index))
    ta_p = df.get("bs_p_Total Assets", pd.Series(np.nan, index=df.index))
    ca_p = df.get("bs_p_Total Current Assets", pd.Series(np.nan, index=df.index))
    ppe_p = df.get("bs_p_Net PPE", pd.Series(np.nan, index=df.index))
    ltd_p = df.get("bs_p_Long Term Debt", pd.Series(np.nan, index=df.index)).fillna(0)
    cl_p = df.get("bs_p_Total Current Liabilities", pd.Series(np.nan, index=df.index))

    # --- Compute 8 indices ---

    # 1. DSRI: Days Sales in Receivables Index
    dsri = (rec_t / rev_t) / (rec_p / rev_p)

    # 2. GMI: Gross Margin Index
    gm_p = (rev_p - cogs_p) / rev_p
    gm_t = (rev_t - cogs_t) / rev_t
    gmi = gm_p / gm_t

    # 3. AQI: Asset Quality Index
    aqi_t = 1 - (ca_t + ppe_t) / ta_t
    aqi_p = 1 - (ca_p + ppe_p) / ta_p
    aqi = aqi_t / aqi_p

    # 4. SGI: Sales Growth Index
    sgi = rev_t / rev_p

    # 5. DEPI: Depreciation Index
    depi_p = dep_p / (ppe_p + dep_p)
    depi_t = dep_t / (ppe_t + dep_t)
    depi = depi_p / depi_t

    # 6. SGAI: SGA Expense Index
    sgai = (sga_t / rev_t) / (sga_p / rev_p)

    # 7. LVGI: Leverage Index
    lev_t = (ltd_t + cl_t) / ta_t
    lev_p = (ltd_p + cl_p) / ta_p
    lvgi = lev_t / lev_p

    # 8. TATA: Total Accruals to Total Assets
    tata = (ni_t - cfo_t) / ta_t

    # --- Composite M-Score ---
    # Clip extreme values to avoid outliers distorting rankings
    def clip(s, lo=-5, hi=5):
        return s.clip(lower=lo, upper=hi)

    m = (
        -4.84
        + 0.920 * clip(dsri)
        + 0.528 * clip(gmi)
        + 0.404 * clip(aqi)
        + 0.892 * clip(sgi)
        + 0.115 * clip(depi)
        - 0.172 * clip(sgai)
        + 4.679 * tata.clip(-0.2, 0.2)
        - 0.327 * clip(lvgi)
    )

    m.name = "m_score"
    return m
