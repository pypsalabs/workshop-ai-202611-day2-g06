"""
Observed day-ahead prices of the neighbouring bidding zones, TRAINING WEEKS ONLY
(diagnosis; never for the test week). Source: Energy-Charts API (Fraunhofer ISE),
CC BY 4.0. Writes data/neighbour_prices_training.csv (hourly, UTC, EUR/MWh).
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ZONES = ["FR", "NL", "BE", "AT", "CZ", "PL", "CH", "DK1", "DK2", "NO2", "SE3", "SE4"]
# Each training week with its two lead-in days, plus a day of margin. No September.
WINDOWS = [("2025-01-03", "2025-01-14"), ("2025-06-20", "2025-07-01")]
OUT = Path(__file__).resolve().parent / "data/neighbour_prices_training.csv"

frames = []
for start, end in WINDOWS:
    assert not start.startswith("2025-09") and not end.startswith("2025-09")
    for z in ZONES:
        cache = OUT.parent / f"raw_{z}_{start}.json"
        if cache.exists():
            d = json.loads(cache.read_text())
        else:
            url = f"https://api.energy-charts.info/price?bzn={z}&start={start}&end={end}"
            for attempt in range(6):
                try:
                    with urllib.request.urlopen(url, timeout=60) as r:
                        d = json.load(r)
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 429:
                        raise
                    time.sleep(20 * (attempt + 1))
            cache.write_text(json.dumps(d))
            time.sleep(5)
        s = pd.Series(d["price"], index=pd.to_datetime(d["unix_seconds"], unit="s"), name=z,
                      dtype=float)
        frames.append(s.resample("h").mean().to_frame().assign(window=start))
        print(z, start, len(s), flush=True)
wide = pd.concat([f.drop(columns="window") for f in frames], axis=0)
wide = wide.groupby(level=0).first().sort_index()
wide.index.name = "time_utc"
wide.to_csv(OUT)
print(wide.shape, wide.index.min(), wide.index.max())
