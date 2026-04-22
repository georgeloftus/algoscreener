import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import math
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from config import load_config
from screener.macro.vix import fetch_vix, get_position_multiplier

st.set_page_config(
    page_title="Algo Screener",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; max-width: 900px; }
    .pick-card {
        background: #1a1d2e;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 12px;
        border-left: 4px solid #444;
    }
    .pick-card.strong { border-left-color: #00c851; }
    .pick-card.buy    { border-left-color: #4CAF50; }
    .pick-card.contra { border-left-color: #00bcd4; }
    .signal-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 4px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }
</style>
""", unsafe_allow_html=True)

# ── Constants ────────────────────────────────────────────────────────────────
SIGNAL_COLORS = {
    "STRONG BUY":      "#00c851",
    "STRONG LONG":     "#00c851",
    "BUY":             "#4CAF50",
    "LONG":            "#4CAF50",
    "CONTRARIAN LONG": "#00bcd4",
}
CARD_CLASS = {
    "STRONG BUY": "strong", "STRONG LONG": "strong",
    "BUY": "buy", "LONG": "buy",
    "CONTRARIAN LONG": "contra",
}
SIGNAL_TIERS = {
    "STRONG BUY":      0.18,
    "STRONG LONG":     0.18,
    "CONTRARIAN LONG": 0.16,
    "BUY":             0.12,
    "LONG":            0.12,
}

def _fmt(val, prefix="£", crypto=False):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "—"
    if crypto:
        return f"${val:.5f}" if val < 0.01 else f"${val:.4f}" if val < 1 else f"${val:.2f}"
    return f"{prefix}{val:,.2f}"

def _fmt_cap(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return ""
    if val >= 1e9: return f"${val/1e9:.1f}B"
    if val >= 1e6: return f"${val/1e6:.1f}M"
    return ""

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 Algo Screener")
    st.divider()

    mode = st.radio("What to screen", ["Stocks + Crypto", "Stocks only", "Crypto only"], index=0)
    run_stocks_mode = "Stocks" in mode
    run_crypto_mode = "Crypto" in mode

    isa_mode = st.toggle("🇬🇧 UK ISA Mode", value=False,
        help="FTSE/S&P stocks only. Hides crypto.")
    if isa_mode:
        run_crypto_mode = False

    if run_stocks_mode:
        if isa_mode:
            universe_label = st.selectbox("Universe", [
                "FTSE 100", "FTSE 350", "S&P 500", "S&P 1500"
            ])
            universe_key = {
                "FTSE 100": "ftse100", "FTSE 350": "ftse350",
                "S&P 500": "sp500", "S&P 1500": "sp1500"
            }[universe_label]
        else:
            universe_label = st.selectbox("Universe", ["S&P 500", "S&P 1500"])
            universe_key = {"S&P 500": "sp500", "S&P 1500": "sp1500"}[universe_label]
    else:
        universe_key = "sp500"

    st.divider()
    budget = st.number_input("Your budget (£)", min_value=50, max_value=100_000,
                              value=500, step=50)
    top_n = st.slider("Max results to rank", 5, 50, 20, 5,
                       help="Ranks this many, then shows only actionable picks")

    st.divider()
    force_refresh = st.checkbox("Force refresh data", value=False)
    run_button = st.button("🚀 Run Screener", type="primary", use_container_width=True)

    if "last_run" in st.session_state:
        st.divider()
        st.caption(f"Last run: {st.session_state['last_run']}")

# ── Run Logic ────────────────────────────────────────────────────────────────
if run_button:
    cfg = load_config()
    if run_stocks_mode:
        cfg.stock_universe = universe_key

    run_error = None

    if run_stocks_mode:
        n_est = {"ftse100": 100, "ftse350": 350, "sp500": 503, "sp1500": 1500}.get(universe_key, 100)
        info_ph = st.empty()
        info_ph.info(
            f"📈 Fetching data for ~{n_est} stocks — **first run takes 2–15 min**, cached 24h after."
        )
        pbar = st.progress(0, text="Starting…")
        label_ph = st.empty()

        def _prog(done, total, msg):
            pbar.progress(min(done / max(total, 1), 1.0), text=f"⏳ {msg}")
            label_ph.caption(f"{done}/{total} — {msg}")

        try:
            from screener.stocks.runner import run_stocks
            st.session_state["stocks_df"] = run_stocks(
                cfg, top_n=top_n, refresh=force_refresh, progress_cb=_prog
            )
            pbar.progress(1.0, text="✅ Done")
        except Exception as e:
            st.session_state["stocks_df"] = None
            run_error = f"Stock screener error: {e}"
        finally:
            info_ph.empty(); pbar.empty(); label_ph.empty()
    else:
        st.session_state["stocks_df"] = None

    if run_crypto_mode:
        with st.spinner("🪙 Running crypto screener…"):
            try:
                from screener.crypto.runner import run_crypto
                st.session_state["crypto_df"] = run_crypto(cfg, top_n=top_n, refresh=force_refresh)
            except Exception as e:
                st.session_state["crypto_df"] = None
                run_error = f"Crypto screener error: {e}"
    else:
        st.session_state["crypto_df"] = None

    # Fetch VIX quietly
    try:
        st.session_state["vix"] = fetch_vix()
    except Exception:
        st.session_state["vix"] = None

    if run_error:
        st.session_state["run_error"] = run_error
    else:
        st.session_state.pop("run_error", None)

    st.session_state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    st.session_state["last_isa"] = isa_mode
    st.session_state["last_universe"] = universe_key
    st.rerun()

# ── Results ──────────────────────────────────────────────────────────────────
stocks_df = st.session_state.get("stocks_df")
crypto_df  = st.session_state.get("crypto_df")
vix_val    = st.session_state.get("vix")
last_isa   = st.session_state.get("last_isa", False)

has_stocks = stocks_df is not None and not stocks_df.empty
has_crypto = crypto_df is not None and not crypto_df.empty

if st.session_state.get("run_error"):
    st.error(f"**Error:** {st.session_state['run_error']}")
    st.stop()

# VIX multiplier for position sizing
cfg2 = load_config()
vix_mult = get_position_multiplier(
    vix_val,
    high_threshold=cfg2.vix_high_threshold,
    extreme_threshold=cfg2.vix_extreme_threshold,
    high_multiplier=cfg2.vix_high_multiplier,
    extreme_multiplier=cfg2.vix_extreme_multiplier,
)

# ── Landing ───────────────────────────────────────────────────────────────────
if not has_stocks and not has_crypto:
    st.markdown("# 📊 Algo Screener")
    st.markdown("Set your budget in the sidebar, pick a universe, then click **Run Screener**.")
    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("""
**📈 Stocks** — Quality, Value & Momentum
- Piotroski F-Score (financial health)
- Composite Value (EV/EBIT, P/FCF, P/B, P/S)
- 12-month momentum
- Beneish M-Score (fraud filter)
""")
    with c2:
        st.markdown("""
**🪙 Crypto** — Derivatives signals
- Funding rate (contrarian long setup)
- Open Interest divergence
- Multi-timeframe momentum
- Volume trend
""")
    st.stop()

# ── Build picks ───────────────────────────────────────────────────────────────
CASH_RESERVE = 0.25
deployable = budget * (1 - CASH_RESERVE) * vix_mult
deployed = 0.0
picks = []

def collect_picks(df, asset_type):
    global deployed
    is_crypto = asset_type == "crypto"
    id_col = df.index.name or ("symbol" if is_crypto else "ticker")

    for symbol, row in df.iterrows():
        signal = row.get("signal", "")
        pct = SIGNAL_TIERS.get(signal, 0)
        if pct == 0 or deployed >= deployable or len(picks) >= 8:
            continue

        pos = round(min(budget * pct * vix_mult, deployable - deployed), 2)
        if pos < 5:
            continue
        deployed += pos

        price      = row.get("price") or row.get("current_price")
        entry_p    = row.get("entry_price")
        stop_p     = row.get("stop_loss_price")
        target_1   = row.get("target_1")
        target_2   = row.get("target_2")
        rr         = row.get("risk_reward")
        entry_type = row.get("entry_type", "Market")
        entry_note = row.get("entry_note", "")
        exit_note  = row.get("exit_note", "")

        if pd.isna(entry_p) if isinstance(entry_p, float) else entry_p is None:
            entry_p = price
        if pd.isna(stop_p) if isinstance(stop_p, float) else stop_p is None:
            stop_p = round(entry_p * 0.90, 4) if entry_p else None
        if pd.isna(target_1) if isinstance(target_1, float) else target_1 is None:
            target_1 = round(entry_p * 1.15, 4) if entry_p else None

        units = ""
        if price and price > 0:
            n = pos / price
            units = f"{n:.5f}" if price < 0.01 else f"{n:.4f}" if price < 1 else f"{n:.3f}" if price < 100 else f"{n:.2f}"

        picks.append({
            "symbol":     symbol,
            "name":       str(row.get("name", ""))[:22],
            "signal":     signal,
            "asset_type": asset_type,
            "is_crypto":  is_crypto,
            "pos":        pos,
            "units":      units,
            "entry_type": entry_type,
            "entry_p":    entry_p,
            "stop_p":     stop_p,
            "target_1":   target_1,
            "target_2":   row.get("target_2"),
            "rr":         rr,
            "entry_note": entry_note,
            "exit_note":  exit_note,
            "score":      row.get("composite_score", 0),
            "market_cap": row.get("market_cap"),
            # Raw signal data for "why this pick" explanation
            "_row":       row,
        })

if has_crypto:
    collect_picks(crypto_df, "crypto")
if has_stocks:
    collect_picks(stocks_df, "stock")

cash_held = budget - deployed

# ── Header ────────────────────────────────────────────────────────────────────
isa_badge = "  🇬🇧 ISA Mode" if last_isa else ""
st.markdown(f"## Today's top picks{isa_badge}")

if vix_val is not None and vix_val >= cfg2.vix_high_threshold:
    msg = (
        f"⚠️ **VIX {vix_val:.0f}** — high volatility detected. "
        f"Position sizes reduced to **{int(vix_mult*100)}%** of normal."
    )
    if vix_val >= cfg2.vix_extreme_threshold:
        st.error(msg)
    else:
        st.warning(msg)

# ── Portfolio summary strip ───────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Budget", f"£{budget:,}")
c2.metric("Positions", len(picks))
c3.metric("Deployed", f"£{deployed:,.0f}", f"{deployed/budget*100:.0f}%")
c4.metric("Cash kept", f"£{cash_held:,.0f}", f"{cash_held/budget*100:.0f}%")

st.divider()

# ── Why this pick ────────────────────────────────────────────────────────────
def build_why(p: dict) -> list[str]:
    """Return a short list of plain-English reasons for the pick."""
    row = p["_row"]
    reasons = []

    if p["is_crypto"]:
        # Crypto reasons
        fs = row.get("funding_signal", 50)
        oi = row.get("oi_signal", 50)
        mo = row.get("momentum_signal", 50)
        vo = row.get("volume_signal", 50)
        ff = row.get("funding_flag", "")
        c24 = row.get("change_24h")
        c7d = row.get("change_7d")

        if ff == "CROWDED_SHORT":
            reasons.append("💸 **Shorts overcrowded** — funding rate deeply negative, squeeze likely")
        elif fs >= 65:
            reasons.append(f"💸 **Funding signal {fs:.0f}/100** — negative rate favours longs")
        elif fs <= 35:
            reasons.append(f"💸 **Funding signal {fs:.0f}/100** — rate normalising after extremes")

        if oi >= 65:
            reasons.append(f"📉 **OI signal {oi:.0f}/100** — open interest falling with price = capitulation/reversal")
        elif oi >= 50:
            reasons.append(f"📉 **OI signal {oi:.0f}/100** — open interest supports the move")

        if mo >= 65:
            reasons.append(f"📈 **Momentum {mo:.0f}/100** — strong across multiple timeframes (1h/24h/7d/30d)")
        elif mo >= 50:
            reasons.append(f"📈 **Momentum {mo:.0f}/100** — positive short-term trend")

        if vo >= 65:
            reasons.append(f"📊 **Volume {vo:.0f}/100** — above-average volume confirms the move")

        if c24 is not None and not (isinstance(c24, float) and math.isnan(c24)):
            dir_ = "up" if c24 > 0 else "down"
            reasons.append(f"🕐 **24h move: {c24:+.1f}%** ({dir_} today)")
        if c7d is not None and not (isinstance(c7d, float) and math.isnan(c7d)):
            reasons.append(f"📅 **7d move: {c7d:+.1f}%**")

    else:
        # Stock reasons
        f  = row.get("f_score")
        ms = row.get("m_score")
        vs = row.get("value_score")
        mo = row.get("momentum_pct")
        ev = row.get("ev_ebit")
        pf = row.get("p_fcf")
        pb = row.get("p_b")
        ps = row.get("p_s")
        mf = row.get("manipulation_flag", False)

        # F-Score
        if f is not None and not (isinstance(f, float) and math.isnan(f)):
            fi = int(f)
            desc = "excellent" if fi >= 8 else "strong" if fi >= 6 else "moderate"
            reasons.append(f"🏥 **F-Score {fi}/9** — {desc} financial health")

        # Manipulation check
        if mf:
            reasons.append("🚩 **Fraud flag** — M-Score above threshold (use caution)")
        elif ms is not None and not (isinstance(ms, float) and math.isnan(ms)):
            reasons.append(f"✅ **No fraud flag** — M-Score {ms:.2f} (safe threshold is below −1.78)")

        # Value
        if vs is not None and not (isinstance(vs, float) and math.isnan(vs)):
            desc = "very cheap" if vs >= 75 else "cheap" if vs >= 55 else "fair value"
            val_parts = []
            if ev is not None and not (isinstance(ev, float) and math.isnan(ev)):
                val_parts.append(f"EV/EBIT {ev:.1f}x")
            if pf is not None and not (isinstance(pf, float) and math.isnan(pf)) and pf > 0:
                val_parts.append(f"P/FCF {pf:.1f}x")
            if pb is not None and not (isinstance(pb, float) and math.isnan(pb)):
                val_parts.append(f"P/B {pb:.1f}x")
            val_str = " · ".join(val_parts[:2]) if val_parts else ""
            reasons.append(f"💰 **Value rank {vs:.0f}/100** — {desc}" + (f" ({val_str})" if val_str else ""))

        # Momentum
        if mo is not None and not (isinstance(mo, float) and math.isnan(mo)):
            dir_ = "up" if mo > 0 else "down"
            strength = "strong" if abs(mo) > 20 else "moderate"
            reasons.append(f"📈 **12-month momentum {mo:+.1f}%** — {strength} uptrend over the past year")

    return reasons

# ── Pick cards ────────────────────────────────────────────────────────────────
if not picks:
    st.info("No actionable signals found. Try increasing **Max results to rank** in the sidebar, or run with a larger universe.")
    st.stop()

for p in picks:
    sig   = p["signal"]
    color = SIGNAL_COLORS.get(sig, "#888")
    cls   = CARD_CLASS.get(sig, "buy")
    ic    = p["is_crypto"]
    sym   = p["symbol"]
    name  = p["name"]
    cap   = _fmt_cap(p["market_cap"])
    asset_icon = "🪙" if ic else "📈"

    entry_str  = _fmt(p["entry_p"],  "£" if not ic else "$", ic)
    stop_str   = _fmt(p["stop_p"],   "£" if not ic else "$", ic)
    target_str = _fmt(p["target_1"], "£" if not ic else "$", ic)
    rr_str     = f"1:{p['rr']:.1f}" if p["rr"] and not (isinstance(p["rr"], float) and math.isnan(p["rr"])) else "—"

    why_bullets = build_why(p)
    why_html = "".join(
        f'<div style="font-size:12px;color:#ccc;margin-top:3px">• {r}</div>'
        for r in why_bullets
    )

    st.markdown(f"""
<div class="pick-card {cls}">
<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px">
  <div>
    <span style="font-size:18px; font-weight:700">{asset_icon} {sym}</span>
    <span style="color:#888; margin-left:8px; font-size:13px">{name}</span>
    <span style="color:#555; margin-left:6px; font-size:12px">{cap}</span>
  </div>
  <span class="signal-badge" style="background:{color}22; color:{color}">{sig}</span>
</div>
<div style="display:grid; grid-template-columns:repeat(5,1fr); gap:8px; font-size:13px; margin-bottom:12px">
  <div><div style="color:#888;font-size:11px">INVEST</div><strong style="color:#fff">£{p['pos']:,.0f}</strong><div style="color:#555;font-size:11px">{p['units']} units</div></div>
  <div><div style="color:#888;font-size:11px">ENTRY ({p['entry_type']})</div><strong style="color:#00bcd4">{entry_str}</strong></div>
  <div><div style="color:#888;font-size:11px">STOP LOSS</div><strong style="color:#ff4444">{stop_str}</strong></div>
  <div><div style="color:#888;font-size:11px">TARGET</div><strong style="color:#00c851">{target_str}</strong></div>
  <div><div style="color:#888;font-size:11px">RISK:REWARD</div><strong style="color:#ffbb33">{rr_str}</strong></div>
</div>
<div style="border-top:1px solid #2a2d3e; padding-top:10px">
  <div style="color:#888;font-size:11px;margin-bottom:4px;letter-spacing:0.5px">WHY THIS PICK</div>
  {why_html}
</div>
</div>
""", unsafe_allow_html=True)

    with st.expander("Details & notes", expanded=False):
        n1, n2 = st.columns(2)
        with n1:
            st.markdown("**🟢 When to enter**")
            st.info(p["entry_note"] or "Enter at the price shown.")
        with n2:
            st.markdown("**🔴 When to exit**")
            st.warning(p["exit_note"] or f"Stop: {stop_str} | Target: {target_str}")

st.divider()

# ── Allocation chart ───────────────────────────────────────────────────────────
st.markdown("#### How your money is split")
alloc_labels = [f"{p['symbol']}" for p in picks] + ["Cash"]
alloc_values = [p["pos"] for p in picks] + [cash_held]
alloc_colors = [SIGNAL_COLORS.get(p["signal"], "#4CAF50") for p in picks] + ["#2a2d3e"]

fig = px.pie(
    names=alloc_labels,
    values=alloc_values,
    color_discrete_sequence=alloc_colors,
    hole=0.5,
)
fig.update_traces(textposition="inside", textinfo="label+percent", textfont_size=11)
fig.update_layout(
    showlegend=False,
    plot_bgcolor="#0e1117", paper_bgcolor="#0e1117",
    font={"color": "#e0e0e0"},
    margin={"l": 10, "r": 10, "t": 10, "b": 10},
    height=300,
)
st.plotly_chart(fig, use_container_width=True)

# ── Risk summary ───────────────────────────────────────────────────────────────
max_loss = sum(
    p["pos"] - (p["pos"] * (p["stop_p"] / p["entry_p"]) if p["entry_p"] and p["stop_p"] else p["pos"] * 0.10)
    for p in picks if p["entry_p"] and p["stop_p"]
)
st.caption(
    f"Worst case if **all** stop losses trigger: **−£{max_loss:,.0f}** "
    f"({max_loss/budget*100:.0f}% of budget). Cash reserve of £{cash_held:,.0f} is always protected."
)

# ── Download ───────────────────────────────────────────────────────────────────
st.divider()
rows_export = []
for p in picks:
    ic = p["is_crypto"]
    rows_export.append({
        "Symbol": p["symbol"],
        "Name": p["name"],
        "Signal": p["signal"],
        "Invest (£)": p["pos"],
        "Units": p["units"],
        "Entry Type": p["entry_type"],
        "Entry Price": p["entry_p"],
        "Stop Loss": p["stop_p"],
        "Target": p["target_1"],
        "R:R": p["rr"],
    })
csv = pd.DataFrame(rows_export).to_csv(index=False).encode()
st.download_button("⬇ Download picks as CSV", csv,
    file_name=f"picks_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
    mime="text/csv")

if last_isa:
    st.divider()
    st.markdown("""
**🇬🇧 ISA-eligible platforms**
Trading 212 (free ISA, £1 min) · Freetrade (£5.99/mo) · Hargreaves Lansdown · AJ Bell
All stocks shown are listed on recognised exchanges and eligible for a UK Stocks & Shares ISA.
""")
