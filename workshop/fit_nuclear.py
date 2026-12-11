# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Seasonal availability of nuclear power in the neighbours, from 2024 (task B10).

The model lets every nuclear plant run at 100 % all year; A2's unavailability
covers fossil plants only. In reality a large part of the French fleet is off
for refuelling and maintenance from spring to autumn (planned years ahead and
announced under REMIT, so known before the auction). In June 2025 the model's
France was 30 EUR/MWh too cheap.

Availability per country and month = 95th percentile of the hourly nuclear
output in 2024 / nuclear capacity in operation through 2024 (end of 2023).
Nuclear runs at its available capacity whenever the price allows, so a high
percentile of the output tracks availability; the 95th leaves out single
hours with measurement spikes. 2024 is used for every week: it contains no
observed outcome of 2025.

    pixi run python workshop/fit_nuclear.py <folder with Energy-Charts JSON>

The folder holds public_power_<cc>_2024.json (api.energy-charts.info
/public_power, country=cc, 2024) for fr, be, ch, cz.

Writes data/backcast/nuclear_availability_by_month.csv and
workshop/figures/nuclear_availability.png.
"""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

OUT = ROOT / "data/backcast/nuclear_availability_by_month.csv"
# Nuclear capacity in operation through 2024, GW (Energy-Charts installed_power,
# end of 2023; Flamanville 3 only connected in December 2024).
CAPACITY_2024_GW = {"FR": 61.37, "BE": 3.93, "CH": 2.973, "CZ": 4.04}
QUANTILE = 1.0

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    rows = {}
    for cc, cap in CAPACITY_2024_GW.items():
        d = json.load(open(folder / f"public_power_{cc.lower()}_2024.json"))
        nuc = next(p for p in d["production_types"] if p["name"].lower().startswith("nuclear"))
        s = pd.Series(nuc["data"], index=pd.to_datetime(d["unix_seconds"], unit="s"), dtype=float)
        s = s.resample("h").mean()
        rows[cc] = (s.groupby(s.index.month).quantile(QUANTILE) / 1e3 / cap).clip(upper=1.0)
    av = pd.DataFrame(rows).rename_axis("month").round(3)
    av.to_csv(OUT)
    print(av.to_string())

    st.use()
    fig, ax = plt.subplots(figsize=(5.6, 3.0))
    colors = {"FR": st.BLUE, "BE": "#222222", "CH": st.NEUTRAL, "CZ": "#E69F00"}
    for cc in av:
        ax.plot(av.index, av[cc] * 100, color=colors[cc], lw=1.5, marker="o", ms=3)
        ax.text(12.2, av.at[12, cc] * 100, cc, fontsize=7.5, color="#222222", va="center")
    ax.set_xticks(range(1, 13), ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
    ax.set_ylim(0, 105)
    ax.set_title("Nuclear availability by month, from 2024 output, % of capacity", loc="left")
    fig.savefig(ROOT / "workshop/figures/nuclear_availability.png", dpi=300)
