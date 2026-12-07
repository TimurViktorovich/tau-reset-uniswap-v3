# Data

## Overview

This project needs ETH/USDC price data to backtest a tau-reset LP strategy.
Two sources are supported, in order of preference:

1. Uniswap V3 subgraph (The Graph) — on-chain pool state and swaps.
2. Binance public REST API — ETH/USDT OHLCV (fastest path to a running backtest).

The strategy backtest strictly needs only a price series (for range crossing and
reset decisions). Pool-level data is a nice-to-have for fee estimation.

## Source 1: Uniswap V3 subgraph

### What you get
- Pool state: sqrtPrice, tick, liquidity, feeTier
- Swaps: amount0, amount1, timestamp, sender
- Aggregates: PoolDayData, PoolHourData

### ETH/USDC 0.05% pool address
0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8

### How to fetch
Write scripts/download_data.py to query the subgraph via GraphQL.
The Graph returns max 1000 entities per request; use first and skip.

Example pool state query:

    {
      pool(id: "0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8") {
        token0 { symbol decimals }
        token1 { symbol decimals }
        feeTier
        sqrtPrice
        tick
        liquidity
      }
    }

Limitation: the public hosted subgraph may be deprecated or rate-limited.
If it fails, fall back to Binance price data and note the limitation in the report.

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
scripts/download_data.py should:
1. Iterate month by month (or 1000 candles at a time).
2. Save raw responses to data/raw/binance_ETHUSDT_1m.parquet.
3. Log the exact date range and row count.

Note: Binance may geo-block some regions (HTTP 451).
If that happens, use a different source or document the gap.

## Cleaning procedure (src/tau_reset/data/cleaning.py)

- Drop duplicate timestamps.
- Forward-fill missing minutes only for gaps <= 5 minutes; otherwise mark as NaN
  and drop for the backtest, noting the gap in the report.
- Convert all prices to float, timestamps to UTC.
- Save to data/processed/ethusdc_1m.parquet.

## What NOT to commit

data/raw/ and data/processed/ are gitignored.
Only this README and the download script are versioned.

## Expected output

scripts/download_data.py should produce:

    data/processed/ethusdc_1m.parquet
      columns: timestamp (datetime64[UTC]), open, high, low, close, volume
      index: RangeIndex