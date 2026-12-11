import json, sys
from pathlib import Path
import pandas as pd, pypsa, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()

def measured(fn):
    d = json.load(open(fn))
    idx = pd.to_datetime(d["unix_seconds"], unit="s")
    s = [p["data"] for p in d["production_types"] if p["name"] == "Cross border electricity trading"][0]
    return pd.Series(s, idx, dtype=float).resample("h").mean() / 1e3  # GW, + = import

def de_net_export(n):
    de = n.buses.index[(n.buses.country.isin(["DE", "LU"])) & (n.buses.carrier == "AC")]
    out = 0
    for c in ["Line", "Link"]:
        df = n.static(c); flows = n.dynamic(c).p0
        cross0 = df.index[df.bus0.isin(de) & ~df.bus1.isin(de)]
        cross1 = df.index[~df.bus0.isin(de) & df.bus1.isin(de)]
        cross0 = cross0[df.loc[cross0, "bus1"].map(n.buses.carrier) == "AC"]
        cross1 = cross1[df.loc[cross1, "bus0"].map(n.buses.carrier) == "AC"]
        out = out + flows[cross0].sum(1) - flows[cross1].sum(1)
    return out / 1e3

fig, axes = plt.subplots(2, 1, figsize=(7.8, 5.2))
for ax, (w, fn) in zip(axes, [("2025-01-06", "pp_2025-01-01.json"), ("2025-06-23", "pp_2025-06-01.json")]):
    start = pd.Timestamp(w); end = start + pd.Timedelta(days=7)
    m = -measured(f"{sys.argv[1] if len(sys.argv) > 1 else '/home/coder/extdata/energycharts'}/{fn}")
    m = m[(m.index >= start) & (m.index < end)]
    for v, col in [("market", st.BLUE), ("grid", st.NEUTRAL)]:
        n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_{v}.nc")
        e = de_net_export(n); e = e[(e.index >= start) & (e.index < end)]
        ax.plot(e.index, e.values, color=col, lw=1.4)
        ax.text(e.index[-1], e.values[-1], f" model {v}", fontsize=7.5, va="center")
        print(w, v, "mean %.1f max %.1f GW" % (e.mean(), e.max()))
    ax.plot(m.index, m.values, color="#222222", lw=1.4)
    ax.text(m.index[-1], m.values[-1], " observed", fontsize=7.5, va="center")
    print(w, "observed mean %.1f max %.1f GW" % (m.mean(), m.max()))
    ax.axhline(0, color="#222222", lw=0.6)
    ax.set_title(f"Week of {start:%d %b}", loc="left", fontsize=9)
fig.suptitle("Net export of Germany-Luxembourg, 2025, GW (positive = export)", x=0.01, ha="left", fontweight="bold")
fig.savefig("workshop/figures/net_export_model_vs_observed.png", dpi=300)
