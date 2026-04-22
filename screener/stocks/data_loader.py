import logging
import time
import warnings
import numpy as np
import pandas as pd
import yfinance as yf
from tqdm import tqdm

logger = logging.getLogger(__name__)

# Fields we need from each financial statement
INCOME_FIELDS = [
    "Total Revenue", "Cost Of Revenue", "Gross Profit",
    "Operating Income", "Net Income",
    "Selling General Administrative", "Selling General And Administration",
    "Depreciation And Amortization",
]
BALANCE_FIELDS = [
    "Total Assets", "Total Current Assets", "Total Current Liabilities",
    "Net PPE", "Accounts Receivable", "Net Receivables",
    "Long Term Debt", "Common Stock Equity", "Retained Earnings",
    "Ordinary Shares Number",
]
CASHFLOW_FIELDS = [
    "Operating Cash Flow", "Capital Expenditure", "Free Cash Flow",
    "Depreciation And Amortization",
]

# Aliases: some yfinance versions use different names
FIELD_ALIASES = {
    "Total Revenue": ["Total Revenue", "Revenue"],
    "Cost Of Revenue": ["Cost Of Revenue", "Cost of Goods Sold", "Reconciled Cost Of Revenue"],
    "Net Receivables": ["Net Receivables", "Accounts Receivable"],
    "Net PPE": ["Net PPE", "Property Plant Equipment Net", "Net Property Plant And Equipment"],
    "Operating Income": ["Operating Income", "EBIT", "Operating Revenue"],
    "Selling General Administrative": [
        "Selling General Administrative",
        "Selling General And Administration",
        "Selling And Marketing Expense",
    ],
    "Operating Cash Flow": ["Operating Cash Flow", "Total Cash From Operating Activities"],
    "Capital Expenditure": ["Capital Expenditure", "Capital Expenditures"],
    "Free Cash Flow": ["Free Cash Flow"],
    "Ordinary Shares Number": ["Ordinary Shares Number", "Share Issued"],
}


def _safe_get(df: pd.DataFrame, field: str, col_idx: int = 0):
    """Safely retrieve a field from a financial DataFrame column, trying aliases."""
    aliases = FIELD_ALIASES.get(field, [field])
    for alias in aliases:
        if alias in df.index:
            try:
                val = df.iloc[df.index.get_loc(alias), col_idx]
                if pd.notna(val):
                    return float(val)
            except Exception:
                continue
    return np.nan


def _extract_financials_for_ticker(ticker_obj) -> dict:
    """Extract two years of fundamental data for a single ticker."""
    row = {}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fin = ticker_obj.financials
            bs = ticker_obj.balance_sheet
            cf = ticker_obj.cashflow
            info = ticker_obj.info or {}

        if fin is None or fin.empty or bs is None or bs.empty:
            return row

        # Current year (col 0) and prior year (col 1)
        for label, stmt in [("inc", fin), ("bs", bs), ("cf", cf)]:
            if stmt is not None and not stmt.empty:
                row[f"{label}_cols"] = stmt.shape[1]

        # Income statement — current & prior year
        for field in INCOME_FIELDS:
            row[f"inc_t_{field}"] = _safe_get(fin, field, 0)
            if fin.shape[1] > 1:
                row[f"inc_p_{field}"] = _safe_get(fin, field, 1)

        # Balance sheet — current & prior year
        for field in BALANCE_FIELDS:
            row[f"bs_t_{field}"] = _safe_get(bs, field, 0)
            if bs.shape[1] > 1:
                row[f"bs_p_{field}"] = _safe_get(bs, field, 1)

        # Cash flow — current & prior year
        for field in CASHFLOW_FIELDS:
            row[f"cf_t_{field}"] = _safe_get(cf, field, 0)
            if cf.shape[1] > 1:
                row[f"cf_p_{field}"] = _safe_get(cf, field, 1)

        # Key info fields
        row["name"] = info.get("longName", info.get("shortName", ""))
        row["sector"] = info.get("sector", "")
        row["market_cap"] = info.get("marketCap", np.nan)
        row["enterprise_value"] = info.get("enterpriseValue", np.nan)
        row["shares_outstanding"] = info.get("sharesOutstanding", np.nan)
        row["price"] = info.get("currentPrice", info.get("regularMarketPrice", np.nan))
        row["book_value"] = info.get("bookValue", np.nan)

    except Exception as e:
        logger.debug("Error extracting fundamentals: %s", e)

    return row


def load_fundamentals(
    tickers: list[str],
    progress_cb=None,
) -> pd.DataFrame:
    """
    Fetch fundamental data for all tickers. Returns a DataFrame indexed by ticker.
    progress_cb(done, total, message) — optional Streamlit progress callback.
    """
    rows = {}
    total = len(tickers)
    for i, ticker in enumerate(tqdm(tickers, desc="Loading fundamentals", unit="ticker")):
        try:
            obj = yf.Ticker(ticker)
            rows[ticker] = _extract_financials_for_ticker(obj)
        except Exception as e:
            logger.debug("Skipping %s: %s", ticker, e)
        time.sleep(0.05)  # gentle pacing
        if progress_cb:
            try:
                progress_cb(i + 1, total, f"Fundamentals: {ticker} ({i+1}/{total})")
            except Exception:
                pass

    df = pd.DataFrame.from_dict(rows, orient="index")
    df.index.name = "ticker"
    logger.info("Loaded fundamentals for %d/%d tickers", df.shape[0], len(tickers))
    return df


def load_prices(
    tickers: list[str],
    period: str = "13mo",
    batch_size: int = 50,
    progress_cb=None,
) -> pd.DataFrame:
    """
    Fetch OHLCV price history for all tickers.
    Returns a DataFrame with MultiIndex columns (field, ticker).
    progress_cb(done, total, message) — optional Streamlit progress callback.
    """
    all_data = []
    batches = [tickers[i:i + batch_size] for i in range(0, len(tickers), batch_size)]
    total_batches = len(batches)

    for bi, batch in enumerate(tqdm(batches, desc="Loading prices", unit="batch")):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                data = yf.download(
                    batch,
                    period=period,
                    auto_adjust=True,
                    progress=False,
                    threads=True,
                )
            if not data.empty:
                all_data.append(data)
        except Exception as e:
            logger.warning("Price batch failed: %s", e)
        time.sleep(0.5)
        if progress_cb:
            try:
                progress_cb(bi + 1, total_batches, f"Prices: batch {bi+1}/{total_batches}")
            except Exception:
                pass

    if not all_data:
        return pd.DataFrame()

    combined = pd.concat(all_data, axis=1)
    # Remove duplicate columns (can happen at batch boundaries)
    combined = combined.loc[:, ~combined.columns.duplicated()]
    logger.info("Loaded price data: %s", combined.shape)
    return combined
