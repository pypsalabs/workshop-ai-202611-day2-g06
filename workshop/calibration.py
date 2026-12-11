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

from pathlib import Path

import numpy as np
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


# Average unavailability (planned revisions and forced outages) of thermal
# plants, from experience of past years: EWI Merit-Order Tool 2025,
# documentation, Table 5. Applied to all countries.
UNAVAILABILITY = {
    "lignite": 0.13, "coal": 0.20, "CCGT": 0.13, "OCGT": 0.13,
    "oil": 0.15, "waste": 0.15,
}


def _thermal_availability(n: pypsa.Network) -> None:
    """Reduce the available capacity of thermal plants by their unavailability."""
    for carrier, share in UNAVAILABILITY.items():
        sel = n.generators.index[n.generators.carrier == carrier]
        n.generators.loc[sel, "p_max_pu"] *= 1 - share
        cols = n.generators_t.p_max_pu.columns.intersection(sel)
        n.generators_t.p_max_pu[cols] *= 1 - share


# Biomass in Germany runs far below its capacity (fuel, heat demand, flexible
# biogas): 36 TWh public net generation from 9.1 GW in 2024, a capacity
# factor of 0.45 (Energy-Charts / Fraunhofer ISE). 2024 is used, because the
# 2025 total includes the test week.
BIOMASS_CF_DE = 36.0e6 / (9.1e3 * 8784)


def _biomass_availability(n: pypsa.Network) -> None:
    """Cap German biomass at its average capacity factor."""
    country = n.generators.bus.map(n.buses.country)
    sel = n.generators.index[(n.generators.carrier == "biomass") & (country == "DE")]
    n.generators.loc[sel, "p_max_pu"] = BIOMASS_CF_DE


def _biomass_must_run(n: pypsa.Network) -> None:
    """German biomass feeds in flat: about 70 % is biogas, mostly on fixed EEG
    tariffs or with digesters that cannot stop (UBA/DBFZ, AGEE-Stat 2025)."""
    country = n.generators.bus.map(n.buses.country)
    sel = n.generators.index[(n.generators.carrier == "biomass") & (country == "DE")]
    n.generators.loc[sel, "p_min_pu"] = n.generators.p_max_pu[sel]


# Must-run of conventional plants in Germany: the Bundesnetzagentur found a
# conventional generation base of about 13 to 14 GW in hours with negative
# prices in 2019 and 2020 (Bericht über die Mindesterzeugung, 2021), mostly
# for negative balancing reserve and heat supply. About 8 GW of it was
# nuclear, which no longer runs, leaving about 5.5 GW. Split between lignite
# (slow, mine-coupled, main reserve provider) and gas CHP: our assumption.
# Gas CHP (1.5 GW flat before) is replaced by the seasonal, heat-driven
# must-run of task B5, see chp_must_run() and workshop/PERSON_B.md.
MUST_RUN_DE_GW = {"lignite": 4.0}


def _must_run(n: pypsa.Network) -> None:
    """Keep a minimum output of German lignite and gas CHP in every hour."""
    country = n.generators.bus.map(n.buses.country)
    for carrier, gw in MUST_RUN_DE_GW.items():
        sel = n.generators.index[(n.generators.carrier == carrier) & (country == "DE")]
        n.generators.loc[sel, "p_min_pu"] = gw * 1e3 / n.generators.p_nom[sel].sum()


# Bids of German wind and solar by how they are paid under the EEG.
#
# Shares: FfE, "German electricity prices on EPEX Spot 2024" (as of Dec 2024):
# 72.4 GW (74.5 %) of PV and 47.4 GW (65.5 %) of wind get a fixed feed-in
# tariff or a market premium that the negative-price rule (§ 51 EEG) does not
# cut, so they keep producing at negative prices. About 60 GW of the PV is on
# the fixed tariff (Strommarkttreffen, 27.09.2024).
# Bids:
# - fixed tariff: the TSOs sell it on the day-ahead market, since 21.02.2025
#   with price limits between -200 and -100 EUR/MWh (§ 5 EEV) for plants they
#   can control, the rest at any price. We take the middle, -150.
# - market premium not cut by § 51 (plants from before 2016, small plants):
#   produce down to minus their premium, the support value minus the market
#   value. Old wind: about 85-90 support against a market value of about 65
#   (2024) -> -20. Old large PV (2010-2015): 100 and more against about 46
#   -> -100. Rough, from tariff tables, not fitted to prices.
# - plants under § 51 (no premium in negative hours) and plants out of the
#   EEG: bid their running cost, about 0 (left unchanged).
# Same shares for onshore and offshore wind; all tranches keep the weather
# profile and carrier of the generator they are split from.
PV_SHARE_FIT = 60.0 / 97.2
PV_SHARE_PREMIUM = 0.745 - PV_SHARE_FIT
WIND_SHARE_PREMIUM = 0.655
BID_TRANCHES_A4 = {  # first version, kept for reference
    "solar": [("fit", PV_SHARE_FIT, -150.0), ("premium", PV_SHARE_PREMIUM, -100.0)],
    "onwind": [("premium", WIND_SHARE_PREMIUM, -20.0)],
    "offwind-ac": [("premium", WIND_SHARE_PREMIUM, -20.0)],
}

