import json, glob, sys
import numpy as np, pandas as pd, pypsa
src, out = sys.argv[1], sys.argv[2]
frames = []
for fn in sorted(glob.glob(f"{src}/pp_*.json")):
    d = json.load(open(fn))
    idx = pd.to_datetime(d["unix_seconds"], unit="s")
    cols = {p["name"]: p["data"] for p in d["production_types"] if p["name"] in ("Wind offshore", "Wind onshore")}
    frames.append(pd.DataFrame(cols, index=idx))
m = pd.concat(frames).astype(float)
m = m[~m.index.duplicated()]
m = m[m.index.month != 9]  # test-week month left out entirely
m = m.resample("h").mean().dropna()
m.columns = ["offwind_mw", "onwind_mw"] if m.columns[0] == "Wind offshore" else ["onwind_mw", "offwind_mw"]
m = m[m.index.month != 9]
# installed capacity, linear between end 2024 and end 2025
ref = pd.read_csv("data/backcast/fleet_2025_reference.csv").query("country=='DE'").set_index("group")
t = ((m.index - pd.Timestamp("2025-01-01")) / pd.Timedelta(days=365)).values
for c in ["onwind", "offwind"]:
    cap = (ref.loc[c, "gw_end_2024"] + t * (ref.loc[c, "gw_end_2025"] - ref.loc[c, "gw_end_2024"])) * 1e3
    m[f"{c}_cf"] = m[f"{c}_mw"] / cap
m.index.name = "time_utc"
m.round(4).to_csv(out)
# model
n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
g = n.generators[n.generators.bus.map(n.buses.country) == "DE"]
for c, car in [("onwind", "onwind"), ("offwind", "offwind-ac")]:
    gi = g.index[g.carrier == car]
    cf = (n.generators_t.p_max_pu[gi] * g.p_nom[gi]).sum(1) / g.p_nom[gi].sum()
    cf = cf.reindex(m.index)
    print(c, "model CF %.3f measured CF %.3f" % (cf.mean(), m[f"{c}_cf"].mean()),
          "corr %.3f" % cf.corr(m[f"{c}_cf"]))
    q = [0.5, 0.9, 0.99]
    print("  quantiles model", cf.quantile(q).round(2).tolist(), "measured", m[f"{c}_cf"].quantile(q).round(2).tolist())
    bins = pd.cut(cf, np.arange(0, 1.01, 0.1))
    print("  measured CF by model-CF bin:", m[f"{c}_cf"].groupby(bins, observed=True).mean().round(2).to_dict())
