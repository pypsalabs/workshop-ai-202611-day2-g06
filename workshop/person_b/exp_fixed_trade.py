# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Experiment (task 3.1, light): grid run with the market's cross-border trade.

Real redispatch starts from the market result: the TSOs re-dispatch German
plants, but the exchange with each neighbour stays as the market cleared it.
The standard grid run instead re-optimises everything, including exports.

This script rebuilds the grid run of a week exactly as solve_week.py does,
adds one soft constraint per neighbour country and hour (net exchange of DE-LU
with that country = market run; deviations cost SLACK_COST, because in the
copper-plate market some exchanges are physically impossible in the grid), solves, and scores the curtailment against the
existing market run. The workflow is not changed.

    pixi run python workshop/person_b/exp_fixed_trade.py 2025-01-06 2025-06-23
"""

import sys
from pathlib import Path

import pandas as pd
import pypsa
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts._helpers import mock_snakemake  # noqa: E402
from scripts.backcast.compute_metrics import curtailment  # noqa: E402
from scripts.backcast.common import week_window  # noqa: E402
from scripts.backcast.solve_week import (  # noqa: E402
    cut_week, drop_unused, load_function, prepare_dispatch)

ZONE = ["DE", "LU"]
OUT = Path("/home/coder/extdata/exp_fixed_trade")
# Cost of deviating from the market exchange (cross-border redispatch), EUR/MWh.
SLACK_COST = 1000.0


def border_flows(n, flows_by_comp=None):
    """Net export of the zone to each neighbour country: dict country -> list of (comp, name, sign)."""
    ac = n.buses.carrier == "AC"
    country = n.buses.country
    zone = n.buses.index[ac & country.isin(ZONE)]
    terms = {}
    for c in ("Line", "Link"):
        df = n.static(c)
        for name, r in df.iterrows():
            if r.bus0 in zone and r.bus1 in n.buses.index and ac[r.bus1] and country[r.bus1] not in ZONE:
                terms.setdefault(country[r.bus1], []).append((c, name, 1.0))
            elif r.bus1 in zone and r.bus0 in n.buses.index and ac[r.bus0] and country[r.bus0] not in ZONE:
                terms.setdefault(country[r.bus0], []).append((c, name, -1.0))
    return terms


def market_exchange(m):
    terms = border_flows(m)
    out = {}
    for cty, tl in terms.items():
        s = 0
        for c, name, sign in tl:
            s = s + sign * m.dynamic(c).p0[name]
        out[cty] = s
    return pd.DataFrame(out)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for week in sys.argv[1:]:
        snakemake = mock_snakemake("solve_week", week=week, variant="grid",
                                   configfiles=["config/config.backcast.yaml"])
        p = snakemake.params
        market = pypsa.Network(ROOT / f"results/de-backcast-2025/backcast/weeks/{week}/solved_market.nc")
        target = market_exchange(market)

        n = pypsa.Network(snakemake.input.network)
        cut_week(n, week, p.lead_in_days, p.timezone)
        prepare_dispatch(n, p.load_shedding_cost)
        load_function(str(ROOT / "workshop/calibration.py"), "calibrate")(n, "grid", snakemake.config)
        # As solve_week.py since B8: the grid run keeps the Nordic HVDC schedule of the market.
        load_function(str(ROOT / "workshop/calibration.py"), "calibrate_grid_from_market")(n, market)
        drop_unused(n)
        hook = load_function(str(ROOT / "data/custom_extra_functionality.py"), "custom_extra_functionality")
        terms = border_flows(n)

        def extra(n, sns):
            hook(n, sns, None)
            mdl = n.model
            for cty, tl in terms.items():
                if cty not in target:
                    continue
                expr = None
                for c, name, sign in tl:
                    var = mdl.variables["Line-s" if c == "Line" else "Link-p"].sel(name=name)
                    expr = sign * var if expr is None else expr + sign * var
                rhs = xr.DataArray(target[cty].reindex(sns).values, coords={"snapshot": sns}, dims="snapshot")
                up = mdl.add_variables(lower=0, coords=[sns], name=f"exchange-slack-up-{cty}")
                dn = mdl.add_variables(lower=0, coords=[sns], name=f"exchange-slack-dn-{cty}")
                mdl.add_constraints(expr - up + dn == rhs, name=f"fixed-exchange-{cty}")
                mdl.objective += SLACK_COST * (up.sum() + dn.sum())

        solving = p.solving
        status, cond = n.optimize(solver_name=solving["solver"]["name"], extra_functionality=extra,
                                  solver_options=solving["solver_options"][solving["solver"]["options"]],
                                  transmission_losses=solving["options"]["transmission_losses"])
        assert status == "ok", (status, cond)
        n.export_to_netcdf(OUT / f"{week}_grid_fixed.nc")

        _, start, end = week_window(week, p.lead_in_days, p.timezone)
        carriers = snakemake.config["backcast"]["curtailment_carriers"]
        obs = pd.read_csv(ROOT / f"data/backcast/observed/{week}.csv", index_col=0, parse_dates=True)["curtailment_mw"]
        old_grid = pypsa.Network(ROOT / f"results/de-backcast-2025/backcast/weeks/{week}/solved_grid.nc")
        for label, g in [("grid run as now", old_grid), ("grid run, market trade fixed", n)]:
            cur = (curtailment(g, "DE", carriers) - curtailment(market, "DE", carriers)).clip(lower=0)
            cur = cur[(cur.index >= start) & (cur.index < end)]
            daily = cur.resample("D").sum() / 1e3
            od = obs.reindex(cur.index).resample("D").sum() / 1e3
            rows.append(dict(week=week, variant=label, model_gwh=daily.sum(), observed_gwh=od.sum(),
                             daily_mae=(daily - od).abs().mean(),
                             **{d.strftime("%a %d"): round(v, 0) for d, v in daily.items()}))
            daily.to_csv(OUT / f"{week}_{'fixed' if 'fixed' in label else 'now'}_daily.csv")
    res = pd.DataFrame(rows)
    print(res.round(1).to_string())
    res.to_csv(OUT / "summary.csv", index=False)
