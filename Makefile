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
# Period is configurable; defaults match configs/base.yaml.
START ?= 2024-01-01
END   ?= 2024-02-01
data:
	python scripts/download_data.py --start $(START) --end $(END)

# ---------- backtest ----------
# Placeholder until scripts/run_backtest.py is implemented.
backtest:
	@echo "TODO: scripts/run_backtest.py"
	@echo "Will run tau-reset + uniform V3 + passive V3 + buy & hold."

# ---------- figures ----------
# Placeholder until scripts/generate_figures.py is implemented.
figures:
	@echo "TODO: scripts/generate_figures.py"

# ---------- tests ----------
test:
	pytest tests/

# ---------- clean ----------
clean:
	python -c "import shutil, os; shutil.rmtree('results/runs', ignore_errors=True)"
	@echo Cleaned results/runs/ (data/ and docs/ untouched).