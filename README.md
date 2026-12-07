# Tau-Reset Liquidity Management for Uniswap V3

## Status
🚧 In progress. See `docs/report.pdf` for final results.

## What this is
Backtest of a tau-reset LP strategy on ETH/USDC 0.05% pool,
compared against buy & hold and passive V3.

## Reproduce
```bash
make install
make data
make backtest
make figures

Structure
src/tau_reset/ — library code

scripts/ — entry points

configs/ — experiment parameters

results/ — generated artifacts (gitignored)

docs/ — report and references

Data
See data/README.md.

LLM usage
See docs/llm_transcript.md.