# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Current state of the calibration against the baseline, both training weeks.

Writes to workshop/figures/:
- status_timeseries.png: hourly price and hourly curtailment, observed /
  baseline / current model.
- status_scores.png: the four scores step by step, read from the table
  "Scores, step by step" in workshop/TASKS.md.

Run after `snakemake backcast_all`: pixi run python workshop/plot_status.py
"""

import re
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "plotstyle"))
import studystyle as st  # noqa: E402

ROOT = HERE.parent
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
BASE = HERE / "backcast-baseline"
CURRENT = ROOT / "results/de-backcast-2025/backcast/weeks"
OUT = HERE / "figures"
INK, BLUE = "#222222", st.BLUE


def load(folder: Path) -> pd.DataFrame:
    df = pd.read_csv(folder / "predictions.csv", parse_dates=["time_local"])
    return df.set_index("time_local")


def daily(df: pd.DataFrame, col: str) -> pd.Series:
    return df[col].groupby(df.index.normalize()).sum() / 1e3  # GWh


def scores(path: Path, week: str) -> tuple[float, float]:
    m = pd.read_csv(path).set_index("week").loc[week]
    return m.price_mae, m.curtailment_daily_mae_gwh


def plot_timeseries() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 6.4))
    for j, (week, name) in enumerate(WEEKS.items()):
        base, cur = load(BASE / week), load(CURRENT / week)
        pb, cb = scores(BASE / "metrics_summary.csv", week)
        pc, cc = scores(CURRENT.parent / "metrics_summary.csv", week)

        ax = axes[0, j]
        ax.plot(base.index, base.price_model, color=st.NEUTRAL, lw=1.2)
        ax.plot(cur.index, cur.price_model, color=BLUE, lw=1.4)
        ax.plot(cur.index, cur.price_observed, color=INK, lw=1.1)
        ax.axhline(0, color="#aaaaaa", lw=0.6)
        ax.set_title(f"Day-ahead price DE-LU, {name} 2025, EUR/MWh", loc="left", pad=16)
        ax.text(0, 1.0, f"price_mae: baseline {pb:.1f}, now {pc:.1f}", transform=ax.transAxes,
                fontsize=7.5, color="#444444", va="bottom", ha="left")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))

        ax = axes[1, j]
        # Hourly lines like the price panel; the score itself compares daily sums.
        ax.plot(base.index, base.curtailment_model / 1e3, color=st.NEUTRAL, lw=1.2)
        ax.plot(cur.index, cur.curtailment_model / 1e3, color=BLUE, lw=1.4)
        ax.plot(cur.index, cur.curtailment_observed / 1e3, color=INK, lw=1.1)
        ax.set_ylim(bottom=0)
        ax.set_title(f"TSO curtailment of wind and solar, {name} 2025, GW", loc="left", pad=16)
        ax.text(0, 1.0, f"curtailment_daily_mae_gwh (daily sums): baseline {cb:.1f}, now {cc:.1f}",
                transform=ax.transAxes, fontsize=7.5, color="#444444", va="bottom")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))

    st.legend_squares(axes[0, 0], [(INK, "observed"), (st.NEUTRAL, "baseline"),
                                   (BLUE, "now (A1 to A5, A8, B1 to B8, B11)")], loc="lower right")
    fig.savefig(OUT / "status_timeseries.png", dpi=300)


def read_steps() -> pd.DataFrame:
    text = (HERE / "TASKS.md").read_text()
    block = text.split("| Step | price_mae Jan")[1].split("\n\n")[0]
    rows = [r.strip("|").split("|") for r in block.splitlines()[2:] if r.startswith("|")]
    df = pd.DataFrame([[c.strip() for c in r] for r in rows],
                      columns=["step", "pj", "pn", "cj", "cn"])
    df["step"] = [re.sub(r"\s*\(\*\*.*\*\*\)", "", s).split(" ")[0] for s in df.step]
    df["step"] = df.step.str.replace("Baseline", "Base")
    return df.set_index("step").astype(float)


def plot_scores() -> None:
    df = read_steps()
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.4))
    x = np.arange(len(df))
    for ax, (cj, cn, title) in zip(axes, [
        ("pj", "pn", "Price error (price_mae) step by step, EUR/MWh"),
        ("cj", "cn", "Curtailment error (curtailment_daily_mae_gwh), GWh per day"),
    ]):
        st.line(ax, x, df[cj], INK)
        st.line(ax, x, df[cn], BLUE)
        # End labels, nudged apart when the two lines end close together.
        jan_up = df[cj].iloc[-1] >= df[cn].iloc[-1]
        for v, lab, up in ((df[cj].iloc[-1], "Jan", jan_up), (df[cn].iloc[-1], "Jun", not jan_up)):
            ax.annotate(lab, (x[-1], v), xytext=(9, 5 if up else -5), textcoords="offset points",
                        va="center", fontsize=7.5, color=INK)
        # Value labels: the higher point of each step above, the lower below.
        for xi, a, b in zip(x, df[cj], df[cn]):
            for v, up in ((a, a >= b), (b, b > a)):
                ax.annotate(f"{v:.1f}", (xi, v), xytext=(0, 5 if up else -6),
                            textcoords="offset points", ha="center",
                            va="bottom" if up else "top", fontsize=7.5, color=INK)
        ax.set_xticks(x, df.index, fontsize=7.5)
        ax.set_ylim(0, max(df[cj].max(), df[cn].max()) * 1.15)
        ax.set_xlim(-0.4, len(df) - 0.2)
        ax.set_title(title, loc="left", pad=10)
    fig.text(0.01, -0.02, "Lower is better. A = price changes, B = curtailment changes; "
             "each step on top of the one before (workshop/TASKS.md).", fontsize=7.5, color="#aaaaaa")
    fig.savefig(OUT / "status_scores.png", dpi=300, bbox_inches="tight")


if __name__ == "__main__":
    st.use()
    plot_timeseries()
    plot_scores()
