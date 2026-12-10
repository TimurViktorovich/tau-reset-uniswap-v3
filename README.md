# Tau-Reset Liquidity Management for Uniswap V3

## Status
See `docs/report.pdf` for the 4–5-page whitepaper. The full project
requirements and reproducibility notes are in `docs/project_description.md`.

## What this is
Backtest of a tau-reset liquidity provision strategy on the ETH/USDC 0.05%
Uniswap V3 pool. The strategy re-centers its range when the price exits it,
following the threshold-reset definition from Urusov et al. (2025).

Compared against:
- **Uniform/static V3** — main baseline from the paper.
- **Passive V3** — one fixed range, no resets.
- **Buy & hold** — hold the initial ETH/USDC portfolio.
- **Uniswap V2-style LP** — full-range liquidity (extension, not in the paper).

## Reproduce
```bash
make install   # install dependencies (fractal-defi, pandas, pyarrow, ...)
make data      # download Binance ETHUSDT 1m + Uniswap V3 pool state
make backtest  # run tau-reset + baselines
make figures   # generate plots for the report
```
## Structure

```text
├── src/tau_reset/        library code (data loaders, strategies, metrics)
├── scripts/              entry points (download_data.py, run_backtest.py)
├── configs/              experiment parameters (YAML)
├── results/              generated artifacts (gitignored)
├── docs/
│   ├── report.md         short whitepaper source (4–5 content pages)
│   ├── project_description.md
│   │                      full requirements and reproducibility description
│   ├── report.pdf        compiled PDF
│   ├── references.bib    bibliography
│   ├── llm_transcript.md LLM usage log
│   └── notes/            article summaries
└── data/
    ├── README.md         data sources and limitations
    ├── raw/              downloaded data (gitignored)
    └── processed/        cleaned data (gitignored)
    
```

## Data

Price: Binance ETHUSDT 1m (`scripts/download_data.py`).

Pool state: Uniswap V3 subgraph via The Graph
(`UniswapV3EthereumPoolMinuteDataLoader` from `fractal-defi`).

Details and limitations: see `data/README.md`.

## Strategy

Threshold-reset (not time-reset): the range is re-centered when the price
exits `[P_t · 1.0001^(-TAU·tick_spacing), P_t · 1.0001^(TAU·tick_spacing)]`.
`TAU` is the range width in buckets (one bucket = `tick_spacing` ticks).
See `docs/report.md` Section 2 for the formal description.

## References

See `docs/references.bib`. Key sources:

- Fan et al. (2023), *Strategic Liquidity Provision in Uniswap V3* (AFT 2023).
- Urusov et al. (2025), *Dynamic Liquidity Provision in Decentralized Markets*
  (arXiv:2505.15338).
- Uniswap V3 whitepaper.
- `fractal-defi` library.

## LLM usage

See `docs/llm_transcript.md` for the full transcript of LLM-assisted
development, as required by the project guidelines.
