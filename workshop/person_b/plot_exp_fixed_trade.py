"""Daily curtailment: observed, grid run as now, grid run with market trade fixed (experiment)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
D = Path("/home/coder/extdata/exp_fixed_trade")
fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.4))
for ax, w in zip(axes, ["2025-01-06", "2025-06-23"]):
    start = pd.Timestamp(w)
    now = pd.read_csv(D / f"{w}_now_daily.csv", index_col=0, parse_dates=True).iloc[:, 0]
    fix = pd.read_csv(D / f"{w}_fixed_daily.csv", index_col=0, parse_dates=True).iloc[:, 0]
    obs = pd.read_csv(f"data/backcast/observed/{w}.csv", index_col=0, parse_dates=True)["curtailment_mw"]
    obs = obs.resample("D").sum() / 1e3
    days = pd.date_range(start, periods=7, freq="D")
    x = np.arange(7)
    ax.bar(x - 0.2, now.reindex(days).values, 0.4, color=st.BLUE)
    ax.bar(x + 0.2, fix.reindex(days).values, 0.4, color=st.NEUTRAL)
    ax.plot(x, obs.reindex(days).values, color="#222222", lw=1.6, marker="o", ms=3.5)
    ax.set_xticks(x, [d.strftime("%a %d") for d in days], fontsize=7.5)
    ax.set_title(f"Week of {start:%d %b}", loc="left", fontsize=9)
st.legend_squares(axes[0], [(st.BLUE, "grid run as now"), (st.NEUTRAL, "market trade fixed (experiment)"),
                            ("#222222", "observed")], loc="upper right")
fig.suptitle("Curtailment if the grid run keeps the market's cross-border trade, GWh per day",
             x=0.01, ha="left", fontweight="bold")
fig.savefig("workshop/figures/experiment_fixed_trade.png", dpi=300)
