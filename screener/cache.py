from __future__ import annotations

import os
import time
import logging
from datetime import datetime
import pandas as pd

logger = logging.getLogger(__name__)


class CacheManager:
    def __init__(self, cache_dir: str, ttl_hours: int = 24):
        self.cache_dir = cache_dir
        self.ttl_seconds = ttl_hours * 3600
        os.makedirs(cache_dir, exist_ok=True)

    def _path(self, key: str) -> str:
        date_str = datetime.now().strftime("%Y%m%d")
        return os.path.join(self.cache_dir, f"{key}_{date_str}.parquet")

    def get(self, key: str) -> pd.DataFrame | None:
        path = self._path(key)
        if not os.path.exists(path):
            return None
        age = time.time() - os.path.getmtime(path)
        if age > self.ttl_seconds:
            logger.debug("Cache expired for %s", key)
            return None
        try:
            df = pd.read_parquet(path)
            logger.debug("Cache hit for %s (%d rows)", key, len(df))
            return df
        except Exception as e:
            logger.warning("Cache read failed for %s: %s", key, e)
            return None

    def put(self, key: str, df: pd.DataFrame) -> None:
        path = self._path(key)
        try:
            df.to_parquet(path, index=True)
            logger.debug("Cached %s (%d rows) -> %s", key, len(df), path)
        except Exception as e:
            logger.warning("Cache write failed for %s: %s", key, e)

    def invalidate(self, key: str) -> None:
        path = self._path(key)
        if os.path.exists(path):
            os.remove(path)
            logger.debug("Invalidated cache: %s", path)
