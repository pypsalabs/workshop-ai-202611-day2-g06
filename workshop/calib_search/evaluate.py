"""
Price score of one week's market run for a parameter vector theta.

Reproduces scripts/backcast/solve_week.py (market variant) and the price part of
scripts/backcast/compute_metrics.py, but keeps the cut week in memory, so a
search only pays for calibrate() and the solve.

Parameters (all within the ranges of the sources in workshop/calibration.py):
  lignite_mr_gw   German lignite must-run, GW            default 4.0   range 2-6
  unavail_scale   factor on the EWI unavailabilities      default 1.0   range 0.7-1.3
  wind_bid        bid of wind with unrestricted premium   default -20   range -40 to -5
  startup_scale   factor on PyPSA-Eur start-up costs      default 1.0   range 0.5-2.0
"""

import importlib.util
import logging
import sys
import time
from pathlib import Path

import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.backcast.common import week_window  # noqa: E402
from scripts.backcast.compute_metrics import zone_price  # noqa: E402
from scripts.backcast.solve_week import (  # noqa: E402
    cut_week, drop_unused, merge_price_zone, prepare_dispatch)

for name in ("pypsa", "linopy", "gurobipy", "coptpy"):
    logging.getLogger(name).setLevel(logging.ERROR)

LEAD_IN, TZ, ZONE, SHED = 2, "Europe/Berlin", ["DE", "LU"], 4000
YEAR = ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc"

PARAMS = {  # name: (low, high, default)
    "lignite_mr_gw": (2.0, 6.0, 4.0),
    "unavail_scale": (0.7, 1.3, 1.0),
    "wind_bid": (-40.0, -5.0, -20.0),
    "startup_scale": (0.5, 2.0, 1.0),
}
DEFAULT = {k: v[2] for k, v in PARAMS.items()}


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Week:
    """One training week, cut once; evaluate(theta) returns price_mae."""

    def __init__(self, week: str, threads: int = 2):
        self.week, self.threads = week, threads
        n = pypsa.Network(YEAR)
        cut_week(n, week, LEAD_IN, TZ)
        prepare_dispatch(n, SHED)
        self.base = n
        _, start, end = week_window(week, LEAD_IN, TZ)
        self.start, self.end = start, end
        obs = pd.read_csv(ROOT / f"data/backcast/observed/{week}.csv", index_col=0,
                          parse_dates=True)
        self.obs = obs.price_eur_mwh
        self.cal = _load(ROOT / "workshop/calibration.py", f"cal_{week}")
        self.cef = _load(ROOT / "data/custom_extra_functionality.py", f"cef_{week}")
        self.unavail0 = dict(self.cal.UNAVAILABILITY)
        self.tranches0 = {k: list(v) for k, v in self.cal.BID_TRANCHES.items()}

    def _set(self, theta: dict) -> None:
        cal = self.cal
        cal.MUST_RUN_DE_GW = {"lignite": float(theta["lignite_mr_gw"])}
        cal.UNAVAILABILITY = {k: min(v * theta["unavail_scale"], 0.9)
                              for k, v in self.unavail0.items()}
        tr = {k: list(v) for k, v in self.tranches0.items()}
        for c in ("onwind", "offwind-ac"):
            tr[c] = [(s, sh, float(theta["wind_bid"])) for s, sh, _ in tr[c]]
        cal.BID_TRANCHES = tr

    def evaluate(self, theta: dict) -> dict:
        t0 = time.time()
        theta = {**DEFAULT, **theta}
        self._set(theta)
        n = self.base.copy()
        self.cal.calibrate(n, "market", {})
        com = n.generators.index[n.generators.committable.astype(bool)]
        n.generators.loc[com, "start_up_cost"] *= theta["startup_scale"]
        drop_unused(n)
        merge_price_zone(n, ZONE)
        status, cond = n.optimize(
            solver_name="copt",
            extra_functionality=lambda n, s: self.cef.custom_extra_functionality(n, s, None),
            transmission_losses=2,
            linearized_unit_commitment=True,
            solver_options={"Threads": self.threads, "LpMethod": 2, "Crossover": 1,
                            "Logging": 0},
        )
        if status != "ok":
            return {**theta, "week": self.week, "price_mae": float("nan"), "secs": time.time() - t0}
        sns = n.snapshots[(n.snapshots >= self.start) & (n.snapshots < self.end)]
        price = zone_price(n, ZONE).loc[sns]
        err = price - self.obs.reindex(sns)
        self.last_price = price
        return {**theta, "week": self.week, "price_mae": float(err.abs().mean()),
                "price_bias": float(err.mean()), "secs": round(time.time() - t0, 1)}


if __name__ == "__main__":
    w = Week(sys.argv[1], threads=int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    print(w.evaluate(DEFAULT))