# A9: tranches by support cohort from Hirth (2026), "Do wind and solar curtail at
# negative electricity prices?", arXiv 2609.10053, Figure 4: German fleet 2025 by
# curtailment threshold, cohort capacities from the plant register (installed
# capacity, not market outcomes). Solar, 117 GW: 63 GW no incentive at any price
# (fixed tariff, net metering), 9 GW ground-mounted <= 2015 in the market premium
# (-67 to -160), 28 GW in the 2016-2025 cohorts under the 6/4/3-hour rules (0 to
# -50: they keep the premium in short negative spells), 16 GW at 0. Wind, 78 GW:
# 1 GW fixed tariff, 2 GW offshore 2018-21 (-91 to -124), 53 GW in premium cohorts
# (0 to -41), 22 GW at 0. Deep ranges at their middle (-110); the rule and premium
# cohorts spread over their range (below).
# The paper's measured response rates are not used: those of 2025 include the
# test week, and applying them without the flexibility that absorbs the rest in
# reality (batteries, flexible demand) would push prices to the -150 tranche.
# Thresholds vary within a cohort (strike prices, spell lengths), so a cohort with
# a range of thresholds is spread evenly over four steps inside its range.
def _spread(name, share, low, high, steps=4):
    width = (high - low) / steps
    return [(f"{name}{i}", share / steps, low + width * (i + 0.5)) for i in range(steps)]


BID_TRANCHES = {
    "solar": [("fit", 63 / 117, -150.0), ("premium", 9 / 117, -110.0),
              *_spread("rule", 28 / 117, -50.0, 0.0)],      # rest 16/117 at 0
    "onwind": [("fit", 1 / 78, -150.0), ("offshore", 2 / 78, -110.0),
               *_spread("premium", 53 / 78, -41.0, 0.0)],   # rest 22/78 at 0
    "offwind-ac": [("fit", 1 / 78, -150.0), ("offshore", 2 / 78, -110.0),
                   *_spread("premium", 53 / 78, -41.0, 0.0)],
}
GEN_INPUT_ATTRS = [
    "bus", "control", "type", "p_nom", "p_nom_extendable", "p_nom_min",
    "p_nom_max", "p_min_pu", "p_max_pu", "carrier", "marginal_cost", "efficiency",
    "build_year", "lifetime", "capital_cost",
]


def _negative_bids(n: pypsa.Network) -> None:
    """Split German wind and solar into tranches bidding by their EEG payment."""
    for carrier, tranches in BID_TRANCHES.items():
        # Recomputed per carrier: the loop adds generators.
        country = n.generators.bus.map(n.buses.country)
        gens = n.generators.index[(n.generators.carrier == carrier) & (country == "DE")]
        static = n.generators.loc[gens]
        p_max_ts = n.generators_t.p_max_pu.reindex(columns=gens)
        rest = 1.0 - sum(share for _, share, _ in tranches)
        for suffix, share, bid in tranches:
            names = gens + f" {suffix}"
            attrs = {a: static[a].values for a in GEN_INPUT_ATTRS}
            for a in ("p_nom", "p_nom_min", "p_nom_max"):
                attrs[a] = static[a].values * share
            attrs["marginal_cost"] = static.marginal_cost.values + bid
            ts = p_max_ts.dropna(axis=1, how="all")
            n.add("Generator", names, **attrs)
            n.generators_t.p_max_pu[ts.columns + f" {suffix}"] = ts.values
        # The original generators keep the share that bids about 0.
        for a in ("p_nom", "p_nom_min", "p_nom_max"):
            n.generators.loc[gens, a] = static[a] * rest


