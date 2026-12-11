"""
Negative prices after A9 (bid tranches by support cohort, Hirth 2026).

  figure: workshop/negative_prices/negative_preise.png
    a) bid curve of German wind and solar, A4 against A9 (share of capacity by bid)
    b) June training week: observed, before and after A9
    c) lowest 50 hours of the June week, sorted
    d) test week, model only, before and after A9

Before A9: workshop/negative_prices/before_A9/ (saved predictions).
    pixi run python workshop/negative_prices/plot_negative_prices.py
"""

import importlib.util
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

INK, GREY, BLUE = "#222222", st.NEUTRAL, st.BLUE
WEEKS = ROOT / "results/de-backcast-2025/backcast/weeks"


def calibration():
    spec = importlib.util.spec_from_file_location("cal", ROOT / "workshop/calibration.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bid_curve(tranches):
    """(share of capacity, bid) steps sorted by bid, the remainder at 0."""
    rows = [(sh, b) for _, sh, b in tranches]
    rows.append((1 - sum(r[0] for r in rows), 0.0))
    rows.sort(key=lambda r: r[1])
    x = np.concatenate([[0], np.cumsum([r[0] for r in rows])])
    y = [r[1] for r in rows]
    return x, y


def series(week, after=True):
    path = WEEKS / week / "predictions.csv" if after else HERE / "before_A9" / f"{week}.csv"
    df = pd.read_csv(path, parse_dates=["time_local"]).set_index("time_local")
    return df


def main():
    st.use()
    cal = calibration()
    fig = plt.figure(figsize=(12.5, 8.4))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.1, 2.2, 1.1], hspace=0.45)

    # a) bid curves
    ax = fig.add_subplot(gs[0, 0])
    for carrier, col in (("solar", st.color("solar")), ("onwind", st.color("onwind"))):
        for tr, ls, lw in ((cal.BID_TRANCHES_A4, (0, (2, 2)), 1.2), (cal.BID_TRANCHES, "-", 1.8)):
            x, y = bid_curve(tr[carrier])
            ax.stairs(y, x * 100, color=col if col != st.color("solar") else "#c9b800",
                      lw=lw, ls=ls, baseline=None)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Anteil der Leistung, %")
    ax.set_title("a) Gebote von Wind und PV, EUR/MWh", loc="left", fontsize=9)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], color="#c9b800", lw=1.8, label="PV"),
                       Line2D([], [], color=st.color("onwind"), lw=1.8, label="Wind"),
                       Line2D([], [], color="#888888", lw=1.2, ls=(0, (2, 2)), label="vorher (A4)"),
                       Line2D([], [], color="#888888", lw=1.8, label="A9 (Hirth 2026)")],
              loc="center left", fontsize=7, frameon=False, handlelength=1.8,
              bbox_to_anchor=(0.12, 0.45))

    # b) June week
    jb, ja = series("2025-06-23", after=False), series("2025-06-23")
    ax = fig.add_subplot(gs[0, 1:])
    ax.plot(ja.index, ja.price_observed, color=INK, lw=1.3)
    ax.plot(jb.index, jb.price_model, color=GREY, lw=1.3)
    ax.plot(ja.index, ja.price_model, color=BLUE, lw=1.4)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_ylim(-45, 150)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    n_obs, n_b, n_a = ((ja.price_observed < 0).sum(), (jb.price_model < -0.5).sum(),
                       (ja.price_model < -0.5).sum())
    mae_b = (jb.price_model - jb.price_observed).abs().mean()
    mae_a = (ja.price_model - ja.price_observed).abs().mean()
    ax.set_title("b) Day-ahead-Preis DE-LU, 23.–29. Juni 2025, EUR/MWh (über 150 abgeschnitten)",
                 loc="left", fontsize=9, pad=16)
    ax.text(0, 1.0, f"negative Stunden: beobachtet {n_obs}, vorher {n_b}, mit A9 {n_a}.   "
            f"price_mae: vorher {mae_b:.2f}, mit A9 {mae_a:.2f}",
            transform=ax.transAxes, fontsize=7.5, color="#444444", va="bottom")
    st.legend_squares(ax, [(INK, "Beobachtet"), (GREY, "vorher"), (BLUE, "mit A9")],
                      loc="upper right", ncol=3)

    # c) lowest hours
    ax = fig.add_subplot(gs[1, 0])
    k = 50
    for y, col in ((ja.price_observed, INK), (jb.price_model, GREY), (ja.price_model, BLUE)):
        ax.plot(np.arange(k), np.sort(y.values)[:k], color=col, lw=1.5)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlabel("die 50 billigsten Stunden, sortiert")
    ax.set_title("c) Unteres Ende, Juni, EUR/MWh", loc="left", fontsize=9)

    # d) test week
    tb, ta = series("2025-09-15", after=False), series("2025-09-15")
    ax = fig.add_subplot(gs[1, 1:])
    ax.plot(tb.index, tb.price_model, color=GREY, lw=1.3)
    ax.plot(ta.index, ta.price_model, color=BLUE, lw=1.4)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_ylim(-45, 170)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    ax.set_title("d) Testwoche 15.–21. September 2025, nur Modell, EUR/MWh", loc="left",
                 fontsize=9, pad=16)
    ax.text(0, 1.0, f"negative Stunden: vorher {(tb.price_model < -0.5).sum()}, "
            f"mit A9 {(ta.price_model < -0.5).sum()} (Minimum {ta.price_model.min():.0f})",
            transform=ax.transAxes, fontsize=7.5, color="#444444", va="bottom")

    fig.text(0.01, 0.0, "A9: Gebote nach Förderkohorten aus Hirth (2026), arXiv 2609.10053, "
             "Abb. 4; Kohorten mit Spanne gleichmäßig auf vier Stufen verteilt. Wirkt nur im "
             "Marktlauf. Januar unverändert (kein Überschuss an windigen Wintertagen).",
             fontsize=7.5, color="#aaaaaa")
    fig.savefig(HERE / "negative_preise.png", dpi=300, bbox_inches="tight")


if __name__ == "__main__":
    main()
