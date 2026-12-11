# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
How far the model price is from the observed day-ahead price, now and in the
baseline, for both training weeks (Person A, price_mae).

Writes workshop/figures/price_gap.png. Run after `snakemake backcast_all`:
pixi run python workshop/plot_price_gap.py
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "plotstyle"))
import studystyle as st  # noqa: E402

WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
BASE = HERE / "backcast-baseline"
CURRENT = HERE.parent / "results/de-backcast-2025/backcast/weeks"
INK, BLUE, GREY = "#222222", st.BLUE, st.NEUTRAL


def gap(folder: Path) -> pd.Series:
    df = pd.read_csv(folder / "predictions.csv", parse_dates=["time_local"])
    return (df.price_model - df.price_observed).set_axis(df.time_local)


def main() -> None:
    st.use()
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.6),
                             gridspec_kw={"width_ratios": [3.2, 1.7, 1.1]})
    for i, (week, name) in enumerate(WEEKS.items()):
        b, c = gap(BASE / week), gap(CURRENT / week)

        # Hourly error over the week.
        ax = axes[i, 0]
        ax.axhline(0, color=INK, lw=0.8)
        ax.plot(b.index, b, color=GREY, lw=1.1)
        ax.plot(c.index, c, color=BLUE, lw=1.4)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
        ax.set_title(f"Model minus observed price, {name} 2025, EUR/MWh", loc="left")

        # Mean error by hour of day.
        ax = axes[i, 1]
        ax.axhline(0, color=INK, lw=0.8)
        for s, col in ((b, GREY), (c, BLUE)):
            prof = s.groupby(s.index.hour).mean()
            ax.plot(prof.index, prof.values, color=col, lw=1.4, marker="o", ms=2.5, mew=0)
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_xlabel("hour of day (local time)")
        ax.set_title("Mean error by hour, EUR/MWh", loc="left")

        # Scores: mean absolute error and bias.
        ax = axes[i, 2]
        vals = {"MAE": (b.abs().mean(), c.abs().mean()), "bias": (b.mean(), c.mean())}
        x = np.arange(len(vals))
        w = 0.36
        for k, (label, (vb, vc)) in enumerate(vals.items()):
            for dx, v, col in ((-w / 2, vb, GREY), (w / 2, vc, BLUE)):
                ax.bar(x[k] + dx, v, w, color=col)
                ax.annotate(f"{v:.1f}", (x[k] + dx, v), xytext=(0, 3 if v >= 0 else -3),
                            textcoords="offset points", ha="center",
                            va="bottom" if v >= 0 else "top", fontsize=7.5, color=INK)
        ax.axhline(0, color=INK, lw=0.8)
        ax.set_xticks(x, list(vals))
        ax.set_ylim(min(0, *[v for p in vals.values() for v in p]) - 4,
                    max(v for p in vals.values() for v in p) * 1.2)
        ax.set_title("Score, EUR/MWh", loc="left")

    st.legend_squares(axes[0, 0], [(GREY, "baseline (start)"), (BLUE, "now")],
                      loc="lower right", ncol=2)
    fig.text(0.01, -0.01, "Above 0: model too expensive; below 0: too cheap. "
             "MAE = price_mae, bias = mean error. Observed: day-ahead DE-LU "
             "(SMARD via Energy-Charts).", fontsize=7.5, color="#aaaaaa")
    out = HERE / "figures/price_gap.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
