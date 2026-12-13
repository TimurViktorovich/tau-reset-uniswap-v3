# Project Description: Tau-Reset Liquidity Management for Uniswap V3

Этот файл содержит полное описание проекта в соответствии с требованиями
задания (пункты 1–11, 14). Whitepaper-style отчёт для PDF находится в
`docs/report.md`, а подробный разбор статьи Urusov et al. — в
`docs/notes/urusov2025_summary.md`.

## 1. Problem statement
**Цель.** Разработать и провести бэктест стратегии управления ликвидностью
с tau-сбросом для AMM с концентрированной ликвидностью (Uniswap V3)
и сравнить её с buy & hold, пулом в стиле Uniswap V2 и пассивным
управлением V3.

**Рыночные допущения.**
- Целевой инструмент: пул ETH/USDC 0.05% на Uniswap V3.
- Предоставление ликвидности приносит комиссии пропорционально времени
  нахождения в диапазоне и объёму.
- Цена экзогенна; стратегия не предсказывает направление.
- Без MEV и приватного мемпула; транзакции исполняются по наблюдаемой цене газа.

**Ограничения.**
- Одновременно одна LP-позиция.
- Сброс (reset) влечёт газ + своп + проскальзывание.
- Капитал фиксирован на старте; без плеча.

**Ожидаемый источник альфы / премии за риск.**
Доход от комиссий за время в диапазоне минус стоимость сбросов
и непостоянные потери (impermanent loss). Стратегия ставит на то, что
правило сброса захватывает больше комиссий, чем платит за ребалансировку
Fan et al. (2023) ; Urusov et al. (2025).

## 2. Formal description
**Состояние.** На каждом шаге стратегия получает `UniswapV3LPGlobalState`
с ценой `P_t`, ликвидностью пула, комиссиями и TVL. Внутреннее состояние
позиции: `price_lower`, `price_upper`, `liquidity`, `cash`.

**Параметры.**
- `TAU` — ширина диапазона в бакетах, где один бакет = `tick_spacing` тиков.
- `INITIAL_BALANCE` — начальный капитал в USD.
- `tick_spacing` — шаг тика пула (для ETH/USDC 0.05% равен 10).

**Правило принятия решений.**
1. Если позиция не открыта и депозит ещё не сделан — `deposit(INITIAL_BALANCE)`.
2. Если позиция не открыта — `rebalance()` (открыть новую).
3. Если `P_t < price_lower` или `P_t > price_upper` — `rebalance()`:
   `close_position()` + `open_position()` с новым диапазоном
   `[P_t · 1.0001^(-TAU·tick_spacing), P_t · 1.0001^(TAU·tick_spacing)]`.
4. Иначе — ничего не делать.

**Целевая функция.** Максимизировать чистый PnL:
`Net PnL = комиссии − газ − проскальзывание + Δ стоимости инвентаря`.
Декомпозиция следует подходу Urusov et al. (2025), где отдельно
учитываются fee income, costs и изменение капитала.

**Важно:** это **threshold-reset** (событийная стратегия), а не time-reset,
как определено в Urusov et al. (2025). Сброс происходит при выходе цены
за диапазон, а не по истечении интервала времени. Длительность эпохи
между двумя reset-ами — случайная величина, определяемая траекторией цены.

## 3. Data description
**Источник 1: Binance REST API (цена).**
- Пара: ETHUSDT (прокси для ETH/USDC).
- Разрешение: 1 минута.
- Период: TBD (скачивается скриптом `scripts/download_data.py`).
- Очистка: удаление дубликатов, сортировка по времени, приведение
  типов к float, UTC.
- Ограничение: ETHUSDT, а не ETHUSDC — расхождение цен минимальное,
  но в отчёте фиксируется.
- Скрипт: `scripts/download_data.py` (с `--start` / `--end`).

**Источник 2: Uniswap V3 subgraph (tvl, volume, fees, liquidity).**
- Пул: ETH/USDC 0.05%, адрес `0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8`.
- Загрузчик: `UniswapV3EthereumPoolHourDataLoader` из fractal-defi.
- Разрешение: **часовое**. Минутный загрузчик (`UniswapV3EthereumPoolMinuteDataLoader`)
  возвращает суточные агрегаты, размноженные на минуты (`nunique() = 2`
  за 2 дня), поэтому используется часовой.
- Ограничение: `fee_growth0/1 = None`, поэтому комиссии считаются
  по aggregate-модели (`fee_model="auto"` → `calculate_fees()`).
- Ограничение: цена (минутная, агрегированная до часа) и
  ликвидность/комиссии (часовые) имеют одинаковое разрешение после
  агрегации; forward-fill не требуется.
- Ключ API: The Graph (переменная окружения `THE_GRAPH_API_KEY`).

**Разбиение:**
- In-sample: 2024-01-01 — 2024-06-30 (4345 часовых наблюдений).
- Out-of-sample: 2024-07-01 — 2025-01-01 (4417 часовых наблюдений).

