"""
Cross-validation: evaluate the best parameters of each single-week search on
the other week (and the default on both, for reference).

Writes results/validation.csv.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate import DEFAULT, PARAMS, Week  # noqa: E402

WEEKS = ["2025-01-06", "2025-06-23"]
_week = None


def _init(week):
    global _week
    _week = Week(week, threads=1)


def _eval(theta):
    return _week.evaluate(theta)


def main():
    jobs = []  # (lib, fit, validation week, theta)
    only = sys.argv[1] if len(sys.argv) > 1 else "2025-*"
    out = HERE / f"results/validation_{only.replace('*', 'all')}.csv"
    for f in sorted((HERE / "results").glob(f"*_{only}.csv")):
        df = pd.read_csv(f)
        best = df.loc[df.loss.idxmin()]
        fit = best.fit
        other = [w for w in WEEKS if w != fit][0]
        jobs.append((best.lib, fit, other, {k: float(best[k]) for k in PARAMS}))
    weeks = sorted({w for _, _, w, _ in jobs})
    pools = {w: ProcessPoolExecutor(1, initializer=_init, initargs=(w,)) for w in weeks}
    futs = [(lib, fit, w, theta, pools[w].submit(_eval, theta)) for lib, fit, w, theta in jobs]
    rows = []
    for lib, fit, w, theta, fu in futs:
        r = fu.result()
        rows.append({"lib": lib, "fit": fit, "validate": w, **theta,
                     "val_mae": r["price_mae"], "val_bias": r["price_bias"]})
        pd.DataFrame(rows).to_csv(out, index=False)
        print(rows[-1], flush=True)
    for p in pools.values():
        p.shutdown()


if __name__ == "__main__":
    main()
