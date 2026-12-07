install:
	uv sync

data:
	@echo "TODO: scripts/download_data.py"

backtest:
	@echo "TODO: scripts/run_backtest.py"

test:
	pytest tests/