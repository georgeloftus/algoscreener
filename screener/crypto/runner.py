from __future__ import annotations

import logging
import time
import pandas as pd
from tqdm import tqdm
from rich.console import Console

from config import Config
from screener.cache import CacheManager
from screener.crypto.coingecko_client import CoinGeckoClient
from screener.crypto.binance_client import BinanceClient
from screener.crypto.signals.funding_rate import compute_funding_signal
from screener.crypto.signals.oi_divergence import compute_oi_divergence
from screener.crypto.signals.momentum import compute_mtf_momentum
from screener.crypto.signals.volume_trend import compute_volume_trend
from screener.crypto.scorer import build_crypto_results

logger = logging.getLogger(__name__)
console = Console()


def run_crypto(config: Config, top_n: int = 20, refresh: bool = False) -> pd.DataFrame:
    cache = CacheManager(config.cache_dir, config.cache_ttl_hours)
    cg = CoinGeckoClient(config.coingecko_url, config.coingecko_delay_s)
    bn = BinanceClient(config.binance_futures_url, config.binance_spot_url)

    # --- Coin universe (CoinGecko) ---
    console.print("[bold magenta]\\[Crypto][/] Fetching top coins from CoinGecko...")
    if refresh:
        cache.invalidate("crypto_coingecko")
    coins_df = cache.get("crypto_coingecko")
    if coins_df is None:
        coins_df = cg.get_top_coins(config.crypto_universe_size)
        if not coins_df.empty:
            cache.put("crypto_coingecko", coins_df)

    if coins_df.empty:
        console.print("[red]\\[Crypto] Failed to fetch coin data[/]")
        return pd.DataFrame()

    console.print(f"[bold magenta]\\[Crypto][/] {len(coins_df)} coins loaded")

    # --- Binance futures universe ---
    console.print("[bold magenta]\\[Crypto][/] Fetching Binance funding rates...")
    if refresh:
        cache.invalidate("crypto_funding")
    funding_df = cache.get("crypto_funding")
    if funding_df is None:
        funding_df = bn.get_funding_rates()
        if not funding_df.empty:
            cache.put("crypto_funding", funding_df)

    # --- Cross-reference CoinGecko symbols with Binance futures ---
    cg_symbols = set(coins_df["symbol"].str.upper().tolist() if "symbol" in coins_df.columns else [])
    binance_symbols = set(funding_df.index.tolist()) if not funding_df.empty else set()
    # Match: BTCUSDT in Binance, BTC in CoinGecko
    matched_symbols = {
        sym for sym in binance_symbols
        if sym.replace("USDT", "") in cg_symbols
    }
    console.print(f"[bold magenta]\\[Crypto][/] {len(matched_symbols)} coins with Binance futures data")

    # --- Per-symbol OI and klines data ---
    console.print("[bold magenta]\\[Crypto][/] Fetching OI history and klines (may take a minute)...")

    oi_cache_key = "crypto_oi_histories"
    if refresh:
        cache.invalidate(oi_cache_key)
    oi_cached = cache.get(oi_cache_key)

    oi_histories: dict[str, pd.DataFrame] = {}
    klines_1d: dict[str, pd.DataFrame] = {}

    if oi_cached is not None:
        # Reconstruct dict from stored wide DataFrame
        for sym in oi_cached.columns.get_level_values(0).unique():
            oi_histories[sym] = oi_cached[sym]
    else:
        # Fetch per symbol — limit to top 60 by market cap to control API calls
        symbols_to_fetch = sorted(
            matched_symbols,
            key=lambda s: (
                coins_df[coins_df["symbol"].str.upper() == s.replace("USDT", "")]["market_cap"].values[0]
                if len(coins_df[coins_df["symbol"].str.upper() == s.replace("USDT", "")]) > 0 else 0
            ),
            reverse=True,
        )[:60]

        for sym in tqdm(symbols_to_fetch, desc="Fetching OI + klines", unit="coin"):
            oi_df = bn.get_open_interest_history(sym, period="1h", limit=48)
            if not oi_df.empty:
                oi_histories[sym] = oi_df

            kline_df = bn.get_klines(sym, interval="1d", limit=90, use_futures=True)
            if not kline_df.empty:
                klines_1d[sym] = kline_df

            time.sleep(0.1)  # gentle pacing

        # Cache OI data
        if oi_histories:
            try:
                combined_oi = pd.concat(oi_histories, axis=1)
                cache.put(oi_cache_key, combined_oi)
            except Exception:
                pass  # non-critical

    # --- Compute signals ---
    console.print("[bold magenta]\\[Crypto][/] Computing signals...")

    funding_signal = compute_funding_signal(funding_df) if not funding_df.empty else pd.Series(dtype=float)

    price_changes = pd.Series(dtype=float)
    if not coins_df.empty and "symbol" in coins_df.columns and "price_change_percentage_24h" in coins_df.columns:
        price_changes_cg = coins_df.set_index("symbol")["price_change_percentage_24h"]
        # Map to USDT pairs for OI divergence
        price_changes = pd.Series({
            sym: price_changes_cg.get(sym.replace("USDT", ""), 0.0)
            for sym in oi_histories.keys()
        })

    oi_signal = compute_oi_divergence(oi_histories, price_changes)
    momentum_signal = compute_mtf_momentum(coins_df)
    volume_signal = compute_volume_trend(coins_df, klines=klines_1d if klines_1d else None)

    # --- Score and rank ---
    results = build_crypto_results(
        coins_df, funding_signal, oi_signal, momentum_signal, volume_signal, funding_df, config
    )

    console.print(f"[bold magenta]\\[Crypto][/] Scored {len(results)} coins. Returning top {top_n}.")
    return results.head(top_n)
