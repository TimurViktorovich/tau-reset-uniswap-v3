# LLM Transcript
## 2026-12-07 — Настройка проекта и структура

**Промпт (кратко):** Спросил, как организовать воспроизводимый репозиторий
для бэктеста tau-reset стратегии на Uniswap V3, что должно быть в
pyproject.toml и data/README.md, и что написать в report.md , как правильно оформить references.bib /
llm_transcript.md.

**Ответ (кратко):** Рекомендована src-раскладка, configs/ для параметров
экспериментов, scripts/ как тонкие обёртки, results/ с папками по run_id,
и минимальный непустой скелет. Предоставлен pyproject.toml с fractal-defi,
pandas, pyarrow, pydantic-settings; data/README.md с endpoint'ами
Uniswap V3 subgraph и Binance; шаблон report.md с заполненными секциями 1, 4, 6.

**Принятые решения:**
- src-раскладка (`src/tau_reset/`), не плоский пакет.
- Отчёт — на русском; README, код, коммиты — на английском.
- Стратегия: tau-reset на ETH/USDC 0.05%; бенчмарки: buy & hold, V2 pool, passive V3.
- In-sample 2023, out-of-sample 2024.

---

## 2026-12-08 — Обнаружена готовая TauResetStrategy в fractal-defi

**Промпт:** запросил список стратегий и загрузчиков в fractal.

**Ответ:** в fractal.strategies есть TauResetStrategy, TauResetParams,
FixedRangeLiquidityProvision (baseline). В fractal.loaders —
UniswapV3EthereumPoolMinuteDataLoader для данных пула.

**Решение:** не писать стратегию с нуля, а использовать готовую
TauResetStrategy, сосредоточившись на калибровке, данных и сравнении
с baseline.

## 2026-12-09 — Изучение TauResetStrategy

**Промпт:** запросил помощь в понимании API fractal, найдена TauResetStrategy.

**Ответ:** стратегия принимает TAU (ширина диапазона в бакетах tick_spacing)
и INITIAL_BALANCE. Сброс — только по выходу цены за диапазон, без
временного интервала. Пул задаётся через token0_decimals, token1_decimals,
tick_spacing. Examples/ отсутствуют в pip-пакете, нужно клонировать репозиторий.

**Решение:** использовать готовую TauResetStrategy; для ETH/USDC 0.05%
tick_spacing=10, token0=USDC(6), token1=WETH(18). Клонировать репозиторий
в отдельную папку для чтения examples/tau_reset/backtest.py.

**Промпт:** проверка загрузчика пула, выяснение причины ошибки.

**Ответ:** UniswapV3EthereumPoolMinuteDataLoader требует api_key The Graph,
параметр pool (не pool_address), datetime для start/end. Данные оказались
суточными (nunique=2 за 2 дня), не минутными. TauResetStrategy сбрасывает
диапазон только по выходу цены, без временного интервала; TAU — ширина
в бакетах tick_spacing.

**Решение:** использовать часовой загрузчик пула + минутную цену Binance,
forward-fill; в отчёте зафиксировать ограничение разрешения.