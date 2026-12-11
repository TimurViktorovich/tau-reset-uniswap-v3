# Data

## Overview

This project needs ETH/USDC price data to backtest a tau-reset LP strategy.
Two sources are used:

1. **Uniswap V3 subgraph (The Graph)** — on-chain pool state (tvl, volume, fees, liquidity).
   Accessed via `fractal.loaders.UniswapV3EthereumPoolHourDataLoader` (hourly resolution;
   the minute loader returns daily aggregates, see Limitation below).
2. **Binance public REST API** — ETH/USDT OHLCV (price series, 1-minute resolution).

The strategy needs both: price (minute-level) for range crossing and reset decisions,
and pool state (hourly/day-level) for fee estimation.

## Source 1: Uniswap V3 subgraph

### What you get
- Pool state: tvl, volume, fees, liquidity (per bar)
- Swaps: amount0, amount1, timestamp, sender (optional)
- Aggregates: PoolDayData, PoolHourData

### ETH/USDC 0.05% pool address
0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8

### How to fetch
Use the built-in loader from `fractal-defi`:

    from datetime import datetime
    from fractal.loaders import UniswapV3EthereumPoolMinuteDataLoader, LoaderType

    loader = UniswapV3EthereumPoolMinuteDataLoader(
        api_key="<YOUR_THE_GRAPH_API_KEY>",
        pool="0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8",
        loader_type=LoaderType.CSV,
        start_time=datetime(2024, 1, 1),
        end_time=datetime(2024, 1, 2),
    )
    data = loader.read(with_run=True)

**API key required.** Get a free key at https://thegraph.com/studio/.

### Limitation (verified empirically)
Despite the name `UniswapV3EthereumPoolMinuteDataLoader`, the data returned
is **daily aggregates forward-filled to minute resolution**. For a 2-day
window, `nunique()` of `volume`, `fees`, and `liquidity` equals 2 (one value
per day). This means:
- `tvl`, `volume`, `fees`, `liquidity` are constant within each day.
- Only the price (from Binance) varies at minute resolution.

In the backtest, pool state is forward-filled to minute resolution, and this
limitation is documented in the report (Section 3).

## Source 2: Binance public REST API

### What you get
- Spot OHLCV klines for ETHUSDT
- No API key required for historical klines

### Endpoint

    GET https://api.binance.com/api/v3/klines
      ?symbol=ETHUSDT
      &interval=1m
      &startTime=<ms>
      &endTime=<ms>
      &limit=1000

### How to fetch
`scripts/download_data.py`:
1. Iterates through the requested period in batches of 1000 candles.
2. Saves to `data/processed/ethusdt_1m.parquet`.
3. Logs the exact date range and row count.

Usage (full backtest period used in the report):

    python scripts/download_data.py --start 2024-01-01 --end 2025-01-01

Note: Binance may geo-block some regions (HTTP 451).
If that happens, use a different source or document the gap.

## Cleaning procedure

- Drop duplicate timestamps.
- Sort by timestamp.
- Convert prices to float, timestamps to UTC.
- (Optional) forward-fill missing minutes; document gaps > 5 minutes.

## Merging sources for backtest

Price (minute) and pool state (daily, forward-filled) are merged on the
timestamp index:

    binance = pd.read_parquet("data/processed/ethusdt_1m.parquet").set_index("timestamp")
    pool = pool_data.reindex(binance.index, method="ffill")
    merged = binance.join(pool, how="inner")

Result: a DataFrame with `price` (minute) and `tvl/volume/fees/liquidity`
(forward-filled) — the input for `UniswapV3LPGlobalState` observations.

## What NOT to commit

`data/raw/` and `data/processed/` are gitignored.
Only this README and the download script are versioned.

## Expected output

- `data/processed/ethusdt_1m.parquet` — Binance price data.
  Columns: `timestamp (datetime64[UTC])`, `open`, `high`, `low`, `close`, `volume`.
- Pool state is fetched on the fly (with CSV cache), not stored in the repo.