#!/usr/bin/env python3
"""
Algo Screener — Value Opportunities in Stocks & Crypto
Usage:
    python main.py                        # run both screeners, top 20
    python main.py --mode stocks          # stocks only
    python main.py --mode crypto          # crypto only
    python main.py --mode both --top 30   # both, top 30
    python main.py --refresh              # force refresh cached data
"""
import argparse
import logging
import sys

from rich.console import Console
from rich.rule import Rule

from config import load_config
from display.tables import render_stock_table, render_crypto_table
from display.exporter import export_csv

console = Console()


def parse_args():
    parser = argparse.ArgumentParser(
        description="Algorithmic screener for stocks (QVM) and crypto (derivatives + momentum)"
    )
    parser.add_argument(
        "--mode",
        choices=["stocks", "crypto", "both"],
        default="both",
        help="Which screener to run (default: both)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=None,
        help="Number of top results to display (default: from config)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Force refresh cached data",
    )
    parser.add_argument(
        "--no-export",
        action="store_true",
        help="Skip CSV export",
    )
    parser.add_argument(
        "--universe",
        choices=["sp500", "sp1500"],
        default=None,
        help="Stock universe size (default: sp500)",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING"],
        default="WARNING",
        help="Logging verbosity",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    config = load_config()
    if args.universe:
        config.stock_universe = args.universe

    top_stocks = args.top or config.stock_top_n
    top_crypto = args.top or config.crypto_top_n

    console.print(Rule("[bold white] ALGO SCREENER [/bold white]", style="white"))
    console.print(f"[dim]Mode: {args.mode.upper()}  |  Refresh: {args.refresh}  |  Universe: {config.stock_universe}[/dim]")

    stock_results = None
    crypto_results = None

    # ── Stocks ──────────────────────────────────────────────────────────────
    if args.mode in ("stocks", "both"):
        console.print(Rule("[bold cyan] STOCKS [/bold cyan]", style="cyan"))
        try:
            from screener.stocks.runner import run_stocks
            stock_results = run_stocks(config, top_n=top_stocks, refresh=args.refresh)
            render_stock_table(stock_results)
        except Exception as e:
            console.print(f"[red]Stock screener failed: {e}[/red]")
            logging.exception("Stock screener error")

    # ── Crypto ──────────────────────────────────────────────────────────────
    if args.mode in ("crypto", "both"):
        console.print(Rule("[bold magenta] CRYPTO [/bold magenta]", style="magenta"))
        try:
            from screener.crypto.runner import run_crypto
            crypto_results = run_crypto(config, top_n=top_crypto, refresh=args.refresh)
            render_crypto_table(crypto_results)
        except Exception as e:
            console.print(f"[red]Crypto screener failed: {e}[/red]")
            logging.exception("Crypto screener error")

    # ── Export ──────────────────────────────────────────────────────────────
    if not args.no_export:
        if stock_results is not None and not stock_results.empty:
            export_csv(stock_results, config.output_dir, "stocks")
        if crypto_results is not None and not crypto_results.empty:
            export_csv(crypto_results, config.output_dir, "crypto")

    console.print(Rule(style="white"))
    console.print("[dim]Tip: run with --refresh to pull fresh data. Results cached for 24h.[/dim]")


if __name__ == "__main__":
    main()