# Linearised unit commitment of thermal plants (task 2.2), all countries.
# Parameters: PyPSA-Eur's data/unit_commitment.csv (minimum stable load,
# minimum up and down time in hours, start-up cost in EUR per MW of capacity).
# Each clustered generator is a fleet; its status is the share of it online.
UC_CARRIERS = ["OCGT", "CCGT", "coal", "lignite"]
UC_ATTRS = ["p_min_pu", "min_up_time", "min_down_time", "start_up_cost"]


def _must_run_blocks(n: pypsa.Network) -> None:
    """
    Turn the A3 must-run of German lignite and gas CHP into fixed blocks.

    With unit commitment, ``p_min_pu`` is the minimum load of a running unit,
    so the must-run gets its own non-committable generators that always run
    at their availability. Same total (MUST_RUN_DE_GW), split by capacity.
    """
    for carrier, gw in MUST_RUN_DE_GW.items():
        # Recomputed per carrier: the loop adds generators.
        country = n.generators.bus.map(n.buses.country)
        sel = n.generators.index[(n.generators.carrier == carrier) & (country == "DE")]
        static = n.generators.loc[sel]
        avail = static.p_max_pu
        block_nom = gw * 1e3 * static.p_nom / static.p_nom.sum() / avail
        names = sel + " must-run"
        attrs = {a: static[a].values for a in GEN_INPUT_ATTRS}
        attrs.update(p_nom=block_nom.values, p_nom_min=block_nom.values,
                     p_nom_max=block_nom.values, p_min_pu=avail.values)
        n.add("Generator", names, **attrs)
        rest = static.p_nom - block_nom
        for a in ("p_nom", "p_nom_min", "p_nom_max"):
            n.generators.loc[sel, a] = rest
        n.generators.loc[sel, "p_min_pu"] = 0.0
        # Gas has a monthly marginal cost series; the block gets the same.
        mc = n.generators_t.marginal_cost
        cols = mc.columns.intersection(sel)
        if len(cols):
            n.generators_t.marginal_cost[cols + " must-run"] = mc[cols].values


def _split_must_run_series(n: pypsa.Network, sel: pd.Index) -> None:
    """
    Split off a time-varying must-run (``generators_t.p_min_pu``, e.g. B5's
    heat-driven CHP) as a non-committable block, so that unit commitment
    cannot switch it off. The block keeps the hourly minimum output in MW.
    """
    p_min_t = n.generators_t.p_min_pu
    for gen in p_min_t.columns.intersection(sel):
        static = n.generators.loc[gen]
        avail = static.p_max_pu
        must_mw = p_min_t[gen] * static.p_nom
        block = min(must_mw.max() / avail, static.p_nom)
        if block <= 0:
            continue
        name = gen + " must-run"
        attrs = {a: static[a] for a in GEN_INPUT_ATTRS}
        attrs.update(p_nom=block, p_nom_min=block, p_nom_max=block, p_min_pu=0.0)
        n.add("Generator", name, **attrs)
        n.generators_t.p_min_pu[name] = (must_mw / block).clip(upper=avail)
        mc = n.generators_t.marginal_cost
        if gen in mc:
            n.generators_t.marginal_cost[name] = mc[gen]
        n.generators_t.p_min_pu = n.generators_t.p_min_pu.drop(columns=gen)
        for a in ("p_nom", "p_nom_min", "p_nom_max"):
            n.generators.at[gen, a] = static.p_nom - block


def _unit_commitment(n: pypsa.Network) -> None:
    """Make thermal plants committable with linearised start-up costs."""
    uc = pd.read_csv(HERE.parent / "data/unit_commitment.csv", index_col=0)
    g = n.generators
    sel = g.index[g.carrier.isin(UC_CARRIERS) & ~g.index.str.endswith(" must-run")]
    _split_must_run_series(n, sel)
    g = n.generators
    n.generators.loc[sel, "committable"] = True
    for attr in UC_ATTRS:
        values = g.carrier[sel].map(uc.loc[attr]).astype(float)
        if attr == "start_up_cost":
            values *= g.p_nom[sel]  # EUR/MW -> EUR per start of the fleet
        n.generators.loc[sel, attr] = values


