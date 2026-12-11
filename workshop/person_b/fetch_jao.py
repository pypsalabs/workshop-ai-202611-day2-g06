"""Download pre-auction Core flow-based limits (maxNetPos, maxExchanges) from JAO. No results."""
import json, sys, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
out = Path(sys.argv[1])
starts = ["2025-01-03T23", "2025-06-20T22", "2025-09-12T22"]
for s in starts:
    t0 = datetime.strptime(s, "%Y-%m-%dT%H")
    for d in range(9):
        f, t = t0 + timedelta(days=d), t0 + timedelta(days=d + 1)
        for ep in ["maxNetPos", "maxExchanges"]:
            fn = out / f"{ep}_{f:%Y-%m-%dT%H}.json"
            if fn.exists():
                continue
            url = (f"https://publicationtool.jao.eu/core/api/data/{ep}?FromUtc={f:%Y-%m-%dT%H}:00:00.000Z"
                   f"&ToUtc={t:%Y-%m-%dT%H}:00:00.000Z")
            for attempt in range(4):
                try:
                    with urllib.request.urlopen(url, timeout=120) as r:
                        data = json.load(r)
                    break
                except Exception as e:
                    print("retry", ep, f, e); time.sleep(5 * (attempt + 1))
            fn.write_text(json.dumps(data))
            print(ep, f, len(data.get("data", [])))
            time.sleep(0.5)
