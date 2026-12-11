# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Weather-dependent rating of German overhead lines, 2025 (task B9).

The static rating of an overhead line (EN 50182) assumes the worst case: 35 °C,
0.6 m/s of wind, full sun. German TSOs run a large part of their lines with
weather-dependent ratings (Freileitungsmonitoring, VDE-AR-N 4210-5; TenneT
about half of its German grid by 2018). In strong wind the lines in northern
Germany carry up to about 30 % more (BMWi Technologieübersicht; 50Hertz WAFB
leaflet). The model holds every line at the static rating times 0.7, so it
congests on exactly the windy days when the real grid has more room.

Steps:

1. For each line inside Germany of the 100-node model, the heat balance of
   IEEE 738 (atlite's line_rating, same conductor as PyPSA-Eur's
   build_line_rating: D 21.8 mm, 80 °C, emissivity and absorptivity 0.8),
   on the hourly 2025 weather of the cells along the line, the weakest cell
   counts.
2. Wind at conductor height: ERA5 gives 100 m; scaled to 40 m with the
   cutout's own shear exponent (power law).
3. Factor = current in this hour's weather / current at the static rating
   conditions, clipped to [1, 1.3]: never below the static rating, at most the
   30 % the TSOs report.

    pixi run python workshop/fit_dlr.py

Writes data/backcast/line_rating_factor_de_2025.csv (hourly, UTC, one column
per line) and workshop/figures/line_rating_factor.png.
"""

import sys
from pathlib import Path

import atlite
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa
import xarray as xr
from atlite.convert import convert_line_rating
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

CUTOUT = Path("/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc")
NETWORK = ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc"
OUT = ROOT / "data/backcast/line_rating_factor_de_2025.csv"

CONDUCTOR_HEIGHT_M = 40.0   # typical height of 380 kV conductors (towers 50-60 m, sag)
FACTOR_MAX = 1.3            # up to ~30 % more in strong wind (BMWi, 50Hertz)
CONDUCTOR = dict(D=0.0218, Ts=353, epsilon=0.8, alpha=0.8)  # as scripts/build_line_rating.py
# Static rating conditions (EN 50182): 35 °C, 0.6 m/s across the line, 900 W/m² sun.
REFERENCE = dict(temperature=308.15, wnd100m=0.6, wnd_azimuth=np.pi / 2, height=0.0,
                 influx_direct=900.0, solar_altitude=np.pi / 2, solar_azimuth=0.0)


def german_lines(n: pypsa.Network) -> gpd.GeoSeries:
    lines = n.lines[n.lines.bus0.str.startswith("DE") & n.lines.bus1.str.startswith("DE")]
    x, y = n.buses.x, n.buses.y
    return gpd.GeoSeries([LineString([(x[a], y[a]), (x[b], y[b])])
                          for a, b in zip(lines.bus0, lines.bus1)], index=lines.index, crs=4326)


if __name__ == "__main__":
    n = pypsa.Network(NETWORK)
    shapes = german_lines(n)

    cutout = atlite.Cutout(CUTOUT).sel(x=slice(5.0, 15.5), y=slice(47.0, 55.5))
    ds = cutout.data.load()
    ds["wnd100m"] = ds["wnd100m"] * (CONDUCTOR_HEIGHT_M / 100.0) ** ds["wnd_shear_exp"]
    cutout.data = ds

    # R cancels in the ratio; any constant works.
    da = cutout.line_rating(shapes, 1.0, **CONDUCTOR)
    imax = da.transpose("time", ...).to_pandas()
    imax.columns = shapes.index

    # Reference current: line north-south (psi = 0), wind from east, so across the line.
    iref = float(convert_line_rating(REFERENCE, 0.0, 1.0, **CONDUCTOR))
    factor = (imax / iref).clip(lower=1.0, upper=FACTOR_MAX)
    factor.index = pd.DatetimeIndex(ds.time.values, name="snapshot")
    factor.round(3).to_csv(OUT)

    lat = n.buses.y
    mid = (lat[n.lines.loc[factor.columns, "bus0"]].values
           + lat[n.lines.loc[factor.columns, "bus1"]].values) / 2
    north, south = factor.loc[:, mid >= 52.0], factor.loc[:, mid < 52.0]
    print(f"{factor.shape[1]} lines; mean factor north {north.values.mean():.3f}, "
          f"south {south.values.mean():.3f}; at cap {np.mean(factor.values >= FACTOR_MAX):.0%} of hours")
    for w in ["2025-01-06", "2025-06-23"]:
        sl = factor.loc[w: pd.Timestamp(w) + pd.Timedelta("7D")]
        print(w, "north mean", round(sl.loc[:, mid >= 52.0].values.mean(), 3),
              "south mean", round(sl.loc[:, mid < 52.0].values.mean(), 3))

    st.use()
    fig, ax = plt.subplots(figsize=(7.8, 3.2))
    for part, color in [(north, st.BLUE), (south, st.NEUTRAL)]:
        d = part.mean(axis=1).resample("D").mean()
        ax.plot(d.index, d.values, color=color, lw=1.3)
    st.legend_squares(ax, [(st.BLUE, "lines north of 52° N"), (st.NEUTRAL, "lines south of 52° N")],
                      loc="lower left")
    ax.set_ylim(1.0, FACTOR_MAX + 0.01)
    ax.set_title("Weather-dependent line rating in Germany, 2025, factor on the static rating (daily mean)",
                 loc="left")
    fig.savefig(ROOT / "workshop/figures/line_rating_factor.png", dpi=300)
