# SPDX-FileCopyrightText: : 2023- The PyPSA-Eur Authors
#
# SPDX-License-Identifier: MIT

"""
Workshop hook, run after the model is built and before it is solved.

Both changes keep the optimisation problem the same; they only cut the memory
the solve needs, so it fits on laptops with 8 GB:

1. PyPSA writes the limits of every fixed-capacity component as two
   one-variable constraints per snapshot (``<Component>-fix-<attr>-lower/upper``).
   Here they become bounds on the variable itself, which removes about half of
   the rows the solver has to load. The shadow prices of these limits
   (``mu_lower``/``mu_upper`` of fixed components) are no longer reported.
2. The LP file handed to the solver goes next to the results instead of /tmp,
   which on many Linux systems lives in RAM.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

# Net position limits of the bidding zone DE-LU, MW. Without them the model
# trades far more across borders than the market allowed (35 GW of exports at
# midday in June against 15 GW observed). Range of the measured net position
# in 2025 without September (Energy-Charts "Cross border electricity
# trading", hourly): export up to 18.0 GW, import up to 16.2 GW. A stand-in
# for the daily flow-based limits (JAO max net positions).
NET_POSITION_ZONE = ["DE", "LU"]
NET_EXPORT_MAX = 18.0e3
NET_IMPORT_MAX = 16.2e3


def fix_constraints_to_bounds(m):
    """Turn single-variable '-fix-' constraints into variable bounds; return rows moved."""
    moved = 0
    for name in [k for k in m.constraints if "-fix-" in k]:
        comp, rest = name.split("-fix-", 1)
        attr, side = rest.rsplit("-", 1)
        vname = f"{comp}-{attr}"
        d = m.constraints[name].data
        if vname not in m.variables or d.sizes.get("_term", 1) != 1:
            continue  # e.g. lines with losses (p - loss): keep as constraints
        if not bool(((d.coeffs == 1) | (d.labels == -1)).all()):
            continue
        var = m.variables[vname]
        rhs = d.rhs.where(d.labels != -1)  # NaN where the constraint is masked
        if side == "lower":
            cur = var.lower
            rhs = rhs.reindex_like(cur)
            var.lower = xr.where(rhs.isnull(), cur, np.maximum(cur, rhs)).transpose(
                *cur.dims
            )
        else:
            cur = var.upper
            rhs = rhs.reindex_like(cur)
            var.upper = xr.where(rhs.isnull(), cur, np.minimum(cur, rhs)).transpose(
                *cur.dims
            )
        moved += int((d.labels != -1).sum())
        m.remove_constraints(name)
    return moved


def custom_extra_functionality(n, snapshots, snakemake):
    """Keep the memory steps below; add your own constraints after them."""
    m = n.model
    rows = m.constraints.ncons
    moved = fix_constraints_to_bounds(m)
    print(f"Moved {moved:,} of {rows:,} rows to variable bounds", flush=True)

    if snakemake is not None:
        solver_dir = Path(snakemake.output[0]).parent.parent / "solver_tmp"
        solver_dir.mkdir(parents=True, exist_ok=True)
        m._solver_dir = solver_dir

    # Your own constraints go here, e.g. m.add_constraints(...).
    limit_net_position(n, m)


def limit_net_position(n, m):
    """Bound the hourly net export of the zone DE-LU over all AC and DC borders."""
    ac = n.buses.carrier == "AC"
    zone = n.buses.index[ac & n.buses.country.isin(NET_POSITION_ZONE)]
    outside = n.buses.index[ac & ~n.buses.country.isin(NET_POSITION_ZONE)]
    terms = []
    for c, var in (("Line", "Line-s"), ("Link", "Link-p")):
        df = n.static(c)
        if df.empty or var not in m.variables:
            continue
        sign = pd.Series(0.0, df.index)
        sign[df.bus0.isin(zone) & df.bus1.isin(outside)] = 1.0
        sign[df.bus0.isin(outside) & df.bus1.isin(zone)] = -1.0
        sign = sign[sign != 0]
        if sign.empty:
            continue
        flows = m.variables[var].sel(name=sign.index)
        coef = xr.DataArray(sign.values, coords={"name": sign.index}, dims="name")
        terms.append((flows * coef).sum("name"))
    if not terms:
        return
    net_export = sum(terms[1:], terms[0])
    m.add_constraints(net_export <= NET_EXPORT_MAX, name="DE-LU-net-export-max")
    m.add_constraints(net_export >= -NET_IMPORT_MAX, name="DE-LU-net-import-max")
    print(f"Limited net position of {NET_POSITION_ZONE} to "
          f"-{NET_IMPORT_MAX:.0f}..{NET_EXPORT_MAX:.0f} MW", flush=True)
