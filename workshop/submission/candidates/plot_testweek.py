"""
Test week 15-21 September 2025, MODEL ONLY: the handed-in prediction (A1-A5, B1-B8)
against the current model (with A8). No observed data of the test week is used.

    pixi run python workshop/submission/candidates/plot_testweek.py
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "plotstyle"))
import studystyle as st  # noqa: E402

FILES = {
    "abgegeben (A1–A5, B1–B8)": (HERE.parent / "2025-09-15.csv", st.NEUTRAL),
    "jetzt (mit A8)": (HERE / "2025-09-15_with_A8.csv", st.BLUE),
}


def load(path):
    df = pd.read_csv(path, parse_dates=["time_utc"]).set_index("time_utc")
    df.index = df.index.tz_localize("UTC").tz_convert("Europe/Berlin").tz_localize(None)
    return df


def main():
    st.use()
    data = {k: load(p) for k, (p, _) in FILES.items()}
    fig, axes = plt.subplots(2, 1, figsize=(11.2, 6.4))
    for label, df in data.items():
        col = FILES[label][1]
        axes[0].plot(df.index, df.price_eur_mwh, color=col, lw=1.4)
        axes[1].plot(df.index, df.curtailment_mw / 1e3, color=col, lw=1.4)
    stats = {k: (d.price_eur_mwh.mean(), d.price_eur_mwh.min(), d.price_eur_mwh.max(),
                 d.curtailment_mw.sum() / 1e3) for k, d in data.items()}
    axes[0].axhline(0, color="#222222", lw=0.6)
    axes[0].set_title("Vorhersage Day-ahead-Preis DE-LU, 15.–21. September 2025, EUR/MWh",
                      loc="left", pad=16)
    axes[0].text(0, 1.0, "   ".join(f"{k}: Mittel {m:.0f}, {lo:.0f} bis {hi:.0f}"
                                    for k, (m, lo, hi, _) in stats.items()),
                 transform=axes[0].transAxes, fontsize=7.5, color="#444444", va="bottom")
    axes[1].set_title("Vorhersage TSO-Abregelung Wind und Solar, 15.–21. September 2025, GW",
                      loc="left", pad=16)
    axes[1].text(0, 1.0, "   ".join(f"{k}: {c:.0f} GWh in der Woche"
                                    for k, (_, _, _, c) in stats.items()),
                 transform=axes[1].transAxes, fontsize=7.5, color="#444444", va="bottom")
    for ax in axes:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    st.legend_squares(axes[0], [(c, k) for k, (_, c) in FILES.items()], loc="upper right",
                      ncol=2)
    fig.text(0.01, -0.01, "Nur Modellwerte. Die beobachteten Daten der Testwoche haben nur die "
             "Organisatoren.", fontsize=7.5, color="#aaaaaa")
    fig.savefig(HERE / "testwoche_vergleich.png", dpi=300, bbox_inches="tight")
    for k, (m, lo, hi, c) in stats.items():
        print(f"{k}: price mean {m:.1f}, min {lo:.1f}, max {hi:.1f}; curtailment {c:.0f} GWh")


if __name__ == "__main__":
    main()