# A8: French nuclear availability by month, GW. The model had one yearly factor
# (0.715 of 65.7 GW = 47 GW in every month), but EDF schedules its refuelling
# outages in summer. Seasonal profile from the previous year: French nuclear net
# generation 2024 by month (Energy-Charts, workshop/fr_nuclear/), plus the usual
# gap between availability and output (Argus: 1-2 GW, about 4 GW in April to
# August when EDF modulates). 2024 is a closed year, so nothing is taken from 2025.
FR_NUCLEAR_GEN_2024_GW = {
    1: 48.1, 2: 44.0, 3: 40.1, 4: 36.9, 5: 37.2, 6: 36.5,
    7: 38.2, 8: 38.2, 9: 37.9, 10: 40.0, 11: 45.6, 12: 49.1,
}
FR_NUCLEAR_GAP_GW = {m: 4.0 if 4 <= m <= 8 else 1.5 for m in range(1, 13)}


def _fr_nuclear_seasonal(n: pypsa.Network) -> None:
    """Set the availability of French nuclear to the monthly profile, in GW."""
    g = n.generators
    sel = g.index[(g.carrier == "nuclear") & (g.bus.map(n.buses.country) == "FR")]
    if sel.empty:
        return
    month = pd.Series(n.snapshots.month, index=n.snapshots)
    avail_gw = month.map(FR_NUCLEAR_GEN_2024_GW) + month.map(FR_NUCLEAR_GAP_GW)
    pu = (avail_gw * 1e3 / g.p_nom[sel].sum()).clip(upper=1.0)
    n.generators_t.p_max_pu = n.generators_t.p_max_pu.drop(columns=sel, errors="ignore").join(
        pd.DataFrame({gen: pu for gen in sel}, index=n.snapshots))


def _price_changes(n: pypsa.Network) -> None:
    """All changes of Person A (price_mae), one step at a time."""
    _fuel_prices(n)
    _thermal_availability(n)
    _biomass_availability(n)
    # A3 must-run, as fixed blocks since 2.2 (unit commitment); was _must_run(n).
    _must_run_blocks(n)
    _biomass_must_run(n)
    # A8: seasonal French nuclear availability.
    _fr_nuclear_seasonal(n)


# --- Person B: curtailment -------------------------------------------------


HERE = Path(__file__).resolve().parent
WIND_MAPPING = HERE.parent / "data/backcast/wind_cf_mapping.csv"

# Offshore wind in the Baltic Sea at the end of 2024, GW (Deutsche WindGuard,
# "Status des Offshore-Windenergieausbaus in Deutschland, Jahr 2024"). No new
# Baltic farm went online in 2025; all additions were in the North Sea.
OFFSHORE_BALTIC_GW = 1.8
# Model buses east of this longitude lie on the Baltic coast.
BALTIC_MIN_LON = 11.0

WIND_CARRIERS = {"onwind": "onwind", "offwind": "offwind-ac"}


def german_wind(n: pypsa.Network, carrier: str) -> pd.Index:
    g = n.generators
    return g.index[(g.carrier == carrier) & (g.bus.map(n.buses.country) == "DE")]


def fleet_cf(n: pypsa.Network, carrier: str) -> pd.Series:
    """Capacity-weighted hourly capacity factor of a German wind carrier."""
    gi = german_wind(n, carrier)
    p_nom = n.generators.p_nom[gi]
    return n.generators_t.p_max_pu[gi].mul(p_nom).sum(axis=1) / p_nom.sum()


def reallocate_offshore(n: pypsa.Network) -> None:
    """
    Move German offshore capacity from the Baltic to the North Sea.

    PyPSA-Eur spreads the national total by near-shore potential, which puts
    half of it at Baltic nodes. In reality about 80 % is in the North Sea. The
    total and the distribution between nodes within each sea are kept.
    """
    gi = german_wind(n, WIND_CARRIERS["offwind"])
    p_nom = n.generators.p_nom[gi]
    baltic = n.buses.x[n.generators.bus[gi]].values > BALTIC_MIN_LON
    total = p_nom.sum()
    target_baltic = min(OFFSHORE_BALTIC_GW * 1e3, total)
    p_nom[baltic] *= target_baltic / p_nom[baltic].sum()
    p_nom[~baltic] *= (total - target_baltic) / p_nom[~baltic].sum()
    n.generators.loc[gi, "p_nom"] = p_nom
    for attr in ("p_nom_min", "p_nom_max"):
        n.generators.loc[gi, attr] = p_nom


