import logging
import pandas as pd
from rich.console import Console

from config import Config
from screener.cache import CacheManager
from screener.stocks.universe import fetch_universe
from screener.stocks.data_loader import load_fundamentals, load_prices
from screener.stocks.scores.beneish import compute_mscore
from screener.stocks.scores.piotroski import compute_fscore
from screener.stocks.scores.value import compute_composite_value
from screener.stocks.scores.momentum import compute_momentum
from screener.stocks.scorer import build_stock_results

logger = logging.getLogger(__name__)
console = Console()


def run_stocks(config: Config, top_n: int = 20, refresh: bool = False, progress_cb=None) -> pd.DataFrame:
    """
    progress_cb(done, total, message) — called during slow fetch steps.
    Used by the Streamlit UI to show a live progress bar.
    """
    cache = CacheManager(config.cache_dir, config.cache_ttl_hours)

    # --- Universe ---
    console.print("[bold cyan]\\[Stocks][/] Fetching universe...")
    if refresh:
        cache.invalidate("stocks_universe")
    tickers_df = cache.get("stocks_universe")
    if tickers_df is None:
        tickers = fetch_universe(config.stock_universe)
        tickers_df = pd.DataFrame({"ticker": tickers})
        cache.put("stocks_universe", tickers_df)
    tickers = tickers_df["ticker"].tolist()
    console.print(f"[bold cyan]\\[Stocks][/] Universe: {len(tickers)} tickers")

    # --- Fundamentals ---
    console.print("[bold cyan]\\[Stocks][/] Loading fundamental data (this may take a few minutes)...")
    if refresh:
        cache.invalidate("stocks_fundamentals")
    df_fund = cache.get("stocks_fundamentals")
    if df_fund is None:
        df_fund = load_fundamentals(tickers, progress_cb=progress_cb)
        cache.put("stocks_fundamentals", df_fund)
    console.print(f"[bold cyan]\\[Stocks][/] Fundamentals loaded: {len(df_fund)} tickers")

    # --- Prices ---
    console.print("[bold cyan]\\[Stocks][/] Loading price history...")
    if refresh:
        cache.invalidate("stocks_prices")
    df_prices = cache.get("stocks_prices")
    if df_prices is None:
        df_prices = load_prices(tickers, batch_size=config.yfinance_batch_size, progress_cb=progress_cb)
        if not df_prices.empty:
            cache.put("stocks_prices", df_prices)
    console.print(f"[bold cyan]\\[Stocks][/] Prices loaded")

    # --- Scoring ---
    console.print("[bold cyan]\\[Stocks][/] Computing scores...")

    m_score = compute_mscore(df_fund)
    f_score = compute_fscore(df_fund)
    value_df = compute_composite_value(df_fund)

    if not df_prices.empty:
        if isinstance(df_prices.columns, pd.MultiIndex):
            close = df_prices["Close"] if "Close" in df_prices.columns.get_level_values(0) else pd.DataFrame()
        else:
            close = df_prices
        momentum = compute_momentum(close)
    else:
        momentum = pd.Series(dtype=float)

    results = build_stock_results(
        df_fund, m_score, f_score, value_df, momentum, config
    )

    console.print(f"[bold cyan]\\[Stocks][/] Scored {len(results)} tickers. Returning top {top_n}.")
    return results.head(top_n)
