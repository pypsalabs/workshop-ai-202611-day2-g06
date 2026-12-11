"""
Diagnosis (training weeks only): how much of the German price error comes from the
neighbours' prices?

Each scenario fixes the price of some neighbouring zones to their OBSERVED day-ahead
price by adding, at every bus of the zone, a 100 GW supplier and a 100 GW buyer at
that price. Trade limits (lines, JAO Core limits, B3 cap, Nordic HVDC) and the German
model stay as in today's calibration. Market run only.

Not for the hand-in: observed prices of other zones are not allowed for the test week.

Writes results/prices.csv and results/scores.csv.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/calib_search"))
from evaluate import LEAD_IN, TZ, ZONE, Week, zone_price  # noqa: E402
from scripts.backcast.solve_week import drop_unused, merge_price_zone  # noqa: E402

OBS = pd.read_csv(HERE / "data/neighbour_prices_training.csv", index_col=0, parse_dates=True)
WEEKS = ["2025-01-06", "2025-06-23"]
GROUPS = {
    "FR": ["FR"], "NL": ["NL"], "BE": ["BE"], "AT": ["AT"], "CZ": ["CZ"], "PL": ["PL"],
    "CH": ["CH"], "DK": ["DK1", "DK2"], "Nordics": ["NO2", "SE3", "SE4"],
}
SCENARIOS = {"heute": [], "alle Nachbarn real": sum(GROUPS.values(), []),
             **{f"nur {k} real": v for k, v in GROUPS.items()}}


def zone_of_bus(n, bus: str) -> str | None:
    c = n.buses.at[bus, "country"]
    if c == "DK":
        return "DK1" if bus.startswith("DK0") else "DK2"
    if bus.startswith("EXT "):
        return bus.split()[1]
    return c


def fix_prices(n, zones: list[str]) -> None:
    """Make every bus of the given zones an unlimited market at its observed price."""
    buses = [b for b in n.buses.index[n.buses.carrier == "AC"]
             if zone_of_bus(n, b) in zones]
    if not buses:
        return
    if "observed market" not in n.carriers.index:
        n.add("Carrier", "observed market")
    price = OBS.reindex(n.snapshots).ffill().bfill()
    for b in buses:
        p = price[zone_of_bus(n, b)]
        n.add("Generator", f"{b} obs supply", bus=b, carrier="observed market", p_nom=1e5,
              marginal_cost=p)
        n.add("Generator", f"{b} obs demand", bus=b, carrier="observed market", p_nom=1e5,
              p_min_pu=-1.0, p_max_pu=0.0, marginal_cost=p)


def run(job):
    week, scenarios = job
    w = Week(week, threads=1)
    out = []
    for name in scenarios:
        n = w.base.copy()
        w.cal.calibrate(n, "market", {})
        fix_prices(n, SCENARIOS[name])
        drop_unused(n)
        merge_price_zone(n, ZONE)
        n.optimize(solver_name="copt",
                   extra_functionality=lambda n, s: w.cef.custom_extra_functionality(n, s, None),
                   transmission_losses=2, linearized_unit_commitment=True,
                   solver_options={"Threads": 1, "LpMethod": 2, "Crossover": 1, "Logging": 0})
        sns = n.snapshots[(n.snapshots >= w.start) & (n.snapshots < w.end)]
        price = zone_price(n, ZONE).loc[sns]
        out.append(pd.DataFrame({"week": week, "scenario": name, "time_utc": sns,
                                 "price_model": price.values,
                                 "price_observed": w.obs.reindex(sns).values}))
        print(week, name, round((price - w.obs.reindex(sns)).abs().mean(), 2), flush=True)
    return pd.concat(out)


if __name__ == "__main__":
    names = list(SCENARIOS)
    jobs = [(wk, names[i::2]) for wk in WEEKS for i in range(2)]  # 4 processes
    with ProcessPoolExecutor(4) as ex:
        df = pd.concat(ex.map(run, jobs))
    (HERE / "results").mkdir(exist_ok=True)
    df.to_csv(HERE / "results/prices.csv", index=False)
    df["err"] = df.price_model - df.price_observed
    s = df.groupby(["week", "scenario"]).err.agg(
        price_mae=lambda e: e.abs().mean(), price_bias="mean").reset_index()
    s.to_csv(HERE / "results/scores.csv", index=False)
    print(s.round(2).to_string())