def map_wind_availability(n: pypsa.Network, mapping: pd.DataFrame) -> None:
    """
    Map the hourly German fleet capacity factor of onshore and offshore wind
    onto the distribution of measured 2025 output (curtailment added back).

    Every German generator of the carrier is scaled by the same factor in a
    given hour, so the spatial pattern of the weather is kept.
    """
    for key, carrier in WIND_CARRIERS.items():
        gi = german_wind(n, carrier)
        cf = fleet_cf(n, carrier)
        target = np.interp(cf, mapping[f"{key}_model"], mapping[f"{key}_target"])
        ratio = pd.Series(np.where(cf > 1e-3, target / cf.clip(lower=1e-3), 1.0), cf.index)
        n.generators_t.p_max_pu[gi] = (
            n.generators_t.p_max_pu[gi].mul(ratio, axis=0).clip(0.0, 1.0)
        )


# Share of German PV capacity in rooftop systems below 100 kW (Fraunhofer ISE,
# MaStR evaluation, Feb 2024: <10 kW 17 %, 10-20 kW ~11 %, 20-30 kW 8 %,
# 30-100 kW ~12 %). These are not in Redispatch 2.0 and cannot be curtailed by
# the transmission system operators.
SOLAR_SMALL_SHARE = 0.5
# Dispatch reward that keeps them in operation in the grid run; they are only
# curtailed when nothing else can resolve a congestion.
SOLAR_SMALL_REWARD = -500.0


def split_small_solar(n: pypsa.Network) -> None:
    """
    Split every German solar generator into a controllable part and a part of
    small rooftop systems that TSO redispatch cannot reach (grid run only).

    Both keep carrier "solar", so the scored curtailment still counts them.
    """
    g = n.generators
    gi = g.index[(g.carrier == "solar") & (g.bus.map(n.buses.country) == "DE")]
    total_before = g.p_nom[gi].sum()
    small = g.loc[gi].copy()
    small.index = gi + " small"
    for attr in ("p_nom", "p_nom_min", "p_nom_max"):
        small[attr] = g.loc[gi, attr].values * SOLAR_SMALL_SHARE
        n.generators.loc[gi, attr] = g.loc[gi, attr] * (1 - SOLAR_SMALL_SHARE)
    small["marginal_cost"] = SOLAR_SMALL_REWARD
    p_max_pu = n.generators_t.p_max_pu[gi].copy()
    p_max_pu.columns = small.index
    attrs = ["bus", "carrier", "p_nom", "p_nom_min", "p_nom_max", "marginal_cost",
             "efficiency", "build_year", "lifetime"]
    n.add("Generator", small.index, p_max_pu=p_max_pu,
          **{a: small[a] for a in attrs if a in small})
    total_after = n.generators.p_nom[gi].sum() + n.generators.p_nom[small.index].sum()
    assert np.isclose(total_before, total_after), "solar capacity changed in split"


# Where German offshore wind lands, by model bus (nearest bus to the onshore
# grid connection point), MW of grid connection in operation by end of 2024.
# North Sea: TenneT project list (tennet.eu, Offshore-Projekte Deutschland).
# Connection points: TenneT project pages; DolWin5 and BorWin5 (2025) are left
# out, because their start dates within 2025 are uncertain.
#   DE0 56 (Emsland): Diele (BorWin1 400, BorWin2 800) and Dörpen West
#                     (DolWin1 800, DolWin2 916, DolWin3 900)
#   DE0 36 (Jade/Ems coast): Emden Ost (BorWin3 900, DolWin6 900; the 380 kV
#                     line runs to Conneforde), and the AC farms alpha ventus 60
#                     (Hagermarsch), Riffgat 113 (Emden), Nordergründe 111
#                     (Inhausen)
#   DE0 44 (Büttel): HelWin1 576, HelWin2 690, SylWin1 864
# Baltic Sea (50Hertz): Lubmin (Baltic 2 288, Wikinger 350, Arkona 385, Baltic
# Eagle 476) -> DE0 37; Bentwisch (Baltic 1 48) -> DE0 62.
OFFSHORE_LANDING_MW = {
    "north": {"DE0 56AC": 3816.0, "DE0 36AC": 2084.0, "DE0 44AC": 2130.0},
    "baltic": {"DE0 37AC": 1499.0, "DE0 62AC": 48.0},
}


