"""
French nuclear net generation 2024, monthly mean GW (Energy-Charts, CC BY 4.0).
2024 is a closed past year: no information from the 2025 test week.
Writes data/fr_nuclear_2024_monthly.csv.
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)
rows = []
for m in range(1, 13):
    start = f"2024-{m:02d}-01"
    end = (pd.Timestamp(start) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    cache = OUT / f"raw_fr_{m:02d}.json"
    if cache.exists():
        d = json.loads(cache.read_text())
    else:
        url = f"https://api.energy-charts.info/public_power?country=fr&start={start}&end={end}"
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    d = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                time.sleep(20 * (attempt + 1))
        cache.write_text(json.dumps(d))
        time.sleep(5)
    nuc = next(p for p in d["production_types"] if p["name"].lower().startswith("nuclear"))
    s = pd.Series(nuc["data"], dtype=float)
    rows.append({"month": m, "nuclear_gw": s.mean() / 1e3, "nuclear_max_gw": s.max() / 1e3})
    print(m, round(s.mean() / 1e3, 1), flush=True)
pd.DataFrame(rows).to_csv(OUT / "fr_nuclear_2024_monthly.csv", index=False)
