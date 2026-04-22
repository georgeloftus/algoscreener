from __future__ import annotations

import io
import logging
import requests
import pandas as pd

logger = logging.getLogger(__name__)

# Browser-like headers — Wikipedia and other sites block the default urllib UA
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-GB,en;q=0.9",
}

WIKIPEDIA_URLS = {
    "sp500":   "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
    "sp400":   "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
    "sp600":   "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
    "ftse100": "https://en.wikipedia.org/wiki/FTSE_100_index",
    "ftse250": "https://en.wikipedia.org/wiki/FTSE_250_Index",
}

UK_SUFFIX = ".L"


def _html_to_tables(url: str) -> list[pd.DataFrame]:
    """Fetch a Wikipedia page with a real browser UA and return all tables."""
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=20)
        resp.raise_for_status()
        return pd.read_html(io.StringIO(resp.text))
    except Exception as e:
        logger.warning("Failed to fetch tables from %s: %s", url, e)
        return []


def _fetch_tickers_from_url(url: str) -> list[str]:
    """Fetch S&P tickers — looks for a table with id='constituents'."""
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=20)
        resp.raise_for_status()
        # Try constituents table first, fall back to first table
        try:
            tables = pd.read_html(io.StringIO(resp.text), attrs={"id": "constituents"})
        except Exception:
            tables = pd.read_html(io.StringIO(resp.text))
        if not tables:
            return []
        df = tables[0]
        col = next(
            (c for c in df.columns if "ticker" in str(c).lower() or "symbol" in str(c).lower()),
            df.columns[0],
        )
        tickers = df[col].astype(str).str.strip().str.replace(".", "-", regex=False).tolist()
        return [t for t in tickers if t and t != "nan"]
    except Exception as e:
        logger.warning("Failed to fetch S&P tickers from %s: %s", url, e)
        return []


def _fetch_ftse_tickers(url: str) -> list[str]:
    """
    Fetch FTSE tickers from Wikipedia using a real browser UA.
    FTSE tables use 'EPIC' or 'Ticker' column. Appends '.L' suffix for yfinance.
    """
    all_tables = _html_to_tables(url)
    if not all_tables:
        return []

    df = None
    for t in all_tables:
        cols_lower = [str(c).lower() for c in t.columns]
        if any(k in cols_lower for k in ["epic", "ticker", "symbol"]):
            df = t
            break
    if df is None:
        df = all_tables[0]

    col = next(
        (c for c in df.columns if str(c).lower() in ("epic", "ticker", "symbol")),
        df.columns[0],
    )
    raw = df[col].astype(str).str.strip().tolist()
    tickers = []
    for t in raw:
        clean = t.strip()
        if clean and clean.lower() not in ("nan", "epic", "ticker", "symbol") and 1 <= len(clean) <= 6:
            tickers.append(clean + UK_SUFFIX)
    logger.info("Fetched %d FTSE tickers from %s", len(tickers), url)
    return tickers


def fetch_universe(universe: str = "sp500") -> list[str]:
    """
    Returns a deduplicated list of tickers for the given universe.
    universe: "sp500" | "sp1500" | "ftse100" | "ftse350"
    Raises RuntimeError if too few tickers are returned (likely a parse failure).
    """
    if universe == "sp500":
        keys, fetcher, min_expected = ["sp500"], _fetch_tickers_from_url, 400
    elif universe == "sp1500":
        keys, fetcher, min_expected = ["sp500", "sp400", "sp600"], _fetch_tickers_from_url, 1000
    elif universe == "ftse100":
        keys, fetcher, min_expected = ["ftse100"], _fetch_ftse_tickers, 80
    elif universe == "ftse350":
        keys, fetcher, min_expected = ["ftse100", "ftse250"], _fetch_ftse_tickers, 250
    else:
        keys, fetcher, min_expected = ["sp500"], _fetch_tickers_from_url, 400

    all_tickers: list[str] = []
    for key in keys:
        tickers = fetcher(WIKIPEDIA_URLS[key])
        logger.info("Fetched %d tickers from %s", len(tickers), key)
        all_tickers.extend(tickers)

    unique = list(dict.fromkeys(all_tickers))

    if len(unique) < min_expected:
        raise RuntimeError(
            f"Universe '{universe}' returned only {len(unique)} tickers "
            f"(expected ≥{min_expected}). Wikipedia fetch may have failed."
        )

    logger.info("Total universe: %d unique tickers", len(unique))
    return unique
