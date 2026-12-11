"""Hourly market price of the candidate calibrations for both weeks.

Writes results/prices_candidates.csv (columns: week, time, candidate, price).
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate import PARAMS, Week  # noqa: E402

WEEKS = ["2025-01-06", "2025-06-23"]


def best_both(lib):
    df = pd.read_csv(HERE / f"results/{lib}_both.csv")
    b = df.loc[df.loss.idxmin()]
    return {k: float(b[k]) for k in PARAMS}


CANDIDATES = {
    "optuna, Fit beide Wochen": best_both("optuna"),
    "nevergrad, Fit beide Wochen": best_both("nevergrad"),
    "nur Anfahrkosten x1,9": {"startup_scale": 1.9},
}


def run(job):
    week, items = job
    w = Week(week, threads=1)
    out = []
    for label, theta in items:
        r = w.evaluate(theta)
        out.append(pd.DataFrame({"week": week, "time": w.last_price.index, "candidate": label,
                                 "price": w.last_price.values}))
        print(week, label, round(r["price_mae"], 2), flush=True)
    return pd.concat(out)


if __name__ == "__main__":
    items = list(CANDIDATES.items())
    # Two processes per week, so four solves run at a time.
    jobs = [(w, items[i::2]) for w in WEEKS for i in range(2)]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(run, jobs))
    pd.concat(res).to_csv(HERE / "results/prices_candidates.csv", index=False)
