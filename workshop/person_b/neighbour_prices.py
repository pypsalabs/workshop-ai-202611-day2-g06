"""Model price of each neighbour against its observed day-ahead price (training weeks only)."""
import json, sys
from pathlib import Path
import pandas as pd, pypsa
src = Path(sys.argv[1])
rows = []
for w in ["2025-01-06", "2025-06-23"]:
    m = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_market.nc")
    ac = m.buses.carrier == "AC"
    model = m.buses_t.marginal_price.loc[:, ac].T.groupby(m.buses.country[ac]).mean().T
    start = pd.Timestamp(w); end = start + pd.Timedelta(days=7)
    for fn in sorted(src.glob(f"*_{w}.json")):
        z = fn.name.split("_")[0]
        try:
            d = json.loads(fn.read_text())
        except ValueError:
            continue
        if "unix_seconds" not in d:
            continue
        obs = pd.Series(d["price"], pd.to_datetime(d["unix_seconds"], unit="s"), dtype=float).resample("h").mean()
        c = {"DK1": "DK", "DK2": "DK"}.get(z, z)
        if c not in model:
            continue
        mod = model[c].reindex(obs.index)
        sel = (obs.index >= start) & (obs.index < end)
        windy = (obs.index >= start) & (obs.index < start + pd.Timedelta(days=2))
        rows.append(dict(week=w, zone=z, obs_mean=obs[sel].mean(), model_mean=mod[sel].mean(),
                         bias=(mod - obs)[sel].mean(), mae=(mod - obs)[sel].abs().mean(),
                         first2days_obs=obs[windy].mean(), first2days_model=mod[windy].mean()))
print(pd.DataFrame(rows).round(1).to_string(index=False))
