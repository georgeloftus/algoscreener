"""
Short Interest & Squeeze Score — scrapes Finviz for short float %
and computes a squeeze score combining short interest with QVM signal strength.

squeeze_score (0-100):
  High short float (crowded shorts) + strong composite = squeeze candidate.
"""
from __future__ import annotations

import logging
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_FINVIZ_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
    "Referer": "https://finviz.com/",
}

_FINVIZ_URL = "https://finviz.com/quote.ashx?t={ticker}"


def _fetch_short_float(ticker: str) -> float | None:
    """
    Scrape Finviz quote page for 'Short Float' field.
    Returns float percentage (e.g. 12.5 for 12.5%) or None.
    """
    url = _FINVIZ_URL.format(ticker=ticker.replace(".", "-"))
    try:
        resp = requests.get(url, headers=_FINVIZ_HEADERS, timeout=10)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        # Finviz uses a table with label/value pairs
        cells = soup.find_all("td", class_="snapshot-td2-cp")
        labels = soup.find_all("td", class_="snapshot-td2")
        for label, value in zip(labels, cells):
            if "Short Float" in label.get_text():
                text = value.get_text(strip=True).replace("%", "").replace("-", "")
                try:
                    return float(text)
                except ValueError:
                    return None
        return None
    except Exception as exc:
        logger.debug("Finviz fetch failed for %s: %s", ticker, exc)
        return None


def compute_short_interest(
    tickers: list[str],
    composite_scores: pd.Series | None = None,
    delay: float = 0.3,
) -> pd.DataFrame:
    """
    Returns DataFrame indexed by ticker with columns:
      - short_float      (% of float sold short, e.g. 15.2)
      - squeeze_score    (0-100: high short% + strong composite = high score)

    composite_scores: optional Series (index=ticker) of QVM composite 0-100.
    """
    short_data: dict[str, float | None] = {}

    for ticker in tickers:
        short_data[ticker] = _fetch_short_float(ticker)
        time.sleep(delay)

    sf = pd.Series(short_data, name="short_float")

    # Normalise short_float to 0-100 (higher short% → higher score)
    sf_clean = sf.fillna(0.0)
    lo, hi = sf_clean.min(), sf_clean.max()
    if hi > lo:
        sf_norm = (sf_clean - lo) / (hi - lo) * 100
    else:
        sf_norm = pd.Series(50.0, index=sf_clean.index)

    # Blend with composite score if provided
    if composite_scores is not None:
        comp = composite_scores.reindex(sf.index).fillna(50.0)
        squeeze = 0.6 * sf_norm + 0.4 * comp
    else:
        squeeze = sf_norm

    out = pd.DataFrame({
        "short_float": sf,
        "squeeze_score": squeeze.round(1),
    })
    out.index.name = "ticker"
    return out
