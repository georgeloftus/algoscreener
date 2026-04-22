"""
Backtesting — uses already-cached 13-month price history to simulate
forward returns by signal tier.

Given a results DataFrame (from scorer) and a price history DataFrame,
this module computes:
  - 1-month and 3-month forward returns for each ticker
  - Average returns grouped by signal (STRONG BUY / BUY / WATCH / AVOID)
  - Win rate (% of trades that made >0%)
  - Max drawdown proxy (worst 1m return in the cohort)
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def run_backtest(
    prices: pd.DataFrame,
    results_df: pd.DataFrame,
    forward_months: list[int] | None = None,
) -> dict:
    """
    Simulate forward returns using historical price data.

    Parameters
    ----------
    prices : pd.DataFrame
        Multi-level or single-level Close prices, index=dates, columns=tickers.
        Typically the output of yf.download() with at least 13 months of data.
    results_df : pd.DataFrame
        Output from build_stock_results(), indexed by ticker, must have 'signal' column.
    forward_months : list of ints
        Which forward windows to compute (default [1, 3]).

    Returns
    -------
    dict with keys:
        'summary'    : DataFrame — per-signal-tier avg return, win rate, count
        'detail'     : DataFrame — per-ticker returns
        'available_months' : list of int computed
    """
    if forward_months is None:
        forward_months = [1, 3]

    # Normalise prices to a simple ticker → Series dict
    if isinstance(prices.columns, pd.MultiIndex):
        # yf.download multi-ticker returns MultiIndex (metric, ticker)
        if "Close" in prices.columns.get_level_values(0):
            close = prices["Close"]
        elif "Adj Close" in prices.columns.get_level_values(0):
            close = prices["Adj Close"]
        else:
            close = prices.xs(prices.columns.get_level_values(0)[0], axis=1, level=0)
    else:
        close = prices

    # We'll compute returns from the most recent available date backwards
    # to simulate "if I ran the screener N months ago, what would I have made?"
    if close.empty:
        return {"summary": pd.DataFrame(), "detail": pd.DataFrame(), "available_months": []}

    close = close.sort_index()
    dates = close.index

    tickers_in_results = results_df.index.tolist()
    available_tickers = [t for t in tickers_in_results if t in close.columns]

    if not available_tickers:
        logger.warning("No price data found for any screener tickers.")
        return {"summary": pd.DataFrame(), "detail": pd.DataFrame(), "available_months": []}

    # Use the earliest available date as the "entry" point
    # and compute returns at 1m / 3m forward
    entry_date = dates[0]
    detail_rows = []

    for ticker in available_tickers:
        series = close[ticker].dropna()
        if series.empty:
            continue

        entry_price = series.iloc[0]
        signal = results_df.loc[ticker, "signal"] if ticker in results_df.index else "UNKNOWN"

        row = {"ticker": ticker, "signal": signal, "entry_price": entry_price}

        for months in forward_months:
            # Approximate trading days for N months
            target_days = months * 21
            if len(series) > target_days:
                exit_price = series.iloc[target_days]
                fwd_return = (exit_price - entry_price) / entry_price * 100
                row[f"return_{months}m_pct"] = round(fwd_return, 2)
            else:
                row[f"return_{months}m_pct"] = None

        detail_rows.append(row)

    if not detail_rows:
        return {"summary": pd.DataFrame(), "detail": pd.DataFrame(), "available_months": forward_months}

    detail = pd.DataFrame(detail_rows).set_index("ticker")

    # Summary by signal
    summary_rows = []
    for signal_tier in ["STRONG BUY", "BUY", "WATCH", "AVOID"]:
        cohort = detail[detail["signal"] == signal_tier]
        if cohort.empty:
            continue
        s_row = {"signal": signal_tier, "count": len(cohort)}
        for months in forward_months:
            col = f"return_{months}m_pct"
            if col in cohort.columns:
                valid = cohort[col].dropna()
                if not valid.empty:
                    s_row[f"avg_return_{months}m"] = round(valid.mean(), 2)
                    s_row[f"win_rate_{months}m"] = round((valid > 0).sum() / len(valid) * 100, 1)
                    s_row[f"worst_{months}m"] = round(valid.min(), 2)
                    s_row[f"best_{months}m"] = round(valid.max(), 2)
        summary_rows.append(s_row)

    summary = pd.DataFrame(summary_rows).set_index("signal") if summary_rows else pd.DataFrame()

    return {
        "summary": summary,
        "detail": detail,
        "available_months": forward_months,
    }
