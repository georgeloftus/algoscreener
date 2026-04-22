from dataclasses import dataclass, field
import os
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    # Paths
    cache_dir: str = "cache"
    output_dir: str = "output"
    cache_ttl_hours: int = 24

    # Stock settings
    stock_universe: str = "sp500"  # "sp500" | "sp1500"
    stock_top_n: int = 20
    stock_min_fscore: int = 5
    stock_mscore_threshold: float = -1.78  # above this = manipulation flag
    stock_weights: dict = field(default_factory=lambda: {
        "fscore": 0.30,
        "value": 0.35,
        "momentum": 0.25,
        "mscore_penalty": 0.10,
    })

    # Crypto settings
    crypto_universe_size: int = 150  # top N coins from CoinGecko
    crypto_top_n: int = 20
    crypto_weights: dict = field(default_factory=lambda: {
        "funding": 0.30,
        "oi_divergence": 0.20,
        "momentum": 0.30,
        "volume": 0.20,
    })

    # Binance URLs
    binance_futures_url: str = "https://fapi.binance.com"
    binance_spot_url: str = "https://api.binance.com"

    # CoinGecko URL
    coingecko_url: str = "https://api.coingecko.com/api/v3"

    # Rate limiting
    coingecko_delay_s: float = 1.2  # seconds between CoinGecko calls
    yfinance_batch_size: int = 50   # tickers per yfinance batch download

    # VIX macro filter
    vix_high_threshold: float = 25.0
    vix_extreme_threshold: float = 35.0
    vix_high_multiplier: float = 0.70     # reduce position sizes 30%
    vix_extreme_multiplier: float = 0.50  # reduce position sizes 50%

    # Insider buying
    insider_lookback_days: int = 30

    # Alerts
    alerts_path: str = "alerts.json"


def load_config() -> Config:
    cfg = Config()
    cfg.cache_dir = os.getenv("CACHE_DIR", cfg.cache_dir)
    cfg.output_dir = os.getenv("OUTPUT_DIR", cfg.output_dir)
    cfg.cache_ttl_hours = int(os.getenv("CACHE_TTL_HOURS", cfg.cache_ttl_hours))
    cfg.stock_universe = os.getenv("STOCK_UNIVERSE", cfg.stock_universe)
    cfg.crypto_universe_size = int(os.getenv("CRYPTO_UNIVERSE_SIZE", cfg.crypto_universe_size))
    return cfg
