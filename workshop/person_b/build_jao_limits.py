"""
Combine downloaded JAO Core flow-based limits into one hourly table (task B7).

Only pre-auction limits are used, which BACKCAST.md allows for every week:
- maxNetPos: minimum and maximum net position of DE-LU within Core (minDE, maxDE)
- maxExchanges: maximum bilateral exchange per border (maxBex), DE <-> AT, BE, CZ, FR, NL, PL

    pixi run python workshop/person_b/build_jao_limits.py <folder with the JSON downloads>
"""
import json, sys
from pathlib import Path
import pandas as pd

src = Path(sys.argv[1])
NEIGHBOURS = ["AT", "BE", "CZ", "FR", "NL", "PL"]
frames = {"maxNetPos": [], "maxExchanges": []}
for fn in sorted(src.glob("max*_2025-*.json")):
    ep = fn.name.split("_")[0]
    frames[ep].append(pd.DataFrame(json.loads(fn.read_text())["data"]))
np_ = pd.concat(frames["maxNetPos"]).drop_duplicates("dateTimeUtc")
bex = pd.concat(frames["maxExchanges"]).drop_duplicates("dateTimeUtc")
for df in (np_, bex):
    df.index = pd.to_datetime(df.dateTimeUtc).dt.tz_localize(None)
out = pd.DataFrame({"np_min_de": np_["minDE"], "np_max_de": np_["maxDE"]})
for c in NEIGHBOURS:
    out[f"bex_DE_{c}"] = bex[f"border_DE_{c}"]
    out[f"bex_{c}_DE"] = bex[f"border_{c}_DE"]
out = out.sort_index().resample("h").mean().dropna(how="all")
out.index.name = "time_utc"
out.round(1).to_csv("data/backcast/jao_core_limits_2025.csv")
print(out.groupby(out.index.month).agg(["min", "mean", "max"]).T.round(0).to_string())
print("hours:", len(out), "missing:", int(out.isna().any(axis=1).sum()))
