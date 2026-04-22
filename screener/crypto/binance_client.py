from __future__ import annotations

import logging
import time
import requests
import pandas as pd

logger = logging.getLogger(__name__)


class BinanceClient:
    def __init__(self, futures_url: str, spot_url: str):
        self.futures_url = futures_url.rstrip("/")
        self.spot_url = spot_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def _get(self, base_url: str, path: str, params: dict = None) -> dict | list:
        url = f"{base_url}{path}"
        for attempt in range(3):
            try:
                resp = self.session.get(url, params=params, timeout=15)
                if resp.status_code == 429 or resp.status_code == 418:
                    wait = int(resp.headers.get("Retry-After", 30))
                    logger.warning("Binance rate limited, waiting %ds...", wait)
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as e:
                logger.debug("Binance request failed (attempt %d): %s", attempt + 1, e)
                time.sleep(2 * (attempt + 1))
        return {}

    def get_futures_symbols(self) -> set[str]:
        """Return set of all active USDT perpetual futures symbols."""
        data = self._get(self.futures_url, "/fapi/v1/exchangeInfo")
        if not data or "symbols" not in data:
            return set()
        return {
            s["symbol"]
            for s in data["symbols"]
            if s.get("contractType") == "PERPETUAL"
            and s.get("quoteAsset") == "USDT"
            and s.get("status") == "TRADING"
        }

    def get_funding_rates(self) -> pd.DataFrame:
        """Fetch current funding rate for all perpetual contracts."""
        data = self._get(self.futures_url, "/fapi/v1/premiumIndex")
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df = df[df["symbol"].str.endswith("USDT")]
        df["lastFundingRate"] = pd.to_numeric(df["lastFundingRate"], errors="coerce")
        df["markPrice"] = pd.to_numeric(df["markPrice"], errors="coerce")
        df.set_index("symbol", inplace=True)
        logger.info("Binance: fetched funding rates for %d symbols", len(df))
        return df

    def get_open_interest(self, symbol: str) -> float | None:
        """Fetch current open interest for a symbol."""
        data = self._get(self.futures_url, "/fapi/v1/openInterest", {"symbol": symbol})
        if not data:
            return None
        try:
            return float(data["openInterest"])
        except (KeyError, ValueError):
            return None

    def get_open_interest_history(self, symbol: str, period: str = "1h", limit: int = 48) -> pd.DataFrame:
        """Fetch historical open interest (up to 48 hours of hourly data)."""
        data = self._get(self.futures_url, "/futures/data/openInterestHist", {
            "symbol": symbol,
            "period": period,
            "limit": limit,
        })
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df["sumOpenInterest"] = pd.to_numeric(df["sumOpenInterest"], errors="coerce")
        df["sumOpenInterestValue"] = pd.to_numeric(df["sumOpenInterestValue"], errors="coerce")
        df.set_index("timestamp", inplace=True)
        return df

    def get_klines(self, symbol: str, interval: str = "1d", limit: int = 365,
                   use_futures: bool = False) -> pd.DataFrame:
        """Fetch OHLCV klines for a symbol."""
        base = self.futures_url if use_futures else self.spot_url
        path = "/fapi/v1/klines" if use_futures else "/api/v3/klines"
        data = self._get(base, path, {"symbol": symbol, "interval": interval, "limit": limit})
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data, columns=[
            "open_time", "open", "high", "low", "close", "volume",
            "close_time", "quote_vol", "trades", "taker_buy_base",
            "taker_buy_quote", "ignore",
        ])
        df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms")
        df.set_index("timestamp", inplace=True)
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        return df[["open", "high", "low", "close", "volume"]]

    def get_long_short_ratio(self, symbol: str, period: str = "1h", limit: int = 24) -> pd.DataFrame:
        """Fetch global long/short account ratio."""
        data = self._get(self.futures_url, "/futures/data/globalLongShortAccountRatio", {
            "symbol": symbol,
            "period": period,
            "limit": limit,
        })
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df["longShortRatio"] = pd.to_numeric(df["longShortRatio"], errors="coerce")
        df.set_index("timestamp", inplace=True)
        return df
