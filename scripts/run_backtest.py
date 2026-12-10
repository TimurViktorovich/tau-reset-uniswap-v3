"""Run a tau-reset backtest on Uniswap V3 data.

Usage:
    python scripts/run_backtest.py --tau 10 --start 2024-01-01 --end 2024-02-01
"""
import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from fractal.core.base import NamedEntity, Observation
from fractal.core.entities import UniswapV3LPConfig, UniswapV3LPEntity, UniswapV3LPGlobalState
from fractal.loaders.base_loader import LoaderType
from fractal.loaders.thegraph.uniswap_v3 import (
    UniswapV3EthereumPoolHourDataLoader,
    EthereumUniswapV3Loader,
)
from fractal.strategies.fixed_range_liquidity_provision import (
    FixedRangeLiquidityProvision,
    FixedRangeLiquidityProvisionParams,
)
from fractal.strategies.tau_reset_strategy import TauResetParams, TauResetStrategy

POOL_ADDRESS = "0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8"
TICKER = "ETHUSDT"
# ETH/USDC 0.05% pool: token0 = USDC (6 decimals), token1 = WETH (18), tick_spacing = 10
TOKEN0_DECIMALS = 6
TOKEN1_DECIMALS = 18
TICK_SPACING = 10
POOL_FEE_RATE = 0.0005


class PoolFeeTauResetStrategy(TauResetStrategy):
    """Tau-reset strategy configured for the target pool's 0.05% fee tier.

    The installed fractal-defi TauResetStrategy currently constructs its
    entity with the library default of 0.30%.  This subclass keeps the
    upstream reset logic but supplies the actual ETH/USDC 0.05% fee rate.
    """

    def set_up(self):
        self.register_entity(
            NamedEntity(
                entity_name="UNISWAP_V3",
                entity=UniswapV3LPEntity(
                    UniswapV3LPConfig(
                        token0_decimals=self._token0_decimals,
                        token1_decimals=self._token1_decimals,
                        pool_fee_rate=POOL_FEE_RATE,
                        slippage_pct=0.0,
                        fee_model="auto",
                        notional_side="token0",
                    )
                ),
            )
        )


def parse_args():
    p = argparse.ArgumentParser(description="Run tau-reset backtest.")
    p.add_argument("--strategy", choices=["tau_reset", "passive_v3"], default="tau_reset")
    p.add_argument("--tau", type=float, default=10.0, help="Range width in buckets")
    p.add_argument("--initial-balance", type=float, default=100_000.0, help="Initial capital in USD")
    p.add_argument("--start", default="2024-01-01", help="UTC start date")
    p.add_argument("--end", default="2024-02-01", help="UTC end date")
    p.add_argument("--fidelity", default="hour", choices=["hour", "minute"])
    return p.parse_args()


def load_price_data(start: datetime, end: datetime) -> pd.DataFrame:
    """Load local Binance parquet, filter period, set index."""
    path = Path("data/processed/ethusdt_1m.parquet")
    if not path.exists():
        raise SystemExit(f"{path} not found. Run `make data` first.")
    df = pd.read_parquet(path).set_index("timestamp")
    df = df.loc[start:end]
    # For hourly fidelity, resample to hour close
    df_hourly = df["close"].resample("1h").last().dropna()
    return df_hourly.rename("price")


def load_pool_data(api_key: str, start: datetime, end: datetime) -> pd.DataFrame:
    """Load Uniswap V3 pool state (hourly)."""
    loader = UniswapV3EthereumPoolHourDataLoader(
        api_key, POOL_ADDRESS, loader_type=LoaderType.CSV,
    )
    pool = loader.read(with_run=True)
    # Normalise index to UTC
    if pool.index.tz is None:
        pool.index = pool.index.tz_localize("UTC")
    pool = pool.loc[start:end]
    # Keep only needed columns and drop zero-tvl rows
    pool = pool[["tvl", "volume", "fees", "liquidity"]]
    pool = pool[pool["tvl"] > 0]
    return pool


