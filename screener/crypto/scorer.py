"""
Combines all crypto signals into a single ranked DataFrame.
"""
import numpy as np
import pandas as pd

from config import Config


def build_crypto_results(
    coins_df: pd.DataFrame,
    funding_signal: pd.Series,
    oi_signal: pd.Series,
    momentum_signal: pd.Series,
    volume_signal: pd.Series,
    funding_df: pd.DataFrame,
    config: Config,
) -> pd.DataFrame:
    """
    Assembles all crypto signals into a ranked results DataFrame.
    All signals should be 0-100 indexed by Binance symbol (e.g. 'BTCUSDT')
    or CoinGecko symbol (e.g. 'BTC'). Alignment is handled here.
    """
    # Build base from coins_df (CoinGecko data)
    df = coins_df.copy()
    if "symbol" in df.columns and df.index.name != "symbol":
        df = df.set_index("symbol")

    out = pd.DataFrame(index=df.index)
    out["name"] = df.get("name", "")
    out["price"] = pd.to_numeric(df.get("current_price", np.nan), errors="coerce")
    out["market_cap"] = pd.to_numeric(df.get("market_cap", np.nan), errors="coerce")
    out["volume_24h"] = pd.to_numeric(df.get("total_volume", np.nan), errors="coerce")
    out["change_24h"] = pd.to_numeric(df.get("price_change_percentage_24h", np.nan), errors="coerce")
    out["change_7d"] = pd.to_numeric(df.get("price_change_percentage_7d_in_currency", np.nan), errors="coerce")

    # Map signals (signals may be indexed by BTCUSDT, we need BTC)
    def align(signal: pd.Series) -> pd.Series:
        """Try to align signal index to coin symbol index."""
        if signal.empty:
            return pd.Series(50.0, index=out.index)
        # Direct match
        direct = signal.reindex(out.index)
        if direct.notna().sum() > len(out) * 0.3:
            return direct.fillna(50.0)
        # Try stripping USDT suffix
        stripped = signal.copy()
        stripped.index = stripped.index.str.replace("USDT", "", regex=False)
        return stripped.reindex(out.index).fillna(50.0)

    out["funding_signal"] = align(funding_signal)
    out["oi_signal"] = align(oi_signal)
    out["momentum_signal"] = align(momentum_signal)
    out["volume_signal"] = align(volume_signal)

    # Funding flag
    if not funding_df.empty and "funding_flag" in funding_df.columns:
        flag_series = funding_df["funding_flag"].copy()
        flag_series.index = flag_series.index.str.replace("USDT", "", regex=False)
        out["funding_flag"] = flag_series.reindex(out.index).fillna("NEUTRAL")
    else:
        out["funding_flag"] = "NEUTRAL"

    # Composite score
    w = config.crypto_weights
    out["composite_score"] = (
        w["funding"] * out["funding_signal"]
        + w["oi_divergence"] * out["oi_signal"]
        + w["momentum"] * out["momentum_signal"]
        + w["volume"] * out["volume_signal"]
    )

    # Signal label
    def label(row):
        s = row["composite_score"]
        ff = row["funding_flag"]
        if s >= 70:
            tag = "STRONG LONG"
        elif s >= 58:
            tag = "LONG"
        elif s >= 45:
            tag = "WATCH"
        elif s <= 25:
            tag = "SHORT"
        else:
            tag = "NEUTRAL"

        if ff == "CROWDED_SHORT" and s >= 55:
            tag = "CONTRARIAN LONG"
        return tag

    out["signal"] = out.apply(label, axis=1)

    # ── Entry / Exit levels ───────────────────────────────────────────────────
    def _entry_exit(row):
        price  = row.get("price")
        signal = row.get("signal", "")
        ff     = row.get("funding_flag", "NEUTRAL")
        chg24  = row.get("change_24h", 0) or 0

        if pd.isna(price) or price <= 0 or signal in ("SHORT", "NEUTRAL", "WATCH"):
            return pd.Series({
                "entry_type":      "—",
                "entry_price":     np.nan,
                "stop_loss_price": np.nan,
                "target_1":        np.nan,
                "target_2":        np.nan,
                "risk_reward":     np.nan,
                "entry_note":      "No position",
            })

        if signal == "CONTRARIAN LONG":
            # Shorts overcrowded — enter small, tight stop, big upside
            entry      = round(price, 6 if price < 0.01 else 4 if price < 1 else 2)
            stop_pct   = 0.07
            tp1_pct    = 0.20
            tp2_pct    = 0.40
            entry_type = "Market (small)"
            note       = (
                "CROWDED SHORT setup — enter at market with 30% of normal size. "
                "Add more only after price confirms upward move. "
                "Shorts being squeezed = fast moves possible."
            )
        elif signal == "STRONG LONG":
            # All signals aligned — full entry
            pullback   = 0.02 if chg24 > 3 else 0.0   # if up >3% today, wait for tiny dip
            entry      = round(price * (1 - pullback), 6 if price < 0.01 else 4 if price < 1 else 2)
            stop_pct   = 0.08
            tp1_pct    = 0.18
            tp2_pct    = 0.35
            entry_type = "Market" if pullback == 0 else f"Limit ({pullback*100:.0f}% dip)"
            note       = "All signals aligned. Enter at market or on small dip. Full position size."
        else:  # LONG
            pullback   = 0.03
            entry      = round(price * (1 - pullback), 6 if price < 0.01 else 4 if price < 1 else 2)
            stop_pct   = 0.10
            tp1_pct    = 0.15
            tp2_pct    = 0.25
            entry_type = f"Limit ({pullback*100:.0f}% dip)"
            note       = f"Set limit at {entry:.4f if price < 1 else f'{entry:.2f}'}. Single tranche. Confirm before adding."

        stop  = round(entry * (1 - stop_pct),  6 if price < 0.01 else 4 if price < 1 else 2)
        tp1   = round(entry * (1 + tp1_pct),   6 if price < 0.01 else 4 if price < 1 else 2)
        tp2   = round(entry * (1 + tp2_pct),   6 if price < 0.01 else 4 if price < 1 else 2)
        rr    = round(tp1_pct / stop_pct, 1)

        return pd.Series({
            "entry_type":      entry_type,
            "entry_price":     entry,
            "stop_loss_price": stop,
            "target_1":        tp1,
            "target_2":        tp2,
            "risk_reward":     rr,
            "entry_note":      note,
        })

    entry_exit = out.apply(_entry_exit, axis=1)
    out = pd.concat([out, entry_exit], axis=1)

    def _exit_note(row):
        signal = row.get("signal", "")
        if signal in ("SHORT", "NEUTRAL", "WATCH"):
            return "—"
        sl  = row.get("stop_loss_price")
        tp1 = row.get("target_1")
        tp2 = row.get("target_2")

        def fmt(v):
            if pd.isna(v):
                return "—"
            return f"${v:.5f}" if v < 0.01 else f"${v:.4f}" if v < 1 else f"${v:.2f}"

        return (
            f"Stop: {fmt(sl)} | Target 1: {fmt(tp1)} (sell 50%) | "
            f"Target 2: {fmt(tp2)} (sell remainder) | "
            f"Exit immediately if funding flips positive (>0.01%) or signal drops."
        )

    out["exit_note"] = out.apply(_exit_note, axis=1)

    out = out.dropna(subset=["composite_score"])
    out = out.sort_values("composite_score", ascending=False)
    out.index.name = "symbol"
    return out
