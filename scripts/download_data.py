"""Minimal Binance downloader: ETHUSDT 1m, configurable period, save to parquet."""
import argparse
import time
from pathlib import Path

import pandas as pd
import requests

# ----- configuration -----
BASE_URL = "https://api.binance.com"  # api.binance.us if geo-blocked
DEFAULT_START = "2024-01-01"
DEFAULT_END = "2024-02-01"
# -------------------------


def parse_args():
    p = argparse.ArgumentParser(
        description="Download Binance klines to parquet."
    )
    p.add_argument("--symbol", default="ETHUSDT", help="e.g. ETHUSDT, BTCUSDT")
    p.add_argument("--interval", default="1m", help="1m, 5m, 1h, 1d ...")
    p.add_argument(
        "--start", default=DEFAULT_START,
        help=f"UTC start date, YYYY-MM-DD (default: {DEFAULT_START})",
    )
    p.add_argument(
        "--end", default=DEFAULT_END,
        help=f"UTC end date, YYYY-MM-DD (default: {DEFAULT_END})",
    )
    p.add_argument(
        "--output", default=None,
        help="Output .parquet path (default: data/processed/<symbol>_<interval>.parquet)",
    )
    return p.parse_args()


def fetch_klines(symbol: str, interval: str, start_ms: int, end_ms: int) -> list:
    """Paginate through /api/v3/klines (max 1000 candles per request)."""
    url = f"{BASE_URL}/api/v3/klines"
    all_rows = []
    cursor = start_ms
    req_no = 0

    while cursor < end_ms:
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": cursor,
            "endTime": end_ms,
            "limit": 1000,
        }
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        all_rows.extend(batch)
        last_open = int(batch[-1][0])
        if last_open < cursor:
            raise RuntimeError("non-advancing cursor")
        cursor = last_open + 60_000  # next minute
        req_no += 1
        if req_no % 20 == 0:
            print(f"  ... fetched {len(all_rows):,} rows, cursor={pd.to_datetime(last_open, unit='ms', utc=True)}")
        time.sleep(0.1)  # be polite to the API

    return all_rows


def main():
    args = parse_args()

    start_ts = pd.Timestamp(args.start, tz="UTC")
    end_ts = pd.Timestamp(args.end, tz="UTC")
    if start_ts >= end_ts:
        raise SystemExit(f"--start ({args.start}) must be before --end ({args.end})")

    start_ms = int(start_ts.timestamp() * 1000)
    end_ms = int(end_ts.timestamp() * 1000)

    output = Path(
        args.output
        or f"data/processed/{args.symbol.lower()}_{args.interval}.parquet"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    print(f"Fetching {args.symbol} {args.interval}  {args.start} → {args.end} (UTC)")
    raw = fetch_klines(args.symbol, args.interval, start_ms, end_ms)
    if not raw:
        raise SystemExit("No data returned (check symbol/interval/period).")

    df = pd.DataFrame(raw, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades",
        "taker_buy_base", "taker_buy_quote", "ignore",
    ])
    df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df = df.drop_duplicates(subset="timestamp").sort_values("timestamp").reset_index(drop=True)

    print(f"Rows: {len(df):,}  |  {df['timestamp'].min()} → {df['timestamp'].max()}")
    df.to_parquet(output, index=False)
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()