"""
One calibration search: library x training target, writes every evaluation.

  python run_stream.py <lib> <fit> <budget> <threads>
  lib: optuna | nevergrad | scipy
  fit: 2025-01-06 | 2025-06-23 | both

Every search starts from the current calibration (DEFAULT) and works in the
unit cube of PARAMS. Results: results/<lib>_<fit>.csv, one row per evaluation.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append("/home/coder/optlibs")  # optuna, nevergrad (outside the pixi env)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate import DEFAULT, PARAMS, Week  # noqa: E402

NAMES = list(PARAMS)
LO = np.array([PARAMS[k][0] for k in NAMES])
HI = np.array([PARAMS[k][1] for k in NAMES])
X0 = (np.array([DEFAULT[k] for k in NAMES]) - LO) / (HI - LO)
WEEKS = ["2025-01-06", "2025-06-23"]

_week = None


def _init(week, threads):
    global _week
    _week = Week(week, threads)


def _eval(theta):
    return _week.evaluate(theta)


def main():
    lib, fit, budget, threads = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    out = HERE / "results" / f"{lib}_{fit}.csv"
    out.parent.mkdir(exist_ok=True)
    weeks = WEEKS if fit == "both" else [fit]
    pools = {w: ProcessPoolExecutor(1, initializer=_init, initargs=(w, threads)) for w in weeks}
    rows = []

    def objective(u):
        u = np.clip(np.asarray(u, dtype=float), 0, 1)
        theta = dict(zip(NAMES, LO + u * (HI - LO)))
        futs = {w: pools[w].submit(_eval, theta) for w in weeks}
        res = {w: f.result() for w, f in futs.items()}
        loss = float(np.mean([r["price_mae"] for r in res.values()]))
        row = {"lib": lib, "fit": fit, "eval": len(rows) + 1, **theta, "loss": loss,
               **{f"mae_{w}": r["price_mae"] for w, r in res.items()},
               **{f"bias_{w}": r["price_bias"] for w, r in res.items()},
               "secs": max(r["secs"] for r in res.values())}
        rows.append(row)
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"{lib} {fit} #{row['eval']}: loss {loss:.3f}", flush=True)
        return loss

    if lib == "optuna":
        import optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study = optuna.create_study(sampler=optuna.samplers.TPESampler(
            seed=0, n_startup_trials=3, multivariate=True))
        study.enqueue_trial({f"u{i}": float(x) for i, x in enumerate(X0)})
        study.optimize(lambda t: objective([t.suggest_float(f"u{i}", 0, 1)
                                            for i in range(len(NAMES))]), n_trials=budget)
    elif lib == "nevergrad":
        import nevergrad as ng
        param = ng.p.Array(init=X0).set_bounds(0, 1)
        param.random_state = np.random.RandomState(0)
        opt = ng.optimizers.NGOpt(parametrization=param, budget=budget, num_workers=1)
        opt.minimize(objective)
    elif lib == "scipy":
        from scipy.optimize import minimize
        simplex = [X0] + [np.clip(X0 + 0.25 * np.eye(len(X0))[i] * (1 if X0[i] < 0.75 else -1),
                                  0, 1) for i in range(len(X0))]
        minimize(objective, X0, method="Nelder-Mead", bounds=[(0, 1)] * len(X0),
                 options={"maxfev": budget, "initial_simplex": np.array(simplex)})
    for p in pools.values():
        p.shutdown()


if __name__ == "__main__":
    main()
