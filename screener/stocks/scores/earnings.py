"""
Earnings Calendar — flags stocks with earnings within N days.
Uses yfinance .calendar for upcoming earnings date.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


def compute_earnings_proximity(
    tickers: list[str],
    warning_days: int = 5,
) -> pd.DataFrame:
    """
    Returns a DataFrame indexed by ticker with columns:
      - days_to_earnings  (int or NaN)
      - earnings_flag     ('EARNINGS_SOON', 'OK', or 'UNKNOWN')

    'EARNINGS_SOON' = earnings within `warning_days` calendar days.
    """
    rows: dict[str, dict] = {}
    today = datetime.today().date()

    for ticker in tickers:
        try:
            t = yf.Ticker(ticker)
            cal = t.calendar  # dict or DataFrame depending on yfinance version
            earn_date = None

            if cal is None:
                pass
            elif isinstance(cal, dict):
                # Newer yfinance returns dict with 'Earnings Date' key
                ed = cal.get("Earnings Date")
                if ed is not None:
                    if isinstance(ed, (list, tuple)) and len(ed) > 0:
                        ed = ed[0]
                    if hasattr(ed, "date"):
                        earn_date = ed.date()
                    elif isinstance(ed, str):
                        try:
                            earn_date = datetime.strptime(ed, "%Y-%m-%d").date()
                        except ValueError:
                            pass
            elif isinstance(cal, pd.DataFrame):
                # Older yfinance returns DataFrame with columns as dates
                if "Earnings Date" in cal.index:
                    val = cal.loc["Earnings Date"]
                    if hasattr(val, "iloc"):
                        val = val.iloc[0]
                    if hasattr(val, "date"):
                        earn_date = val.date()

            if earn_date is not None and earn_date >= today:
                days = (earn_date - today).days
                flag = "EARNINGS_SOON" if days <= warning_days else "OK"
            else:
                days = None
                flag = "UNKNOWN"

            rows[ticker] = {"days_to_earnings": days, "earnings_flag": flag}
        except Exception as exc:
            logger.debug("earnings fetch failed for %s: %s", ticker, exc)
            rows[ticker] = {"days_to_earnings": None, "earnings_flag": "UNKNOWN"}

    df = pd.DataFrame.from_dict(rows, orient="index")
    df.index.name = "ticker"
    return df
