"""Evaluate one parameter set on both weeks (control runs). Appends to results/control.csv."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate import Week  # noqa: E402

def run(args):
    week, theta = args
    return Week(week, threads=1).evaluate(theta)

if __name__ == "__main__":
    label, theta = sys.argv[1], json.loads(sys.argv[2])
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(run, [("2025-01-06", theta), ("2025-06-23", theta)]))
    row = {"label": label, **res[0], **{f"mae_{r['week']}": r["price_mae"] for r in res},
           **{f"bias_{r['week']}": r["price_bias"] for r in res}}
    row.pop("week"); row.pop("price_mae"); row.pop("price_bias")
    row["loss"] = (row["mae_2025-01-06"] + row["mae_2025-06-23"]) / 2
    out = HERE / "results/control.csv"
    df = pd.concat([pd.read_csv(out), pd.DataFrame([row])]) if out.exists() else pd.DataFrame([row])
    df.to_csv(out, index=False)
    print(row, flush=True)
