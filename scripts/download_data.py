"""Minimal Binance downloader: ETHUSDT 1m, one month, save to parquet."""
import time
from pathlib import Path

import pandas as pd
import requests

# ----- configuration -----
SYMBOL = "ETHUSDT"
INTERVAL = "1m"
# Use api.binance.us if api.binance.com is geo-blocked in your region [citation:5][citation:11]
BASE_URL = "https://api.binance.com"
OUTPUT = Path("data/processed/ethusdc_1m.parquet")

# One month: adjust to your chosen period (UTC milliseconds)
START_MS = int(pd.Timestamp("2024-01-01", tz="UTC").timestamp() * 1000)
END_MS = int(pd.Timestamp("2024-02-01", tz="UTC").timestamp() * 1000)
# -------------------------


def fetch_klines(symbol: str, interval: str, start_ms: int, end_ms: int) -> list:
    """Paginate through /api/v3/klines (max 1000 candles per request) [citation:4]."""
    url = f"{BASE_URL}/api/v3/klines"
    all_rows = []
    cursor = start_ms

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
        time.sleep(0.1)  # be polite to the API

    return all_rows


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    print(f"Fetching {SYMBOL} {INTERVAL} ...")
    raw = fetch_klines(SYMBOL, INTERVAL, START_MS, END_MS)

    # Binance kline format: [openTime, open, high, low, close, volume, ...]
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

    print(f"Rows: {len(df)}  |  {df['timestamp'].min()} → {df['timestamp'].max()}")
    df.to_parquet(OUTPUT, index=False)
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()