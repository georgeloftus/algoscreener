"""
Combines all stock signals into a single ranked DataFrame.
"""
import numpy as np
import pandas as pd

from config import Config


def _minmax(s: pd.Series, invert: bool = False) -> pd.Series:
    """Scale a series to 0-100. If invert=True, lower original = higher score."""
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(50.0, index=s.index)
    scaled = (s - lo) / (hi - lo) * 100
    return 100 - scaled if invert else scaled


def build_stock_results(
    df_fundamentals: pd.DataFrame,
    m_score: pd.Series,
    f_score: pd.Series,
    value_df: pd.DataFrame,
    momentum: pd.Series,
    config: Config,
) -> pd.DataFrame:
    """
    Assemble all signals into a ranked results DataFrame.
    """
    out = pd.DataFrame(index=df_fundamentals.index)

    # Metadata
    out["name"] = df_fundamentals.get("name", "")
    out["sector"] = df_fundamentals.get("sector", "")
    out["market_cap"] = df_fundamentals.get("market_cap", np.nan)
    out["price"] = df_fundamentals.get("price", np.nan)

    # Raw scores
    out["m_score"] = m_score
    out["f_score"] = f_score
    out["value_score"] = value_df.get("value_score", pd.Series(np.nan, index=out.index))
    out["ev_ebit"] = value_df.get("ev_ebit", np.nan)
    out["p_fcf"] = value_df.get("p_fcf", np.nan)
    out["p_b"] = value_df.get("p_b", np.nan)
    out["p_s"] = value_df.get("p_s", np.nan)
    out["momentum_pct"] = momentum

    # Manipulation flag
    out["manipulation_flag"] = m_score > config.stock_mscore_threshold

    w = config.stock_weights

    # Normalise each signal to 0-100
    # F-Score: 0-9 already, scale to 0-100
    f_norm = (f_score.clip(0, 9) / 9 * 100).reindex(out.index)

    # Value score: already 0-100 (higher = cheaper)
    v_norm = value_df.get("value_score", pd.Series(np.nan, index=out.index)).reindex(out.index)

    # Momentum: percentile rank within universe
    mom_valid = momentum.reindex(out.index)
    mom_norm = mom_valid.rank(pct=True, na_option="keep") * 100

    # M-Score penalty: stocks flagged get a penalty subtracted
    penalty = out["manipulation_flag"].astype(float) * 100

    composite = (
        w["fscore"] * f_norm.fillna(0)
        + w["value"] * v_norm.fillna(0)
        + w["momentum"] * mom_norm.fillna(0)
        - w["mscore_penalty"] * penalty
    )

    out["composite_score"] = composite

    # Signal label
    def signal_label(row):
        if row["manipulation_flag"]:
            return "AVOID"
        s = row["composite_score"]
        f = row["f_score"]
        if s >= 65 and f >= 7:
            return "STRONG BUY"
        elif s >= 50 and f >= 5:
            return "BUY"
        elif s >= 35:
            return "WATCH"
        else:
            return "AVOID"

    out["signal"] = out.apply(signal_label, axis=1)

    # ── Entry / Exit levels ───────────────────────────────────────────────────
    # Entry: buy at current price, or wait for a 2–4% pullback for non-strong signals
    # Stop loss: 8% below entry for strong, 10% for standard
    # Take profit: tiered by signal strength (15% / 20% / 30%)
    def _entry_exit(row):
        price = row.get("price")
        signal = row.get("signal", "")
        mom = row.get("momentum_pct", 0) or 0

        if pd.isna(price) or price <= 0 or signal in ("AVOID", "WATCH"):
            return pd.Series({
                "entry_type": "—",
                "entry_price": np.nan,
                "stop_loss_price": np.nan,
                "target_1": np.nan,
                "target_2": np.nan,
                "risk_reward": np.nan,
                "entry_note": "No position",
            })

        # Strong momentum → enter at market. Moderate → wait for small dip
        if signal == "STRONG BUY":
            entry = round(price, 2)                         # enter now at market
            stop_pct = 0.08
            tp1_pct  = 0.15
            tp2_pct  = 0.25
            entry_type = "Market"
            note = "Enter at market. Strong conviction — all signals aligned."
        else:  # BUY
            pullback = 0.02 if mom > 10 else 0.04          # wait for 2–4% dip
            entry = round(price * (1 - pullback), 2)
            stop_pct = 0.10
            tp1_pct  = 0.12
            tp2_pct  = 0.20
            entry_type = f"Limit ({pullback*100:.0f}% dip)"
            note = f"Set limit order at £{entry:.2f}. Wait for pullback before entering."

        stop  = round(entry * (1 - stop_pct), 2)
        tp1   = round(entry * (1 + tp1_pct), 2)
        tp2   = round(entry * (1 + tp2_pct), 2)
        rr    = round(tp1_pct / stop_pct, 1)

        return pd.Series({
            "entry_type":       entry_type,
            "entry_price":      entry,
            "stop_loss_price":  stop,
            "target_1":         tp1,
            "target_2":         tp2,
            "risk_reward":      rr,
            "entry_note":       note,
        })

    entry_exit = out.apply(_entry_exit, axis=1)
    out = pd.concat([out, entry_exit], axis=1)

    # Exit condition text
    def _exit_note(row):
        signal = row.get("signal", "")
        if signal in ("AVOID", "WATCH"):
            return "—"
        sl  = row.get("stop_loss_price")
        tp1 = row.get("target_1")
        tp2 = row.get("target_2")
        sl_str  = f"£{sl:.2f}"  if pd.notna(sl)  else "—"
        tp1_str = f"£{tp1:.2f}" if pd.notna(tp1) else "—"
        tp2_str = f"£{tp2:.2f}" if pd.notna(tp2) else "—"
        return (
            f"Stop: {sl_str} | Target 1: {tp1_str} (sell 50%) | "
            f"Target 2: {tp2_str} (sell remainder) | "
            f"Also exit if signal drops to WATCH/AVOID on next run."
        )

    out["exit_note"] = out.apply(_exit_note, axis=1)

    # Drop rows with no meaningful data
    out = out.dropna(subset=["composite_score"])
    out = out.sort_values("composite_score", ascending=False)
    out.index.name = "ticker"
    return out
