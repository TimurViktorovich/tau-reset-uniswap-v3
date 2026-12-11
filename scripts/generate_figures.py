"""Generate figures for the tau-reset report.

Reads result.csv from results/runs/<run_id>/ and produces:
  - equity_curve_is.png / equity_curve_oos.png
  - drawdown_is.png / drawdown_oos.png
  - tau_sweep_sharpe.png

Usage:
    python scripts/generate_figures.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

RESULTS = Path("results")
RUNS = RESULTS / "runs"
FIGURES = RESULTS / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

# Map run_id prefixes to human-readable labels for the report.
RUN_PREFIXES = {
    "tau_reset_tau20.0_2024-01-01_2024-06-30": ("Tau-reset (TAU=20), in-sample", "tab:blue"),
    "passive_v3_tau20.0_2024-06-30_2024-06-30": ("Passive V3 (TAU=20), in-sample", "tab:orange"),
    "tau_reset_tau20.0_2024-07-01_2025-01-01": ("Tau-reset (TAU=20), OOS", "tab:blue"),
    "passive_v3_tau20.0_2024-07-01_2025-01-01": ("Passive V3 (TAU=20), OOS", "tab:orange"),
}


def find_run(prefix: str) -> Path | None:
    """Find a run directory whose name starts with prefix."""
    matches = [p for p in RUNS.glob(f"{prefix}*") if p.is_dir()]
    return matches[0] if matches else None


def load_result(run_dir: Path) -> pd.DataFrame:
    """Load result.csv, set timestamp index, compute equity and drawdown."""
    df = pd.read_csv(run_dir / "result.csv", parse_dates=["timestamp"]).set_index("timestamp")
    # 'net_balance' is the total equity (cash + inventory value).
    df["equity"] = df["net_balance"]
    df["peak"] = df["equity"].cummax()
    df["drawdown"] = df["equity"] / df["peak"] - 1
    return df


def plot_equity(run_dir: Path, label: str, color: str, out_path: Path, title: str):
    df = load_result(run_dir)
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(df.index, df["equity"], label=label, color=color)
    ax.set_title(title)
    ax.set_ylabel("Equity (USD)")
    ax.set_xlabel("Time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_drawdown(run_dir: Path, label: str, color: str, out_path: Path, title: str):
    df = load_result(run_dir)
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.fill_between(df.index, df["drawdown"] * 100, 0, color=color, alpha=0.4, label=label)
    ax.set_title(title)
    ax.set_ylabel("Drawdown (%)")
    ax.set_xlabel("Time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved {out_path}")


def plot_sweep():
    """Bar plot of Sharpe vs TAU from results/tables/tau_sweep_metrics.csv."""
    path = RESULTS / "tables" / "tau_sweep_metrics.csv"
    if not path.exists():
        print(f"Skipping sweep plot: {path} not found")
        return
    df = pd.read_csv(path)
    # Expect columns: tau, sharpe (adjust if your CSV uses different names).
    tau_col = "tau" if "tau" in df.columns else df.columns[0]
    sharpe_col = "sharpe" if "sharpe" in df.columns else df.columns[1]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(df[tau_col].astype(str), df[sharpe_col], color="tab:blue")
    ax.set_title("In-sample Sharpe vs TAU")
    ax.set_xlabel("TAU (buckets)")
    ax.set_ylabel("Sharpe ratio")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.grid(True, alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(FIGURES / "tau_sweep_sharpe.png", dpi=150)
    plt.close(fig)
    print(f"Saved {FIGURES / 'tau_sweep_sharpe.png'}")


def main():
    for prefix, (label, color) in RUN_PREFIXES.items():
        run_dir = find_run(prefix)
        if run_dir is None:
            print(f"Skipping {prefix}: run not found")
            continue
        period = "is" if "2024-01-01_2024-06-30" in prefix else "oos"
        # Equity curve: one figure per period, with both strategies overlaid.
        # For simplicity, plot each run separately; overlay can be added later.
        plot_equity(run_dir, label, color,
                    FIGURES / f"equity_{period}_{label.split(',')[0].replace(' ', '_').replace('(', '').replace(')', '')}.png",
                    title=f"Equity curve: {label}")
        plot_drawdown(run_dir, label, color,
                      FIGURES / f"drawdown_{period}_{label.split(',')[0].replace(' ', '_').replace('(', '').replace(')', '')}.png",
                      title=f"Drawdown: {label}")

    plot_sweep()


if __name__ == "__main__":
    main()