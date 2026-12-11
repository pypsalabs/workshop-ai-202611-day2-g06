import sys
from pathlib import Path
import numpy as np, pandas as pd, pypsa, matplotlib.pyplot as plt, matplotlib as mpl
import cartopy.crs as ccrs, cartopy.feature as cf
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
cases = [("2025-01-06", "2025-01-06", "2025-01-08", "6 to 8 Jan"), ("2025-06-23", "2025-06-23", "2025-06-24", "23 to 24 Jun")]
fig = plt.figure(figsize=(7.8, 5.0), layout="none")
cmap = mpl.colormaps["YlOrRd"]
for i, (w, a, b, label) in enumerate(cases):
    n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_grid.nc")
    sl = slice(a, b + " 23:00")
    g = n.generators
    re = g.index[(g.bus.map(n.buses.country) == "DE") & g.carrier.isin(["solar", "onwind", "offwind-ac"])]
    cur = (n.generators_t.p_max_pu.loc[sl, re] * g.p_nom[re] - n.generators_t.p.loc[sl, re]).clip(lower=0)
    cur_bus = cur.sum().groupby(g.bus[re]).sum() / 1e3  # GWh over the period
    load = (n.lines_t.p0.loc[sl].abs() / (n.lines.s_nom * n.lines.s_max_pu)).mean()  # mean loading of the usable limit
    ax = fig.add_axes([0.01 + i * 0.5, 0.12, 0.47, 0.76], projection=ccrs.PlateCarree())
    ax.set_extent([5.5, 15.2, 47.2, 55.2])
    ax.add_feature(cf.BORDERS, lw=0.5, edgecolor="#222222")
    ax.add_feature(cf.COASTLINE, lw=0.5, edgecolor="#222222")
    st.map_axes(ax)
    for l, r in n.lines.iterrows():
        x = [n.buses.at[r.bus0, "x"], n.buses.at[r.bus1, "x"]]; y = [n.buses.at[r.bus0, "y"], n.buses.at[r.bus1, "y"]]
        ax.plot(x, y, color=cmap(min(load[l], 1.0)), lw=0.6 + 2.2 * min(load[l], 1.0), transform=ccrs.PlateCarree(), zorder=2)
    cb_ = cur_bus[cur_bus > 0.05]
    ax.scatter(n.buses.x[cb_.index], n.buses.y[cb_.index], s=cb_.values * 6, color=st.BLUE, alpha=0.75,
               linewidths=0, transform=ccrs.PlateCarree(), zorder=3)
    ax.set_title(f"{label}: curtailed {cur_bus.sum():.0f} GWh", loc="left", fontsize=9)
    print(label, "lines >90% loaded on average:", int((load > 0.9).sum()), "of", len(load))
    lat = n.buses.y[cur_bus.index]
    print("  curtailment north of 53N: %.0f GWh, south: %.0f GWh" % (cur_bus[lat >= 53].sum(), cur_bus[lat < 53].sum()))
cax = fig.add_axes([0.06, 0.06, 0.35, 0.025])
st.colorbar(fig, mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(0, 1), cmap=cmap), cax,
            "Mean line loading, share of usable limit (70 % of rating)")
fig.text(0.55, 0.07, "Blue circles: curtailed wind and solar per node, grid run", fontsize=7.5, color="#222222")
fig.suptitle("Where the model's grid congests, Germany 2025, grid run", x=0.01, y=0.97, ha="left", fontweight="bold")
fig.savefig("workshop/figures/congestion_map_jan_jun.png", dpi=300)