def connect_offshore_at_landing_points(n: pypsa.Network) -> None:
    """
    Feed German offshore wind in at the buses where the farms are connected.

    PyPSA-Eur attaches offshore wind to the coastal buses next to the sea
    area with the most potential, so in the North Sea it lands near Kiel and
    Hamburg and not in the Emsland. After ``reallocate_offshore`` set the
    total of each sea, this replaces the generators of each sea by one
    generator per landing bus, with the capacity-weighted profile of that sea.
    """
    gi = german_wind(n, WIND_CARRIERS["offwind"])
    baltic = pd.Series(n.buses.x[n.generators.bus[gi]].values > BALTIC_MIN_LON, gi)
    p_max = n.generators_t.p_max_pu
    template = n.generators.loc[gi[0]]
    for sea, landing in OFFSHORE_LANDING_MW.items():
        old = gi[baltic.values] if sea == "baltic" else gi[~baltic.values]
        p_nom = n.generators.p_nom[old]
        profile = p_max[old].mul(p_nom, axis=1).sum(axis=1) / p_nom.sum()
        share = pd.Series(landing) / sum(landing.values())
        names = pd.Index([f"{bus} offwind-ac landing" for bus in share.index])
        n.remove("Generator", old)
        n.add(
            "Generator", names, bus=share.index, carrier=template.carrier,
            p_nom=(share * p_nom.sum()).values, p_nom_min=(share * p_nom.sum()).values,
            p_nom_max=(share * p_nom.sum()).values,
            marginal_cost=template.marginal_cost, efficiency=template.efficiency,
            p_max_pu=pd.DataFrame({nm: profile for nm in names}),
        )


CHP_MUST_RUN = HERE.parent / "data/backcast/chp_must_run_de_2025.csv"
CHP_BUS_SHARE = HERE.parent / "data/backcast/chp_gas_bus_share.csv"


def chp_must_run(n: pypsa.Network) -> None:
    """
    Heat-driven must-run of German gas CHP (task B5, fitted by
    workshop/fit_chp.py): about 6 GW on cold winter days, 2.4 GW in summer.

    The national hourly must-run is spread over model buses by the gas CHP
    capacity of the plant database, and within a bus over its gas generators
    (CCGT first) by capacity. It applies in both runs: heat demand is physical.
    """
    must_run = pd.read_csv(CHP_MUST_RUN, index_col=0, parse_dates=True)["must_run_mw"]
    must_run = must_run.reindex(n.snapshots)
    share = pd.read_csv(CHP_BUS_SHARE, index_col=0)["share"]
    g = n.generators
    gas = g.index[g.carrier.isin(["CCGT", "OCGT"]) & (g.bus.map(n.buses.country) == "DE")]
    weight = pd.Series(0.0, index=gas)
    for bus, sh in share.items():
        cand = gas[(g.bus[gas] == bus) & (g.carrier[gas] == "CCGT")]
        if cand.empty:
            cand = gas[g.bus[gas] == bus]
        if cand.empty:
            continue
        weight[cand] += sh * g.p_nom[cand] / g.p_nom[cand].sum()
    weight = weight[weight > 0] / weight.sum()
    gens = weight.index
    p_min = pd.DataFrame(np.outer(must_run.values, weight.values), index=n.snapshots,
                         columns=gens) / g.p_nom[gens]
    p_max = pd.DataFrame({c: n.generators_t.p_max_pu[c] if c in n.generators_t.p_max_pu
                          else g.at[c, "p_max_pu"] for c in gens}, index=n.snapshots)
    p_min = p_min.clip(upper=p_max)
    n.generators_t.p_min_pu = n.generators_t.p_min_pu.drop(
        columns=gens, errors="ignore").join(p_min)


