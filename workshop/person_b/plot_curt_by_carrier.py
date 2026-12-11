import sys
from pathlib import Path
import pandas as pd, pypsa, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
tag = sys.argv[1]
fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.4), sharey=True)
for ax, w in zip(axes, ["2025-01-06", "2025-06-23"]):
    res = {}
    for v in ["grid", "market"]:
        n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_{v}.nc")
        g = n.generators
        de = g.index[(g.bus.map(n.buses.country) == "DE") & g.carrier.isin(["solar", "onwind", "offwind-ac"])]
        cur = (n.generators_t.p_max_pu[de] * g.p_nom[de] - n.generators_t.p[de]).clip(lower=0)
        res[v] = cur.T.groupby(g.carrier[de]).sum().T
    diff = (res["grid"] - res["market"]).clip(lower=0)
    start = pd.Timestamp(w)
    diff = diff[(diff.index >= start) & (diff.index < start + pd.Timedelta(days=7))]
    daily = diff.resample("D").sum() / 1e3
    daily = st.by_group(daily, axis=1)
    obs = pd.read_csv(f"data/backcast/observed/{w}.csv", index_col=0, parse_dates=True)["curtailment_mw"]
    obs = obs.resample("D").sum() / 1e3
    x = range(len(daily))
    st.stacked_bars(ax, x, daily, totals=False)
    o = obs.reindex(daily.index).values
    ax.plot(list(x), o, color="#222222", lw=1.6, marker="o", ms=3.5, zorder=3)
    # Totals above whichever is higher, the bar or the observed point; none for empty days.
    for xi, t, ov in zip(x, daily.sum(axis=1).values, o):
        if t >= 1:
            ax.annotate(f"{t:.0f}", (xi, max(t, ov)), xytext=(0, 4), textcoords="offset points",
                        ha="center", va="bottom", fontsize=7.5, color="#222222")
    ax.set_xticks(list(x), [d.strftime("%a %d") for d in daily.index], fontsize=7.5)
    ax.set_title(f"Week of {start:%d %b}: model {daily.values.sum():.0f}, observed {obs.sum():.0f} GWh",
                 loc="left", fontsize=9)
axes[1].legend(handles=[plt.Rectangle((0,0),1,1,color=st.GROUPS[c]) for c in ["Offshore wind","Onshore wind","Solar"]]
               + [plt.Line2D([], [], color="#222222", lw=1.6, marker="o", ms=3.5)],
               labels=["Offshore wind","Onshore wind","Solar","observed (TSO)"], loc="upper right", frameon=False, fontsize=7.5)
for ax in axes:
    ax.set_ylim(0, ax.get_ylim()[1] * 1.08)
fig.suptitle(f"Grid-caused curtailment in Germany by technology, 2025, GWh per day ({tag})",
             x=0.01, ha="left", fontweight="bold")
fig.savefig(f"workshop/figures/curtailment_by_tech_{tag}.png", dpi=300)
