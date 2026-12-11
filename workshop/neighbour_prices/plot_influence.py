"""
Figures of the neighbour price diagnosis (training weeks only).

  figures/1_nachbarpreise_im_modell.png  how far today's model is from the observed
                                         neighbour prices, per zone
  figures/2_einfluss_auf_de.png          German price with real neighbour prices, and
                                         price_mae per scenario
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
sys.path.insert(0, str(HERE))
import studystyle as st  # noqa: E402
from run_experiment import GROUPS, zone_of_bus  # noqa: E402

FIG = HERE / "figures"
WEEKS = {"2025-01-06": "6.–12. Januar", "2025-06-23": "23.–29. Juni"}
INK, BLUE, GREY, SKY, RED = "#222222", st.BLUE, st.NEUTRAL, "#56B4E9", "#D55E00"
OBS = pd.read_csv(HERE / "data/neighbour_prices_training.csv", index_col=0, parse_dates=True)


def model_zone_prices(week: str) -> pd.DataFrame:
    n = pypsa.Network(ROOT / f"results/de-backcast-2025/backcast/weeks/{week}/solved_market.nc")
    pred = pd.read_csv(ROOT / f"results/de-backcast-2025/backcast/weeks/{week}/predictions.csv",
                       parse_dates=["time_utc"])
    sns = pd.DatetimeIndex(pred.time_utc)
    buses = [b for b in n.buses.index[n.buses.carrier == "AC"] if zone_of_bus(n, b) in OBS]
    mp = n.buses_t.marginal_price.loc[sns, buses]
    return mp.T.groupby([zone_of_bus(n, b) for b in buses]).mean().T


def fig_neighbours() -> None:
    zones = [z for z in sum(GROUPS.values(), []) if z in OBS]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6), sharey=True)
    for ax, (week, name) in zip(axes, WEEKS.items()):
        m = model_zone_prices(week)
        o = OBS.reindex(m.index)
        bias = (m - o).mean().reindex(zones)
        mae = (m - o).abs().mean().reindex(zones)
        x = np.arange(len(zones))
        ax.bar(x - 0.2, bias.values, 0.4, color=[RED if v > 0 else BLUE for v in bias])
        ax.bar(x + 0.2, mae.values, 0.4, color=GREY)
        for xi, v in zip(x - 0.2, bias.values):
            ax.annotate(f"{v:+.0f}", (xi, v), xytext=(0, 3 if v >= 0 else -3),
                        textcoords="offset points", ha="center",
                        va="bottom" if v >= 0 else "top", fontsize=7)
        ax.axhline(0, color=INK, lw=0.8)
        ax.set_xticks(x, zones, fontsize=8)
        ax.set_title(f"Nachbarpreise im Modell minus beobachtet, {name} 2025, EUR/MWh",
                     loc="left", fontsize=9)
    st.legend_squares(axes[0], [(RED, "Mittel: Modell zu teuer"), (BLUE, "Mittel: Modell zu billig"),
                                (GREY, "mittlerer absoluter Fehler")], loc="lower left")
    fig.savefig(FIG / "1_nachbarpreise_im_modell.png", dpi=300, bbox_inches="tight")


def fig_influence() -> None:
    prices = pd.read_csv(HERE / "results/prices.csv", parse_dates=["time_utc"])
    scores = pd.read_csv(HERE / "results/scores.csv")
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 6.8), gridspec_kw={"width_ratios": [2.6, 1.4]})
    for i, (week, name) in enumerate(WEEKS.items()):
        p = prices[prices.week == week].pivot(index="time_utc", columns="scenario",
                                              values="price_model")
        obs = prices[(prices.week == week) & (prices.scenario == "heute")].set_index(
            "time_utc").price_observed
        t = p.index.tz_localize("UTC").tz_convert("Europe/Berlin").tz_localize(None)
        ax = axes[i, 0]
        ax.plot(t, obs.values, color=INK, lw=1.3)
        ax.plot(t, p["heute"].values, color=GREY, lw=1.3)
        ax.plot(t, p["alle Nachbarn real"].values, color=BLUE, lw=1.3)
        ax.axhline(0, color=INK, lw=0.6)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
        ax.set_title(f"Day-ahead-Preis DE-LU, {name} 2025, EUR/MWh", loc="left")

        ax = axes[i, 1]
        s = scores[scores.week == week].set_index("scenario").price_mae
        base = s["heute"]
        order = ["heute", "alle Nachbarn real"] + \
            s.drop(["heute", "alle Nachbarn real"]).sort_values().index.tolist()
        y = np.arange(len(order))[::-1]
        cols = [GREY, BLUE] + [SKY] * (len(order) - 2)
        ax.barh(y, s[order].values, 0.65, color=cols)
        for yi, sc in zip(y, order):
            v = s[sc]
            lab = f"{v:.1f}" if sc == "heute" else f"{v:.1f} ({v - base:+.1f})"
            ax.annotate(lab, (v, yi), xytext=(3, 0), textcoords="offset points", va="center",
                        fontsize=7)
        ax.set_yticks(y, order, fontsize=7.5)
        ax.set_xlim(0, s.max() * 1.35)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
        ax.set_title("price_mae DE-LU, EUR/MWh", loc="left")
    st.legend_squares(axes[0, 0], [(INK, "Beobachtet"), (GREY, "Modell heute"),
                                   (BLUE, "Modell mit realen Nachbarpreisen")],
                      loc="lower right", ncol=3)
    fig.text(0.01, -0.01, "Diagnose: Nachbarzonen auf ihren beobachteten Day-ahead-Preis "
             "gesetzt, Handelsgrenzen unverändert. Nur Trainingswochen; für die Testwoche nicht "
             "erlaubt. Daten: Energy-Charts (CC BY 4.0).", fontsize=7.5, color="#aaaaaa")
    fig.savefig(FIG / "2_einfluss_auf_de.png", dpi=300, bbox_inches="tight")


if __name__ == "__main__":
    st.use()
    FIG.mkdir(exist_ok=True)
    fig_neighbours()
    if (HERE / "results/prices.csv").exists():
        fig_influence()
