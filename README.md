# 📊 Algo Screener

A free, open-source stock and crypto screener that tells you **what to invest in and how much** — using quantitative signals, not gut feel.

![Python](https://img.shields.io/badge/python-3.9+-blue) ![Streamlit](https://img.shields.io/badge/streamlit-1.30+-red) ![License](https://img.shields.io/badge/license-MIT-green)

---

## What it does

Runs every morning in ~3 minutes. Shows you a ranked list of opportunities with specific entry prices, stop losses, and targets — and explains *why* each pick was selected.

**Stocks** — Quality, Value & Momentum (QVM)
- Piotroski F-Score (9-point financial health check)
- Beneish M-Score (earnings manipulation / fraud filter)
- Composite Value ranking (EV/EBIT, P/FCF, P/B, P/S)
- 12-1 month momentum (skips last month to avoid reversal noise)

**Crypto** — Derivatives signals
- Funding rate (negative = shorts overcrowded = contrarian long)
- Open Interest divergence (price down + OI falling = capitulation)
- Multi-timeframe momentum (1h / 24h / 7d / 30d weighted)
- Volume trend (expansion vs 20-period average)

---

## What you see

Each pick card shows:

```
📈 AAPL   Apple Inc             [STRONG BUY]

  INVEST      ENTRY (Market)   STOP LOSS    TARGET     RISK:REWARD
  £90         £182.50          £168.00      £210.00    1:1.9

  WHY THIS PICK
  • F-Score 8/9 — excellent financial health
  • No fraud flag — M-Score −2.41
  • Value rank 74/100 — cheap (EV/EBIT 18.2x · P/FCF 22.1x)
  • 12-month momentum +28.4% — strong uptrend
```

Plus:
- Portfolio allocation donut chart
- Worst-case loss if all stops trigger
- VIX macro filter (auto-reduces position sizes in high volatility)
- UK ISA mode (FTSE 100/250 + S&P 500/1500, ISA-eligible only)
- Progress bar during data fetch

---

## Quickstart

```bash
git clone https://github.com/YOUR_USERNAME/algo-screener.git
cd algo-screener
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501, set your budget, pick a universe, click **Run Screener**.

**First run takes 2–15 minutes** (fetching data for hundreds of stocks). Results are cached for 24 hours — subsequent runs are instant.

---

## Data sources

All free, no API keys required:

| Source | Used for |
|--------|----------|
| [yfinance](https://github.com/ranaroussi/yfinance) | Stock fundamentals, prices, VIX |
| [CoinGecko API](https://www.coingecko.com/en/api) | Crypto market data (top coins) |
| [Binance Futures API](https://fapi.binance.com) | Funding rates, open interest, klines |
| [Wikipedia](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) | S&P 500/400/600, FTSE 100/250 tickers |
| [SEC EDGAR](https://efts.sec.gov) | Insider buying (Form 4 filings) |

---

## Configuration

Edit `config.py` to change defaults — universe size, signal weights, VIX thresholds, cache TTL.

For email price alerts, set environment variables:
```
ALERT_EMAIL_FROM=you@gmail.com
ALERT_EMAIL_TO=notify@example.com
ALERT_EMAIL_PASSWORD=your_gmail_app_password
```

---

## Universe options

| Option | Stocks | First run |
|--------|--------|-----------|
| FTSE 100 | ~100 UK stocks | ~3 min |
| FTSE 350 | ~350 UK stocks | ~8 min |
| S&P 500 | ~500 US stocks | ~12 min |
| S&P 1500 | ~1500 US stocks | ~35 min |

---

## Signals explained

### Stock signals
| Signal | Meaning |
|--------|---------|
| **STRONG BUY** | F-Score ≥ 7 + high value rank + positive momentum + no fraud flag |
| **BUY** | F-Score ≥ 5 + reasonable value + some momentum |
| **WATCH** | Mixed signals — monitor but don't trade |
| **AVOID** | Weak fundamentals or fraud flag triggered |

### Crypto signals
| Signal | Meaning |
|--------|---------|
| **STRONG LONG** | All four signals aligned bullish |
| **CONTRARIAN LONG** | Funding rate extreme negative — shorts being squeezed |
| **LONG** | 2–3 signals positive |
| **WATCH / NEUTRAL** | No clear edge |

---

## Position sizing

- 🟢 High conviction (STRONG BUY / STRONG LONG): **18% of budget**
- 🟩 Medium conviction (BUY / LONG): **12% of budget**
- 💵 Cash reserve: **25% always held back**
- ⚠️ VIX filter: position sizes auto-reduced 30–50% when volatility is extreme

---

## Disclaimer

**This is not financial advice.** This tool generates suggestions based on quantitative signals. All trading carries risk of loss. Past signal performance does not guarantee future returns. Never invest more than you can afford to lose.

---

## License

MIT — free to use, modify, and distribute.
