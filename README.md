# Tau-Reset Liquidity Management for Uniswap V3

## Status and documentation

- **Whitepaper source:** [`docs/report.md`](docs/report.md)
- **Final PDF target:** [`docs/report.pdf`](docs/report.pdf) 
- **Full project description:** [`docs/project_description.md`](docs/project_description.md)
- **Article summary:** [`docs/notes/urusov2025_summary.md`](docs/notes/urusov2025_summary.md)
- **Figures:** [`results/figures/`](results/figures/) — equity curves, drawdown, sweep plot.
- **LLM transcript:** [`docs/llm_transcript.md`](docs/llm_transcript.md)
- **Upstream contribution:** [PR #175](https://github.com/Logarithm-Labs/fractal-defi/pull/175) to `fractal-defi` (adds `pool_fee_rate` to `TauResetParams`).


## What this is
Backtest of a tau-reset liquidity provision strategy on the ETH/USDC 0.05%
Uniswap V3 pool. The strategy re-centers its range when the price exits it,
following the threshold-reset definition from Urusov et al. (2025).

Compared against:
- **Uniform/static V3** — main baseline from the paper.
- **Passive V3** — one fixed range, no resets.
- **Buy & hold** — hold the initial ETH/USDC portfolio.
- **Uniswap V2-style LP** — full-range liquidity (extension, not in the paper).

**Key finding:** `TAU=20` outperforms passive V3 in-sample (+66.65% vs +9.36%)
but underperforms out-of-sample (−1.69% vs +20.08%), showing sensitivity to
market regime. See [`docs/report.md`](docs/report.md) for details.

## Reproduce
```bash
make install   # install dependencies (fractal-defi, pandas, pyarrow, ...)
make data START=2024-01-01 END=2025-01-01
make backtest START=2024-01-01 END=2025-01-01  # full TAU sweep (8 runs, ~5–10 min)
make figures   # generate plots (equity, drawdown, sweep)
```

The backtest requires `THE_GRAPH_API_KEY` for the Uniswap V3 pool loader.

For a single run (faster):

```bash
python scripts/run_backtest.py --strategy tau_reset --tau 20 \
    --start 2024-01-01 --end 2024-06-30
python scripts/run_backtest.py --strategy passive_v3 --tau 20 \
    --start 2024-07-01 --end 2025-01-01
```
## Structure

Tracked in the repository:

```text
tau-reset-uniswap-v3/
├── README.md
├── pyproject.toml
├── .gitignore
├── Makefile
├── scripts/
│   ├── download_data.py
│   ├── run_backtest.py
│   └── generate_figures.py
├── data/
│   └── README.md
├── docs/
│   ├── report.md
│   ├── report.pdf
│   ├── project_description.md
│   ├── references.bib
│   ├── llm_transcript.md
│   └── notes/
│       └── urusov2025_summary.md
└── results/
    ├── tables/
    └── figures/

```


Generated at runtime (gitignored):

```text

data/raw/ # raw downloads
data/processed/ # cleaned parquet files
results/runs/ # per-run result.csv and metrics.json

```
    

## Data

Price: Binance ETHUSDT 1m (`scripts/download_data.py`), aggregated to hourly close.

Pool state: Uniswap V3 subgraph via The Graph
(`UniswapV3EthereumPoolHourDataLoader` from `fractal-defi`).

Details and limitations: see `data/README.md`.

## Strategy

Threshold-reset (not time-reset): the range is re-centered when the price
exits `[P_t · 1.0001^(-TAU·tick_spacing), P_t · 1.0001^(TAU·tick_spacing)]`.
`TAU` is the range width in buckets (one bucket = `tick_spacing` ticks).
See `docs/report.md` Section 2 for the formal description.

## References

See [docs/references.bib](docs/references.bib). Key sources:

- Fan et al. (2023), *Strategic Liquidity Provision in Uniswap V3* ([AFT 2023](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.AFT.2023.25)).
- Urusov et al. (2025), *Dynamic Liquidity Provision in Decentralized Markets* ([arXiv:2505.15338](https://arxiv.org/abs/2505.15338)).
- [Uniswap V3 whitepaper](https://app.uniswap.org/whitepaper-v3.pdf).
- [`fractal-defi`](https://github.com/Logarithm-Labs/fractal-defi) library.