## 4. Strategy improvement
**Базовая стратегия:** пассивное управление Uniswap V3 (один широкий
диапазон, без сбросов) и buy & hold.

**Улучшение.** Реализовано правило tau-сброса: диапазон перецентрируется
при выходе цены за его пределы. Такой подход позволяет увеличить время
в диапазоне и захват комиссий за счёт затрат на сбросы.
Методология оценки и параметры стратегии опираются на исследования
Fan et al. (2023) и Urusov et al. (2025).

**Техническая деталь.** В оригинальной `TauResetStrategy` из fractal-defi
параметр `pool_fee_rate` не передаётся явно, поэтому используется
дефолт `0.003` (0.30%). Для пула ETH/USDC 0.05% это неверно. Мы создали
подкласс `PoolFeeTauResetStrategy` с явной передачей `pool_fee_rate=0.0005`.
Это исправление отражено в результатах (см. раздел 5).

---

## 5. Calibration
**Сетка `τ`.** Взята из Urusov et al. (2025), где тестируются
`τ ∈ {0, 1, 2, 5, 10, 20, 40, 100}`. В нашем проекте используем
подмножество `{1, 2, 5, 10, 20, 50, 100}`, покрывающее режимы от очень
узкого до очень широкого диапазона. Статья показывает, что оптимум
обычно лежит в зоне `τ = 5–10`, но зависит от волатильности, fee tier,
ликвидности и стоимости газа.

**Метод калибровки.** Sweep по `TAU` на in-sample периоде
(2024-01-01 — 2024-06-30). Выбор `TAU` по максимуму Sharpe и return.
Выбранный параметр фиксируется **до** просмотра out-of-sample данных.

**Результат калибровки.** По in-sample максимальные return и Sharpe
даёт `TAU=20` (±2%). Он выбран как калибровочный кандидат.

**Диагностическое замечание.** Первый диагностический прогон использовал
дефолтную ставку `pool_fee_rate = 0.003` (0.30%) вместо 0.05% и дал
`TAU=10 → −35.53%` при `fees_paid = $28,822`. Эти цифры не используются
как финальные, но иллюстрируют чувствительность результата к параметру
комиссии. После исправления ставки на `0.0005` результат `TAU=10` за
январь 2024 улучшился до −13.98%, но остался убыточным.

## 6. Backtesting protocol

**Допущения исполнения.**
- Решения на закрытии часа; исполнение на открытии следующего часа.
- Газ за сброс: не моделируется (`gas_cost_* = 0`). Ограничение
  фиксируется в отчёте.
- Проскальзывание на свопе: не моделируется (`slippage_pct = 0`).
  Ограничение фиксируется в отчёте.
- Комиссия пула: 0.05% (`pool_fee_rate = 0.0005`).

**Разбиение по режимам.**
- **In-sample (калибровка):** 2024-01-01 — 2024-06-30 (6 месяцев).
  Используется для выбора `TAU` из сетки.
- **Out-of-sample (проверка):** 2024-07-01 — 2025-01-01 (6 месяцев).
  Используется для проверки, что выбранный `TAU` не переобучен.
- **Обоснование:** split защищает от переобучения параметра `TAU` на
  одном периоде. Первая половина года — калибровка, вторая — проверка.

---

## 7. Backtest implementation
Стратегия реализована на основе `TauResetStrategy` из библиотеки
fractal-defi fractal-defi, которая следует алгоритму из
Fan et al. (2023). Для корректной ставки комиссии создан подкласс `PoolFeeTauResetStrategy`.

**Данные:** `UniswapV3EthereumPoolHourDataLoader` (pool state) +
Binance ETHUSDT 1m (price, агрегируется до часа).

**Сборка observations:** `build_observations` в `scripts/run_backtest.py`
объединяет pool и price по часовому индексу, создаёт
`list[Observation]` с `UniswapV3LPGlobalState`.

**Запуск:** `strategy.run(observations)` → `StrategyResult` с метриками
(`accumulated_return`, `cagr`, `sharpe`, `max_drawdown`, `fees_paid`,
`turnover` и др.).

**Сохранение:** результаты в `results/runs/<strategy>_<params>_<period>/`
(`result.csv`, `metrics.json`). Сводные таблицы — в `results/tables/`.

**Запуск:**
```bash
python scripts/run_backtest.py --strategy tau_reset --tau 20 \
    --start 2024-01-01 --end 2024-06-30
python scripts/run_backtest.py --strategy passive_v3 --tau 20 \
    --start 2024-07-01 --end 2025-01-01
```

## 8. Baseline comparison
Основной baseline (из статьи): **passive V3** — одна фиксированная V3-позиция с тем же стартовым диапазоном, что и TAU-стратегия, без reset-ов. Это прямой benchmark для проверки ценности динамического управления.

Результаты сравнения (out-of-sample, 2024-07-01 — 2025-01-01):

