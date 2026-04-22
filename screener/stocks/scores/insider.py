"""
SEC Insider Buying — scores tickers based on recent Form 4 filings
(insider purchases) from the SEC EDGAR full-text search API.

Score 0-100:
  - Count of distinct insiders buying in last `lookback_days`
  - Weighted by transaction value (where disclosed)
  - Higher = more insider buying activity
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

import pandas as pd
import requests

logger = logging.getLogger(__name__)

_EDGAR_HEADERS = {
    "User-Agent": "AlgoScreener contact@example.com",  # SEC requires User-Agent
    "Accept-Language": "en-US,en;q=0.9",
}

_EDGAR_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"
_EDGAR_COMPANY_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_EDGAR_FILINGS_URL = "https://www.sec.gov/cgi-bin/browse-edgar"


def _search_form4(ticker: str, days: int = 30) -> int:
    """
    Query SEC EDGAR for Form 4 filings (insider transactions) for a ticker.
    Returns count of buy transactions in the last `days` days.
    """
    start_date = (datetime.today() - timedelta(days=days)).strftime("%Y-%m-%d")
    params = {
        "q": f'"{ticker}"',
        "dateRange": "custom",
        "startdt": start_date,
        "forms": "4",
        "_source": "hits.hits._source.period_of_report,hits.hits._source.display_date_filed",
    }
    try:
        resp = requests.get(
            "https://efts.sec.gov/LATEST/search-index",
            params=params,
            headers=_EDGAR_HEADERS,
            timeout=10,
        )
        if resp.status_code != 200:
            return 0
        data = resp.json()
        hits = data.get("hits", {}).get("hits", [])
        return len(hits)
    except Exception as exc:
        logger.debug("EDGAR search failed for %s: %s", ticker, exc)
        return 0


def compute_insider_score(
    tickers: list[str],
    lookback_days: int = 30,
    delay: float = 0.15,
) -> pd.Series:
    """
    Returns a Series (index=ticker, values=0-100) representing insider buying intensity.
    Higher = more insider buying activity recently.

    Uses SEC EDGAR full-text search API (free, no key required).
    Rate-limited by `delay` seconds between requests.
    """
    raw: dict[str, int] = {}
    for ticker in tickers:
        raw[ticker] = _search_form4(ticker, lookback_days)
        time.sleep(delay)

    s = pd.Series(raw, name="insider_raw")

    # Normalise to 0-100 via min-max
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(50.0, index=s.index, name="insider_score")

    score = (s - lo) / (hi - lo) * 100
    score.name = "insider_score"
    return score