def build_observations(pool: pd.DataFrame, price: pd.DataFrame) -> list[Observation]:
    """Merge pool + price, build Observation list."""
    merged = pool.join(price, how="inner").dropna().sort_index()
    if merged.empty:
        raise SystemExit("No overlapping timestamps between pool and price data.")
    print(f"Observations: {len(merged)}  |  {merged.index.min()} → {merged.index.max()}")
    return [
        Observation(
            timestamp=ts,
            states={
                "UNISWAP_V3": UniswapV3LPGlobalState(
                    price=row.price,
                    tvl=row.tvl,
                    volume=row.volume,
                    fees=row.fees,
                    liquidity=row.liquidity,
                )
            },
        )
        for ts, row in merged.iterrows()
    ]


def main():
    args = parse_args()
    api_key = os.getenv("THE_GRAPH_API_KEY")
    if not api_key:
        raise SystemExit("Set THE_GRAPH_API_KEY environment variable.")

    start = datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc)

    print(f"Loading price data ({args.start} → {args.end}) ...")
    price = load_price_data(start, end)

    print("Loading pool data ...")
    pool = load_pool_data(api_key, start, end)

    print("Building observations ...")
    observations = build_observations(pool, price)

    if args.strategy == "tau_reset":
        print(
            f"Running TauResetStrategy (TAU={args.tau}, "
            f"pool_fee={POOL_FEE_RATE:.4%}, balance={args.initial_balance}) ..."
        )
        params = TauResetParams(TAU=args.tau, INITIAL_BALANCE=args.initial_balance)
        strategy = PoolFeeTauResetStrategy(
            params=params,
            token0_decimals=TOKEN0_DECIMALS,
            token1_decimals=TOKEN1_DECIMALS,
            tick_spacing=TICK_SPACING,
            debug=False,
        )
    else:
        first_price = observations[0].states["UNISWAP_V3"].price
        multiplier = 1.0001 ** (args.tau * TICK_SPACING)
        print(
            f"Running passive V3 (initial TAU={args.tau}, "
            f"range=±{(multiplier - 1):.4%}, balance={args.initial_balance}) ..."
        )
        params = FixedRangeLiquidityProvisionParams(
            PRICE_LOWER=first_price / multiplier,
            PRICE_UPPER=first_price * multiplier,
            INITIAL_BALANCE=args.initial_balance,
        )
        strategy = FixedRangeLiquidityProvision(
            params=params,
            token0_decimals=TOKEN0_DECIMALS,
            token1_decimals=TOKEN1_DECIMALS,
            debug=False,
        )
    result = strategy.run(observations)

    # Save results
    run_name = (
        f"{args.strategy}_tau{args.tau}_{args.start}_{args.end}"
        if args.strategy == "tau_reset"
        else f"{args.strategy}_tau{args.tau}_{args.start}_{args.end}"
    )
    out_dir = Path("results/runs") / run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    df = result.to_dataframe()
    df.to_csv(out_dir / "result.csv", index=False)

    active = df["UNISWAP_V3_price_lower"] != 0
    reset_count = int(
        (
            (df.loc[active, "UNISWAP_V3_price_lower"].diff() != 0)
            & df.loc[active, "UNISWAP_V3_price_lower"].diff().notna()
        ).sum()
    )
    metrics = result.get_default_metrics()
    metrics_dict = metrics.__dict__ | {"reset_count": reset_count}
    pd.Series(metrics_dict, name="value").to_json(out_dir / "metrics.json", indent=2)

    # Print summary
    print("\n=== Summary ===")
    print(metrics)
    print(f"Reset count: {reset_count}")
    print("\nLast state:")
    print(df.iloc[-1])
    print(f"\nSaved to {out_dir / 'result.csv'}")


if __name__ == "__main__":
    main()