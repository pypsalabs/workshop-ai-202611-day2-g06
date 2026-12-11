# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
B11: German hard coal, highest hourly output per month (2024 and 2025 without
September) against what the model offers before and after the cap.

    pixi run python workshop/person_b/plot_coal_market.py <folder with Energy-Charts JSON>

The folder holds public_power_de_2024.json and pp_2025-MM-01.json (monthly
public_power downloads for DE). Writes workshop/figures/coal_market_fleet.png.
"""

import glob
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

COAL = "Fossil hard coal"
MODEL_BEFORE_GW = 15.3 * 0.8   # installed 15.3 GW, A2 unavailability 20 %
MODEL_AFTER_GW = 10.0          # B11: 2024 maximum


def hourly(path: Path) -> pd.Series:
    d = json.load(open(path))
    p = next(p for p in d["production_types"] if p["name"] == COAL)
    s = pd.Series(p["data"], index=pd.to_datetime(d["unix_seconds"], unit="s"), dtype=float)
    return s.resample("h").mean() / 1e3


if __name__ == "__main__":
    folder2024, folder2025 = Path(sys.argv[1]), Path(sys.argv[2])
    y24 = hourly(folder2024 / "public_power_de_2024.json")
    y25 = pd.concat([hourly(Path(f)) for f in sorted(glob.glob(str(folder2025 / "pp_2025-*.json")))])
    m24 = y24.groupby(y24.index.month).max()
    m25 = y25.groupby(y25.index.month).max().reindex(range(1, 13))
    # The October file starts at local midnight (30 Sep 22:00 UTC): no September value.
    m25[9] = float("nan")

    st.use()
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    x = range(1, 13)
    ax.axhline(MODEL_BEFORE_GW, color=st.NEUTRAL, lw=1.4)
    ax.axhline(MODEL_AFTER_GW, color=st.BLUE, lw=1.6)
    ax.text(12.6, MODEL_BEFORE_GW, "model before (12.2)", fontsize=7.5, color="#222222", va="center")
    ax.text(12.6, MODEL_AFTER_GW, "model with B11 (10.0)", fontsize=7.5, color="#222222", va="center")
    st.line(ax, x, m24.values, "#9e9e9e", label="2024")
    st.line(ax, x, m25.values, "#222222", label="2025")
    ax.set_xticks(list(x), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_xlim(0.6, 12.5)
    ax.set_ylim(0, 14)
    ax.set_title("German hard coal: highest hourly output per month, GW", loc="left")
    fig.text(0.01, -0.02, "Energy-Charts public_power; September 2025 left out (test week).",
             fontsize=7.5, color="#aaaaaa")
    fig.savefig(ROOT / "workshop/figures/coal_market_fleet.png", dpi=300, bbox_inches="tight")
