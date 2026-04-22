import math
import pandas as pd
from rich.console import Console
from rich.table import Table
from rich import box
from rich.text import Text

console = Console(width=160)

SIGNAL_COLORS = {
    "STRONG BUY": "bold green",
    "BUY": "green",
    "WATCH": "yellow",
    "AVOID": "red",
    "STRONG LONG": "bold green",
    "CONTRARIAN LONG": "bold cyan",
    "LONG": "green",
    "NEUTRAL": "yellow",
    "SHORT": "red",
}


def _fmt_num(val, suffix="", precision=1, na="-"):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return na
    return f"{val:.{precision}f}{suffix}"


def _fmt_cap(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "-"
    if val >= 1e12:
        return f"${val/1e12:.1f}T"
    if val >= 1e9:
        return f"${val/1e9:.1f}B"
    if val >= 1e6:
        return f"${val/1e6:.1f}M"
    return f"${val:,.0f}"


def _fmt_price(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "-"
    if val >= 1000:
        return f"${val:,.0f}"
    if val >= 1:
        return f"${val:.2f}"
    return f"${val:.4f}"


def _signal_text(signal: str) -> Text:
    color = SIGNAL_COLORS.get(signal, "white")
    return Text(signal, style=color)


def render_stock_table(df: pd.DataFrame, title: str = "STOCK SCREENER — QVM Rankings") -> None:
    table = Table(
        title=title,
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white on dark_blue",
        highlight=True,
        expand=False,
    )

    table.add_column("#", style="dim", width=4, justify="right")
    table.add_column("Ticker", style="bold", width=7)
    table.add_column("Company", width=22, no_wrap=True)
    table.add_column("Sector", width=16, no_wrap=True)
    table.add_column("Mkt Cap", width=9, justify="right")
    table.add_column("Score", width=7, justify="right")
    table.add_column("F-Score", width=8, justify="center")
    table.add_column("M-Score", width=9, justify="right")
    table.add_column("Value%", width=8, justify="right")
    table.add_column("Mom%", width=8, justify="right")
    table.add_column("EV/EBIT", width=8, justify="right")
    table.add_column("Signal", width=12)

    for rank, (ticker, row) in enumerate(df.iterrows(), 1):
        m_flag = row.get("manipulation_flag", False)
        m_score_val = row.get("m_score", float("nan"))
        m_score_str = _fmt_num(m_score_val, precision=2)
        m_score_display = Text(m_score_str, style="red bold" if m_flag else "green")

        f_score = row.get("f_score", 0)
        f_style = "bold green" if f_score >= 7 else ("yellow" if f_score >= 5 else "red")
        f_display = Text(f"{int(f_score)}/9", style=f_style)

        row_style = "on grey7" if m_flag else ""

        table.add_row(
            str(rank),
            Text(str(ticker), style="bold red" if m_flag else "bold cyan"),
            str(row.get("name", ""))[:22],
            str(row.get("sector", ""))[:16],
            _fmt_cap(row.get("market_cap")),
            _fmt_num(row.get("composite_score"), precision=1),
            f_display,
            m_score_display,
            _fmt_num(row.get("value_score"), precision=1),
            _fmt_num(row.get("momentum_pct"), suffix="%", precision=1),
            _fmt_num(row.get("ev_ebit"), precision=1),
            _signal_text(row.get("signal", "")),
            style=row_style,
        )

    console.print()
    console.print(table)
    console.print(
        "[dim]M-Score > -1.78 = potential earnings manipulation (flagged red). "
        "F-Score: 8-9 strong, 6-7 good, ≤5 weak.[/dim]"
    )


def render_crypto_table(df: pd.DataFrame, title: str = "CRYPTO SCREENER — Derivatives + Momentum Rankings") -> None:
    table = Table(
        title=title,
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white on dark_magenta",
        highlight=True,
        expand=False,
    )

    table.add_column("#", style="dim", width=3, justify="right")
    table.add_column("Symbol", style="bold", width=7)
    table.add_column("Name", width=14, no_wrap=True)
    table.add_column("Price", width=11, justify="right")
    table.add_column("24h%", width=7, justify="right")
    table.add_column("7d%", width=7, justify="right")
    table.add_column("Mkt Cap", width=9, justify="right")
    table.add_column("Score", width=6, justify="right")
    table.add_column("Funding", width=7, justify="right")
    table.add_column("OI", width=6, justify="right")
    table.add_column("Mom", width=6, justify="right")
    table.add_column("Vol", width=6, justify="right")
    table.add_column("Fund.Flag", width=14)
    table.add_column("Signal", width=16)

    for rank, (symbol, row) in enumerate(df.iterrows(), 1):
        chg_24h = row.get("change_24h", float("nan"))
        chg_7d = row.get("change_7d", float("nan"))

        chg_24h_text = Text(
            _fmt_num(chg_24h, suffix="%", precision=2),
            style="green" if (isinstance(chg_24h, float) and chg_24h > 0) else "red"
        )
        chg_7d_text = Text(
            _fmt_num(chg_7d, suffix="%", precision=2),
            style="green" if (isinstance(chg_7d, float) and chg_7d > 0) else "red"
        )

        ff = row.get("funding_flag", "NEUTRAL")
        ff_style = "cyan" if ff == "CROWDED_SHORT" else ("yellow" if ff == "CROWDED_LONG" else "dim")
        ff_text = Text(ff, style=ff_style)

        table.add_row(
            str(rank),
            Text(str(symbol), style="bold magenta"),
            str(row.get("name", ""))[:16],
            _fmt_price(row.get("price")),
            chg_24h_text,
            chg_7d_text,
            _fmt_cap(row.get("market_cap")),
            _fmt_num(row.get("composite_score"), precision=1),
            _fmt_num(row.get("funding_signal"), precision=1),
            _fmt_num(row.get("oi_signal"), precision=1),
            _fmt_num(row.get("momentum_signal"), precision=1),
            _fmt_num(row.get("volume_signal"), precision=1),
            ff_text,
            _signal_text(row.get("signal", "")),
        )

    console.print()
    console.print(table)
    console.print(
        "[dim]Funding: 100=max bullish (crowded shorts). OI: 80+=capitulation/genuine trend. "
        "CONTRARIAN LONG = crowded short + high score.[/dim]"
    )
