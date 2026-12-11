import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.4), sharey=True)
for ax, w in zip(axes, ["2025-01-06", "2025-06-23"]):
    start = pd.Timestamp(w)
    def daily(fn, col):
        p = pd.read_csv(fn, index_col=0, parse_dates=True)
        p = p[(p.index >= start) & (p.index < start + pd.Timedelta(days=7))]
        return p[col].resample("D").sum() / 1e3
    cur = daily(f"results/de-backcast-2025/backcast/weeks/{w}/predictions.csv", "curtailment_model")
    obs = daily(f"results/de-backcast-2025/backcast/weeks/{w}/predictions.csv", "curtailment_observed")
    sen = daily(f"/home/coder/extdata/sens050/{w}.csv", "curtailment_model")
    x = np.arange(len(cur))
    ax.bar(x - 0.2, cur.values, 0.4, color=st.BLUE)
    ax.bar(x + 0.2, sen.values, 0.4, color=st.NEUTRAL)
    ax.plot(x, obs.values, color="#222222", lw=1.6, marker="o", ms=3.5)
    ax.set_xticks(x, [d.strftime("%a %d") for d in cur.index], fontsize=7.5)
    ax.set_title(f"Week of {start:%d %b}: observed {obs.sum():.0f}, lines 70 % {cur.sum():.0f}, 50 % {sen.sum():.0f}",
                 loc="left", fontsize=8.5)
st.legend_squares(axes[1], [(st.BLUE, "lines at 70 % (current)"), (st.NEUTRAL, "lines at 50 % (test only)"), ("#222222", "observed")])
fig.suptitle("Sensitivity of grid-caused curtailment to German line limits, 2025, GWh per day",
             x=0.01, ha="left", fontweight="bold")
fig.savefig("workshop/figures/sensitivity_line_limit.png", dpi=300)
