"""
Both training weeks: observed price, today's model and the calibration candidates.

Writes figures/5_wochen.png. Needs results/prices_candidates.csv
(weeks_candidates.py) and today's results/.../predictions.csv.
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "plotstyle"))
import studystyle as st  # noqa: E402

WEEKS = {"2025-01-06": "6.–12. Januar", "2025-06-23": "23.–29. Juni"}
TZ = "Europe/Berlin"
SERIES = {  # label: (colour, line width)
    "Beobachtet": ("#222222", 1.3),
    "heute": (st.NEUTRAL, 1.3),
    "optuna, Fit beide Wochen": ("#D55E00", 1.1),
    "nur Anfahrkosten x1,9": (st.BLUE, 1.4),
}


def week_series(week: str) -> pd.DataFrame:
    pred = pd.read_csv(ROOT / f"results/de-backcast-2025/backcast/weeks/{week}/predictions.csv",
                       parse_dates=["time_utc"]).set_index("time_utc")
    cand = pd.read_csv(HERE / "results/prices_candidates.csv", parse_dates=["time"])
    cand = cand[cand.week == week].pivot(index="time", columns="candidate", values="price")
    df = pd.DataFrame({"Beobachtet": pred.price_observed, "heute": pred.price_model}).join(cand)
    df.index = df.index.tz_localize("UTC").tz_convert(TZ)
    return df


def main():
    st.use()
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 6.8), gridspec_kw={"width_ratios": [3, 1.3]})
    for i, (week, name) in enumerate(WEEKS.items()):
        df = week_series(week)
        mae = {c: (df[c] - df["Beobachtet"]).abs().mean() for c in SERIES if c != "Beobachtet"}
        ax = axes[i, 0]
        for c, (col, lw) in SERIES.items():
            ax.plot(df.index.tz_localize(None), df[c], color=col, lw=lw)
        ax.axhline(0, color="#222222", lw=0.6)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
        ax.set_title(f"Day-ahead-Preis DE-LU, {name} 2025, EUR/MWh", loc="left", pad=16)
        ax.text(0, 1.0, "price_mae: " + ", ".join(f"{c} {v:.1f}" for c, v in mae.items()),
                transform=ax.transAxes, fontsize=7.5, color="#444444", va="bottom")

        ax = axes[i, 1]
        prof = df.groupby(df.index.hour).mean()
        for c, (col, lw) in SERIES.items():
            ax.plot(prof.index, prof[c], color=col, lw=lw + 0.2)
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_xlabel("Stunde (Ortszeit)")
        ax.set_title("Mittel nach Tageszeit, EUR/MWh", loc="left", pad=16)
    st.legend_squares(axes[0, 0], [(c, l) for l, (c, _) in SERIES.items()],
                      loc="lower left", ncol=4, fontsize=7.5)
    fig.text(0.01, -0.01, "nevergrad (Fit beide Wochen) liegt fast auf optuna und ist "
             "weggelassen. Kandidaten: workshop/calib_search/ERGEBNIS.md.",
             fontsize=7.5, color="#aaaaaa")
    fig.savefig(HERE / "figures/5_wochen.png", dpi=300, bbox_inches="tight")


if __name__ == "__main__":
    main()
