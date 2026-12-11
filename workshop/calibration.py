# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Your calibration of the 2025 backcast.

``calibrate`` is called by ``scripts/backcast/solve_week.py`` for every week
and for both variants, after the week has been cut out of the 2025 network and
before it is solved. Change the network ``n`` in place. The baseline does
nothing here.

Your predictions for the test week (15 to 21 September 2025) are made with
this function too, so write changes that hold for any week of 2025. Changes
tuned to the observed prices or curtailment of the two training weeks fit
those weeks and not the test week.

Changes that need the full workflow (for example another number of nodes) go
into a config file instead; see workshop/BACKCAST.md.
"""

import pandas as pd
import pypsa

# --- Person A: price -------------------------------------------------------

# Fuel prices the cost data assumes (resources/<run>/costs_2025_processed.csv),
# EUR/MWh thermal. The network's marginal costs are built from these, so a new
# price enters as (new - old) / efficiency.
DEFAULT_FUEL = {"gas": 42.9003, "coal": 7.8202, "lignite": 7.9423}

# Gas: TTF front-month index of EEX, set on the second-to-last working day of
# the previous month, so it is known before every auction of the month
# (protergia.gr/en/home/natural-gas/ttf-prices-per-month). EUR/MWh, upper
# heating value.
TTF_FRONT_MONTH = {
    1: 45.058, 2: 48.140, 3: 50.700, 4: 41.960, 5: 35.622, 6: 35.340,
    7: 36.697, 8: 33.847, 9: 32.869, 10: 32.343, 11: 31.946, 12: 30.884,
}
# EWI Merit-Order Tool 2025, documentation (Tables 1 and 3): TTF times 1.11 for
# the lower heating value the plant efficiencies refer to, plus transport.
GAS_HHV_TO_LHV = 1.11
GAS_TRANSPORT = 0.5
# Hard coal: API2 mean of 07/2024 to 06/2025, 14.30, plus 1.25 transport.
# Lignite: not traded, mine-mouth cost 3.10 (EWI 2019), no transport. Studies
# range from 1.5 to 6.1, all well below the 7.94 of the cost data.
COAL = 14.30 + 1.25
LIGNITE = 3.10


def _fuel_prices(n: pypsa.Network) -> None:
    """Set 2025 fuel prices: monthly gas, yearly hard coal and lignite."""
    gen = n.generators
    for carrier, price in [("coal", COAL), ("lignite", LIGNITE)]:
        sel = gen.index[gen.carrier == carrier]
        n.generators.loc[sel, "marginal_cost"] += (
            price - DEFAULT_FUEL[carrier]
        ) / gen.efficiency[sel]

    # Gas changes from month to month, so its marginal cost becomes a time series.
    gas = gen.index[gen.carrier.isin(["CCGT", "OCGT"])]
    month = pd.Series(n.snapshots.month, index=n.snapshots)
    price = month.map(TTF_FRONT_MONTH) * GAS_HHV_TO_LHV + GAS_TRANSPORT
    delta = pd.DataFrame(
        {g: (price - DEFAULT_FUEL["gas"]) / gen.at[g, "efficiency"] for g in gas},
        index=n.snapshots,
    )
    n.generators_t.marginal_cost = n.generators_t.marginal_cost.drop(
        columns=gas, errors="ignore"
    ).join(delta.add(gen.marginal_cost[gas], axis=1))


def _price_changes(n: pypsa.Network) -> None:
    """All changes of Person A (price_mae), one step at a time."""
    _fuel_prices(n)


# --- Person B: curtailment -------------------------------------------------


def _curtailment_changes(n: pypsa.Network) -> None:
    """All changes of Person B (curtailment_daily_mae_gwh)."""


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """
    Adjust the network before it is solved.

    Parameters
    ----------
    n : pypsa.Network
        One week of 2025 plus lead-in days, hourly, fleet and grid fixed.
    variant : str
        "grid" (all line limits) or "market" (Germany and Luxembourg will be
        merged into one price zone right after this function returns).
    config : dict
        The full workflow configuration.
    """
    # Examples (remove the comment sign to try one):
    #
    # Gas price of 2025 instead of the model's default assumption:
    # gas = n.generators.carrier.isin(["CCGT", "OCGT"])
    # n.generators.loc[gas, "marginal_cost"] += (36.0 - 42.9) / n.generators.efficiency[gas]
    #
    # Let lines be loaded to 100 % instead of 70 %:
    # n.lines.s_max_pu = 1.0
    _price_changes(n)
    _curtailment_changes(n)
