import sys
from pathlib import Path
import numpy as np, pandas as pd, pypsa, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
m = pd.read_csv(sys.argv[1], index_col=0, parse_dates=True)
n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
g = n.generators[n.generators.bus.map(n.buses.country) == "DE"]
fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.4), sharey=True)
for ax, (c, car, col, name) in zip(axes, [("onwind", "onwind", st.GROUPS["Onshore wind"], "Onshore"),
                                          ("offwind", "offwind-ac", st.GROUPS["Offshore wind"], "Offshore")]):
    gi = g.index[g.carrier == car]
    cf = ((n.generators_t.p_max_pu[gi] * g.p_nom[gi]).sum(1) / g.p_nom[gi].sum()).reindex(m.index)
    mid = np.arange(0.025, 1, 0.05)
    b = pd.cut(cf, np.arange(0, 1.0001, 0.05), labels=mid)
    curve = m[f"{c}_cf"].groupby(b, observed=True).mean()
    ax.scatter(cf, m[f"{c}_cf"], s=1.5, color=col, alpha=0.08, linewidths=0, rasterized=True)
    ax.plot([0, 1], [0, 1], color=st.NEUTRAL, lw=1)
    ax.text(0.97, 0.93, "model = measured", ha="right", fontsize=7.5, color="#aaaaaa")
    ax.plot(curve.index.astype(float), curve.values, color="#222222", lw=1.6, marker="o", ms=3)
    ax.set_title(f"{name}: model {cf.mean():.2f}, measured {m[c+'_cf'].mean():.2f}", loc="left", fontsize=9)
    ax.set_xlabel("Model capacity factor")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
axes[0].text(0.02, 0.95, "mean measured\nper model bin", fontsize=7.5, color="#222222", va="top")
fig.suptitle("Wind capacity factor in Germany, 2025 (without September), hourly", x=0.01, ha="left", fontweight="bold")
fig.savefig("workshop/figures/wind_cf_model_vs_measured.png", dpi=300)

# offshore capacity by sea
off = g[g.carrier == "offwind-ac"]
sea = np.where(n.buses.loc[off.bus, "x"].values > 11, "Baltic Sea", "North Sea")
cap = off.p_nom.groupby(sea).sum() / 1e3
print(cap)