NORDIC_PRICES = HERE.parent / "data/backcast/nordic_prices_previous_month_by_hour.csv"
# Interconnectors from the modelled countries to Norway and Sweden, which the
# model leaves out (BACKCAST.md, "Known limits"). Nominal capacities from the
# TSO project pages; the landing point picks the nearest model bus.
NORDIC_LINKS = [
    # name, country, landing lon, lat, external zone, MW
    ("NordLink", "DE", 9.37, 53.92, "NO2", 1400.0),
    ("Baltic Cable", "DE", 10.80, 53.90, "SE4", 600.0),
    ("Skagerrak", "DK", 9.58, 56.48, "NO2", 1700.0),
    ("Konti-Skan", "DK", 10.12, 57.07, "SE3", 715.0),
    ("Oresund", "DK", 12.55, 55.70, "SE4", 1300.0),
    ("NorNed", "NL", 6.83, 53.44, "NO2", 700.0),
    ("SwePol", "PL", 16.95, 54.50, "SE4", 600.0),
]
NORDIC_LOCATION = {"NO2": (7.0, 58.5), "SE3": (14.0, 59.0), "SE4": (13.5, 56.0)}


def add_nordic_markets(n: pypsa.Network) -> None:
    """
    Connect the model to Norway and Sweden (task 2.1, B8).

    Each Nordic zone is a price taker: it buys or sells any amount at the
    previous month's mean day-ahead price for that hour of the day
    (Energy-Charts), which is known before every auction of the week. Nordic
    hydro prices its water against the coupled continental market, so the
    typical daily shape matters (evening premium). GB, IT and ES are left
    out: their prices follow their own wind and solar hour by hour.
    """
    month = n.snapshots[len(n.snapshots) // 2].month
    prices = pd.read_csv(NORDIC_PRICES, index_col=[0, 1])
    if month not in prices.index.get_level_values(0):
        print(f"No Nordic prices for month {month}; Nordic markets left out", flush=True)
        return
    by_hour = prices.loc[month]
    if "nordic market" not in n.carriers.index:
        n.add("Carrier", "nordic market")
    cap = {}
    for name, cty, lon, lat, zone, mw in NORDIC_LINKS:
        cand = n.buses[(n.buses.carrier == "AC") & (n.buses.country == cty)]
        if cand.empty:
            continue
        bus = ((cand.x - lon) ** 2 + (cand.y - lat) ** 2).idxmin()
        ext = f"EXT {zone}"
        if ext not in n.buses.index:
            x, y = NORDIC_LOCATION[zone]
            n.add("Bus", ext, carrier="AC", country=zone[:2], x=x, y=y)
        n.add("Link", f"{name} {bus}-{zone}", bus0=bus, bus1=ext, carrier="DC",
              p_nom=mw, p_min_pu=-1.0, efficiency=1.0)
        cap[zone] = cap.get(zone, 0.0) + mw
    for zone, mw in cap.items():
        cost = pd.Series(by_hour[zone].reindex(n.snapshots.hour).values, index=n.snapshots)
        n.add("Generator", f"EXT {zone} market", bus=f"EXT {zone}", carrier="nordic market",
              p_nom=mw, p_min_pu=-1.0, p_max_pu=1.0, marginal_cost=cost)


def calibrate_grid_from_market(n: pypsa.Network, market: pypsa.Network) -> None:
    """
    Grid run only (B8b): HVDC links to Norway and Sweden follow their market
    schedule hour by hour, as market-coupled HVDC links do in reality. TSOs
    do not use them freely for redispatch. Called by solve_week.py with the
    solved market run of the same week.
    """
    links = n.links.index[n.links.bus1.str.startswith("EXT ")]
    links = links.intersection(market.links.index)
    if links.empty:
        return
    sched = market.links_t.p0[links].reindex(n.snapshots) / n.links.p_nom[links]
    sched = sched.clip(-1.0, 1.0)
    for attr in ("p_min_pu", "p_max_pu"):
        df = getattr(n.links_t, attr)
        setattr(n.links_t, attr, df.drop(columns=links, errors="ignore").join(sched))
    print(f"Grid run: {len(links)} Nordic HVDC links fixed to the market schedule", flush=True)


# B11: hard coal in the German day-ahead market. Part of the 15.3 GW installed sits
# in grid reserve or capacity reserve and is not offered in the market. At
# prices far above coal's cost (January 2024, up to 165 EUR/MWh in January
# 2025) German hard coal never produced more than 10.0 GW in 2024 (Energy-Charts
# public_power, hourly). The model offered 12.2 GW after A2. 2024 data, so
# known before every week of 2025. The 2024 maximum already includes outages,
# so it replaces A2's 20 % for German coal.
COAL_MARKET_GW_DE = 10.0


def coal_market_fleet(n: pypsa.Network) -> None:
    country = n.generators.bus.map(n.buses.country)
    sel = n.generators.index[(n.generators.carrier == "coal") & (country == "DE")]
    n.generators.loc[sel, "p_max_pu"] = COAL_MARKET_GW_DE * 1e3 / n.generators.p_nom[sel].sum()
    n.generators_t.p_max_pu = n.generators_t.p_max_pu.drop(columns=sel, errors="ignore")


# B10: seasonal nuclear availability of the neighbours (refuelling and
# maintenance), from 2024 output, see workshop/fit_nuclear.py.
NUCLEAR_AVAILABILITY = HERE.parent / "data/backcast/nuclear_availability_by_month.csv"


def nuclear_availability(n: pypsa.Network) -> None:
    av = pd.read_csv(NUCLEAR_AVAILABILITY, index_col=0)
    country = n.generators.bus.map(n.buses.country)
    for cc in av.columns:
        sel = n.generators.index[(n.generators.carrier == "nuclear") & (country == cc)]
        if sel.empty:
            continue
        pu = av[cc].reindex(n.snapshots.month).values
        df = pd.DataFrame({g: n.generators.at[g, "p_max_pu"] * pu for g in sel}, index=n.snapshots)
        n.generators_t.p_max_pu = n.generators_t.p_max_pu.drop(columns=sel, errors="ignore").join(df)


# B9: weather-dependent rating of German overhead lines (Freileitungsmonitoring),
# fitted by workshop/fit_dlr.py from the model's own 2025 weather: factor on the
# static rating, between 1 and 1.3 (BMWi, 50Hertz: up to ~30 % in strong wind).
LINE_RATING = HERE.parent / "data/backcast/line_rating_factor_de_2025.csv"


def weather_dependent_line_rating(n: pypsa.Network) -> None:
    factor = pd.read_csv(LINE_RATING, index_col=0, parse_dates=True)
    factor = factor.reindex(n.snapshots)[[c for c in factor.columns if c in n.lines.index]]
    n.lines_t.s_max_pu = factor.mul(n.lines.s_max_pu[factor.columns], axis=1)
    print(f"Grid run: weather-dependent rating on {factor.shape[1]} German lines, "
          f"mean factor {factor.values.mean():.3f}", flush=True)


def _curtailment_changes(n: pypsa.Network, variant: str) -> None:
    """All changes of Person B (curtailment_daily_mae_gwh)."""
    # B1: wind. Fitted by workshop/fit_wind.py, see workshop/TASKS.md.
    reallocate_offshore(n)
    connect_offshore_at_landing_points(n)
    map_wind_availability(n, pd.read_csv(WIND_MAPPING))
    # B8: Norway and Sweden as price-taking markets behind their interconnectors.
    add_nordic_markets(n)
    # B5: heat-driven gas CHP must-run, higher in winter (both runs).
    chp_must_run(n)
    # B11: German hard coal capped at its 2024 maximum output (both runs).
    coal_market_fleet(n)
    # B10: nuclear availability by month from 2024, tried and NOT adopted
    # (PERSON_B.md): June price 16.7 -> 15.7, but Jan price 21.1 -> 23.5 and
    # June curtailment 14 -> 28 (more export at midday).
    # nuclear_availability(n)
    # B2: small rooftop PV is out of reach of TSO redispatch.
    if variant == "grid":
        split_small_solar(n)
    # B9: weather-dependent line rating, tried and NOT adopted (PERSON_B.md):
    # the factor sits at its 1.3 cap in 92 % of hours, curtailment falls to half
    # of observed in both weeks (MAE Jan 15.2 -> 21.6, Jun 14.0 -> 17.3).
    # if variant == "grid":
    #     weather_dependent_line_rating(n)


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
    _curtailment_changes(n, variant)
    # A5 (2.2, Person A): linearised unit commitment, market run only. In the
    # grid run it takes 195 s instead of 25 s per solve. After B's changes, so
    # that B5's CHP must-run is split off as a block and stays in force.
    # Needs linearized_unit_commitment=True in scripts/backcast/solve_week.py.
    if variant == "market":
        _unit_commitment(n)
    # A4 (Person A): bids of wind and solar, market run only, where the price
    # is set. In the grid run B2 already handles small rooftop PV. Last, so
    # that B1 sees whole generators.
    if variant == "market":
        _negative_bids(n)
