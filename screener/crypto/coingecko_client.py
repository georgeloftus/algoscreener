from __future__ import annotations

import logging
import time
import requests
import pandas as pd

logger = logging.getLogger(__name__)


class CoinGeckoClient:
    def __init__(self, base_url: str, delay_s: float = 1.2):
        self.base_url = base_url.rstrip("/")
        self.delay_s = delay_s
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def _get(self, path: str, params: dict = None) -> dict | list:
        url = f"{self.base_url}{path}"
        for attempt in range(3):
            try:
                resp = self.session.get(url, params=params, timeout=15)
                if resp.status_code == 429:
                    logger.warning("CoinGecko rate limited, waiting 60s...")
                    time.sleep(60)
                    continue
                resp.raise_for_status()
                time.sleep(self.delay_s)
                return resp.json()
            except requests.RequestException as e:
                logger.warning("CoinGecko request failed (attempt %d): %s", attempt + 1, e)
                time.sleep(5 * (attempt + 1))
        return {}

    def get_top_coins(self, limit: int = 150) -> pd.DataFrame:
        """Fetch top N coins by market cap. Returns DataFrame."""
        rows = []
        per_page = 250
        pages = (limit + per_page - 1) // per_page

        for page in range(1, pages + 1):
            data = self._get("/coins/markets", params={
                "vs_currency": "usd",
                "order": "market_cap_desc",
                "per_page": min(per_page, limit - len(rows)),
                "page": page,
                "price_change_percentage": "1h,24h,7d,30d",
            })
            if not data:
                break
            rows.extend(data)
            if len(rows) >= limit:
                break

        df = pd.DataFrame(rows)
        if df.empty:
            return df

        keep = [
            "id", "symbol", "name", "current_price", "market_cap",
            "total_volume", "price_change_percentage_24h",
            "price_change_percentage_1h_in_currency",
            "price_change_percentage_7d_in_currency",
            "price_change_percentage_30d_in_currency",
        ]
        available = [c for c in keep if c in df.columns]
        df = df[available].copy()
        df["symbol"] = df["symbol"].str.upper()
        logger.info("CoinGecko: fetched %d coins", len(df))
        return df

    def get_ohlcv(self, coin_id: str, days: int = 30) -> pd.DataFrame:
        """Fetch OHLCV data for a coin."""
        data = self._get(f"/coins/{coin_id}/ohlc", params={"vs_currency": "usd", "days": days})
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data, columns=["timestamp", "open", "high", "low", "close"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df.set_index("timestamp", inplace=True)
        return df
