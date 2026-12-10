# Makefile for tau-reset-uniswap-v3
#
# Usage:
#   make install   # install dependencies into the active venv
#   make data      # download Binance price + Uniswap V3 pool state
#   make backtest  # run tau-reset + baselines
#   make figures   # generate plots for the report
#   make test      # run tests
#   make clean     # remove generated artifacts

.PHONY: install data backtest figures test clean

# ---------- install ----------
install:
	pip install -e ".[dev]"

# ---------- data ----------
# Period is configurable; defaults match the final 2024 experiment.
START ?= 2024-01-01
END   ?= 2025-01-01
data:
	python scripts/download_data.py --start $(START) --end $(END)

# ---------- backtest ----------
backtest:
	python scripts/run_backtest.py --strategy tau_reset --tau 1 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 2 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 5 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 10 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 20 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 50 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy tau_reset --tau 100 --start $(START) --end $(END)
	python scripts/run_backtest.py --strategy passive_v3 --tau 20 --start $(START) --end $(END)

# ---------- figures ----------
figures:
	@echo "No figure generator is included yet. Use results/tables/ and docs/report.md."

# ---------- tests ----------
test:
	pytest tests/

# ---------- clean ----------
clean:
	python -c "import shutil, os; shutil.rmtree('results/runs', ignore_errors=True)"
	@echo Cleaned results/runs/ (data/ and docs/ untouched).