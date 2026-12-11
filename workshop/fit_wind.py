# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Fit the wind availability mapping used by ``calibrate()`` (task B1).

Measured German wind output 2025 (Energy-Charts public_power, CC BY 4.0,
September left out entirely because it holds the test week) is turned into a
capacity factor with the installed capacity of
``data/backcast/fleet_2025_reference.csv`` (linear between end of 2024 and end
of 2025). Measured output is after curtailment, so it is raised by the share
curtailed for grid congestion in 2024 (BNetzA/SMARD: offshore 4.56 TWh,
onshore 3.38 TWh, against 25.7 and 110.7 TWh generated). 2025 figures are not
used because the annual totals include the test week.

The model's hourly German fleet capacity factor (after moving offshore
capacity to the North Sea) is then mapped quantile by quantile onto that
corrected measured capacity factor.

    pixi run python workshop/fit_wind.py

Writes data/backcast/wind_cf_mapping.csv and
workshop/figures/wind_cf_mapping.png.
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workshop"))
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402
from calibration import WIND_CARRIERS, WIND_MAPPING, fleet_cf, reallocate_offshore  # noqa: E402

MEASURED = ROOT / "data/backcast/measured_wind_de_2025_without_september.csv"
NETWORK = ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc"
# share of available energy curtailed for congestion in 2024 (BNetzA/SMARD)
CURTAILED_SHARE = {
    "offwind": 4.562 / (25.7 + 4.562),
    "onwind": 3.384 / (110.7 + 3.384),
}
QUANTILES = np.linspace(0, 1, 201)

if __name__ == "__main__":
    measured = pd.read_csv(MEASURED, index_col=0, parse_dates=True)
    assert not (measured.index.month == 9).any(), "September must stay out"
    n = pypsa.Network(NETWORK)
    reallocate_offshore(n)

    mapping, series = {}, {}
    for key, carrier in WIND_CARRIERS.items():
        model = fleet_cf(n, carrier).reindex(measured.index)
        target = (measured[f"{key}_cf"] / (1 - CURTAILED_SHARE[key])).clip(upper=1)
        ok = model.notna() & target.notna()
        model, target = model[ok], target[ok]
        mapping[f"{key}_model"] = model.quantile(QUANTILES).values
        mapping[f"{key}_target"] = target.quantile(QUANTILES).values
        mapped = np.interp(model, mapping[f"{key}_model"], mapping[f"{key}_target"])
        series[key] = (model, target, pd.Series(mapped, model.index))
        print(
            f"{key}: model {model.mean():.3f}, mapped {mapped.mean():.3f}, "
            f"target {target.mean():.3f}, measured {measured[f'{key}_cf'].mean():.3f}; "
            f"corr model {model.corr(target):.3f}; "
            f"MAE model {(model - target).abs().mean():.3f} -> mapped {(series[key][2] - target).abs().mean():.3f}"
        )
    pd.DataFrame(mapping).round(5).to_csv(WIND_MAPPING, index=False)

    st.use()
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.4), sharey=True)
    for ax, key, name, col in zip(
        axes, ["onwind", "offwind"], ["Onshore", "Offshore"],
        [st.GROUPS["Onshore wind"], st.GROUPS["Offshore wind"]],
    ):
        ax.plot([0, 1], [0, 1], color=st.NEUTRAL, lw=1)
        ax.plot(mapping[f"{key}_model"], mapping[f"{key}_target"], color=col, lw=2)
        model, target, mapped = series[key]
        ax.set_title(f"{name}: mean {model.mean():.2f} → {mapped.mean():.2f}", loc="left", fontsize=9)
        ax.set_xlabel("Model capacity factor (before)")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    axes[0].text(0.97, 0.93, "unchanged", ha="right", fontsize=7.5, color="#aaaaaa")
    fig.suptitle(
        "Wind capacity factor mapping, Germany 2025, model to measured + curtailment",
        x=0.01, ha="left", fontweight="bold",
    )
    fig.savefig(ROOT / "workshop/figures/wind_cf_mapping.png", dpi=300)