| Стратегия | Return | CAGR | Sharpe | Max DD | fees_paid | Reset |
|---|---:|---:|---:|---:|---:|---:|
| Tau-reset, TAU=20 | −1.69% | −3.33% | +0.12 | −22.54% | $14,360 | 293 |
| Passive V3, TAU=20 | +20.08% | +43.76% | +0.94 | −33.99% | $0 | 0 |

**Вывод:** на out-of-sample периоде преимущество tau-reset не подтвердилось. Пассивная V3 оказалась устойчивее.

In-sample (2024-01-01 — 2024-06-30): tau-reset TAU=20 дал +66.65% (Sharpe 2.80) против +9.36% у passive V3 (Sharpe 1.45). Преимущество было, но не подтвердилось на OOS.

## 9. Metrics and plots
Метрики (по Urusov et al. (2025)):

- accumulated return,
- CAGR,
- Sharpe (risk-free = 0%, 365 дней),
- max drawdown (по total equity curve),
- `fees_paid`, turnover, reset count.

Полный набор — в `StrategyResult.get_default_metrics()`.

**Графики:**

- In-sample Sharpe vs `TAU` — `results/figures/tau_sweep_sharpe.png` (см. Рис. 1 в `report.pdf`).
- Equity curves (tau-reset vs passive V3) для OOS — `results/figures/equity_oos_*.png`.
- Drawdown curves для OOS — `results/figures/drawdown_oos_*.png`.
- Все графики сохранены в `results/figures/` и вставлены в `docs/report.md`.

## 10. References
См. `docs/references.bib`. Ключевые источники:

- Fan et al. (2023), *Strategic Liquidity Provision in Uniswap V3* ([AFT 2023](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.AFT.2023.25)).
- Urusov et al. (2025), *Dynamic Liquidity Provision in Decentralized Markets* ([arXiv:2505.15338](https://arxiv.org/abs/2505.15338)).
- [Uniswap V3 whitepaper](https://app.uniswap.org/whitepaper-v3.pdf).
- [`fractal-defi`](https://github.com/Logarithm-Labs/fractal-defi) library.
- The Graph Uniswap V3 subgraph, Binance Spot API.

## 11. Extra +1: PR to fractal-defi

**Реализовано.** Отправлен Pull Request в библиотеку `fractal-defi`:
[#175 Add pool_fee_rate parameter to TauResetParams](https://github.com/Logarithm-Labs/fractal-defi/pull/175).

**Суть исправления.** В оригинальной `TauResetStrategy` параметр `pool_fee_rate` не передавался в `UniswapV3LPConfig`, из-за чего использовался дефолт библиотеки `0.003` (0.30%). Для пула ETH/USDC с комиссией 0.05% это завышало издержки на свопах в 6 раз. В PR добавлен необязательный параметр `pool_fee_rate` в `TauResetParams` (со значением по умолчанию `0.003` для обратной совместимости) и его передача в конфигурацию пула.

**Статус:** PR создан и находится на рассмотрении у мейнтейнера.

## 12. Extra: core library contribution
Не реализовано.

## 13. Extra: custom strategy
Не реализовано. Использована готовая `TauResetStrategy` из `fractal-defi` с минимальным подклассом для fee rate.

## 14. LLM transparency
Полный транскрипт общения с LLM — в `docs/llm_transcript.md`. LLM использовался для: анализа статьи Urusov et al., разбора API `fractal-defi`, написания `download_data.py` и `run_backtest.py`, интерпретации результатов. Все результаты проверены запуском кода.

## 15. Future work

Следующие улучшения не входят в текущую реализацию, но обозначены как направления развития:

- **Моделирование газа и проскальзывания.** В текущих прогонах `gas_cost_* = 0` и `slippage_pct = 0`. Добавление реалистичных издержек (например, $5–15 за сброс, 5 б.п. на своп) усилит вывод об убыточности узких диапазонов и приблизит результаты к реальности.
- **Расширение периода до 2023–2025.** 2024 год покрывает рост и боковик, но не включает медвежий рынок. Двух-трёхлетний период позволит проверить устойчивость вывода в разных циклах.
- **Добавление buy & hold и Uniswap V2-style LP.** Сейчас baseline — только пассивная V3. Buy & hold даст точку сравнения «без LP», а V2-style LP — «полная ликвидность без concentrated-range management».
- **PR в `fractal-defi`.** Мы создали `PoolFeeTauResetStrategy` — подкласс `TauResetStrategy` с явной передачей `pool_fee_rate`. Это можно предложить как улучшение: добавить `pool_fee_rate` в `TauResetParams`, чтобы не приходилось создавать подкласс. Потенциально закрывает пункт 11 задания.
- **Модификации tau-reset.** В статье Urusov et al. (2025) тестируются расширения `τ + η-reset`, `τ + η up-reset`, `τ + η down-reset` с защитными бакетами. Их реализация и сравнение с базовым tau-reset — естественное продолжение.