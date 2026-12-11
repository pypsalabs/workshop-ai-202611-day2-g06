# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Heat-driven must-run of German gas CHP, 2025 (task B5).

Gas CHP has to run when heat is needed, regardless of the power price. Its
output follows the outdoor temperature, so the must-run is higher in winter
than in summer. Steps:

1. Daily German mean temperature 2025, weighted by population, from the
   weather data the model already uses (ERA5 cutout).
2. Daily heat demand index: heating degree days below 15 °C plus a constant
   for hot water (20 % of the annual district heat).
3. Gas CHP output: 54 TWh per year (2023, BMWK KWKG evaluation / AGEB). Half
   is industrial CHP and runs flat; half is district heating and follows the
   heat demand index (the 50/50 split is our assumption).
4. Must-run = 65 % of that output: plants with rigid output fed in 63 to 66 %
   of CHP power in the periods the Bundesnetzagentur analysed
   (Bericht über die Mindesterzeugung 2019).
5. Location: German gas plants flagged CHP in the plant database, capacity per
   model bus. Only the distribution is used, not the capacity.

    pixi run python workshop/fit_chp.py

Writes data/backcast/chp_must_run_de_2025.csv (hourly MW, UTC),
data/backcast/chp_gas_bus_share.csv and workshop/figures/chp_must_run.png.
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from shapely import contains_xy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

CUTOUT = Path("/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc")
RES = ROOT / "resources/de-backcast-2025"
OUT_SERIES = ROOT / "data/backcast/chp_must_run_de_2025.csv"
OUT_SHARE = ROOT / "data/backcast/chp_gas_bus_share.csv"

GAS_CHP_TWH = 54.0          # gas CHP net electricity 2023 (BMWK KWKG evaluation)
DISTRICT_HEAT_SHARE = 0.5   # assumption: half district heating, half industry
HOT_WATER_SHARE = 0.2       # share of district heat that does not depend on temperature
HEATING_LIMIT_C = 15.0      # heating degree days below this daily mean
MUST_RUN_SHARE = 0.65       # BNetzA Mindesterzeugung 2019: 63-66 % rigid output

if __name__ == "__main__":
    # 1. population-weighted daily mean temperature in Germany
    shape = gpd.read_file(RES / "country_shapes.geojson").set_index("name").loc["DE", "geometry"]
    pop = xr.open_dataset(RES / "pop_layout_total.nc")["__xarray_dataarray_variable__"]
    xx, yy = np.meshgrid(pop.x.values, pop.y.values)
    mask = xr.DataArray(contains_xy(shape, xx, yy), coords=pop.coords, dims=pop.dims)
    weight = pop.where(mask, 0.0)
    weight = weight / weight.sum()
    temp = xr.open_dataset(CUTOUT)["temperature"]
    box = dict(x=slice(5.5, 15.5), y=slice(47.0, 55.5))
    t_hourly = (temp.sel(**box) * weight.sel(**box)).sum(["x", "y"]).to_series() - 273.15
    t_daily = t_hourly.resample("D").mean()

    # 2. heat demand index
    hdd = (HEATING_LIMIT_C - t_daily).clip(lower=0)
    hot_water = HOT_WATER_SHARE / (1 - HOT_WATER_SHARE) * hdd.mean()
    heat = hdd + hot_water
    heat = heat / heat.mean()  # mean 1 over the year

    # 3. and 4. gas CHP output and must-run, MW, hourly (flat within the day:
    # heat storages and the thermal inertia of the networks smooth the day)
    mean_mw = GAS_CHP_TWH * 1e6 / 8760
    output_daily = mean_mw * ((1 - DISTRICT_HEAT_SHARE) + DISTRICT_HEAT_SHARE * heat)
    must_run_daily = MUST_RUN_SHARE * output_daily
    must_run = must_run_daily.reindex(t_hourly.index, method="ffill")
    pd.DataFrame({"temperature_c": t_hourly.round(2), "must_run_mw": must_run.round(1)}).rename_axis(
        "time_utc").to_csv(OUT_SERIES)

    # 5. location key
    pp = pd.read_csv(RES / "powerplants.csv", index_col=0)
    chp = pp[(pp.Country == "DE") & (pp.Fueltype == "Natural Gas") & (pp.Set == "CHP")]
    share = (chp.groupby("bus").Capacity.sum() / chp.Capacity.sum()).rename("share")
    share.rename_axis("bus").round(6).to_csv(OUT_SHARE)

    m = must_run_daily
    print(f"temperature 2025: mean {t_daily.mean():.1f} C, Jan {t_daily['2025-01'].mean():.1f}, "
          f"Jun {t_daily['2025-06'].mean():.1f}")
    print(f"must-run GW: mean {m.mean()/1e3:.2f}, Jan {m['2025-01'].mean()/1e3:.2f}, "
          f"Jun {m['2025-06'].mean()/1e3:.2f}, min {m.min()/1e3:.2f}, max {m.max()/1e3:.2f}")
    print(f"weeks: 6-12 Jan {m['2025-01-06':'2025-01-12'].mean()/1e3:.2f} GW, "
          f"23-29 Jun {m['2025-06-23':'2025-06-29'].mean()/1e3:.2f} GW")
    north = pp.loc[chp.index, "lat"] >= 52.0
    print(f"gas CHP buses: {share.size}, share north of 52N "
          f"{chp.Capacity[north].sum() / chp.Capacity.sum():.2f}")

    st.use()
    fig, axes = plt.subplots(2, 1, figsize=(7.8, 4.6), sharex=True)
    axes[0].plot(t_daily.index, t_daily.values, color="#222222", lw=1.2)
    axes[0].axhline(HEATING_LIMIT_C, color=st.NEUTRAL, lw=1)
    axes[0].text(t_daily.index[5], HEATING_LIMIT_C + 0.8, "heating limit 15 °C", fontsize=7.5, color="#aaaaaa")
    axes[0].set_title("Daily mean temperature, population-weighted, °C", loc="left", fontsize=9)
    axes[1].plot(m.index, m.values / 1e3, color=st.GROUPS["Gas"], lw=1.6)
    axes[1].axhline(1.5, color=st.NEUTRAL, lw=1, ls="--")
    axes[1].text(m.index[150], 1.6, "before: flat 1.5 GW (A3)", fontsize=7.5, color="#aaaaaa")
    for a, b in [("2025-01-06", "2025-01-12"), ("2025-06-23", "2025-06-29")]:
        axes[1].axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#dcdcdc", alpha=0.6, lw=0)
    axes[1].text(pd.Timestamp("2025-01-14"), 5.3, "training weeks", fontsize=7.5, color="#222222")
    axes[1].set_title("Must-run of German gas CHP, GW", loc="left", fontsize=9)
    axes[1].set_ylim(0, None)
    fig.suptitle("Heat-driven CHP must-run in Germany, 2025", x=0.01, ha="left", fontweight="bold")
    fig.savefig(ROOT / "workshop/figures/chp_must_run.png", dpi=300)
