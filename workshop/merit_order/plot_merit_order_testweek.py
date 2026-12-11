"""
Merit order of Germany-Luxembourg in the test week 15-21 September 2025, from the
current model's market run (MODEL ONLY, no observed data of the test week).

Width of a block = mean available capacity over the scored hours (p_nom x p_max_pu),
height = mean marginal cost (bids of wind and solar after A4, fuel and CO2 after A1).
Vertical lines: load of DE-LU in the week. Storage, imports and exports are not part
of the curve.

    pixi run python workshop/merit_order/plot_merit_order_testweek.py
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pypsa

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

WEEK = "2025-09-15"
DIR = ROOT / f"results/de-backcast-2025/backcast/weeks/{WEEK}"
ZONE = ["DE", "LU"]


def load_data():
    n = pypsa.Network(DIR / "solved_market.nc")
    pred = pd.read_csv(DIR / "predictions.csv", parse_dates=["time_utc"])
    sns = pd.DatetimeIndex(pred.time_utc)
    g = n.generators
    sel = g.index[g.bus.map(n.buses.country).isin(ZONE) & (g.carrier != "load shedding")]
    avail = n.get_switchable_as_dense("Generator", "p_max_pu").loc[sns, sel] * g.p_nom[sel] / 1e3
    mc = n.get_switchable_as_dense("Generator", "marginal_cost").loc[sns, sel]
    load = n.loads_t.p_set.loc[sns, n.loads.index[n.loads.bus.map(n.buses.country).isin(ZONE)]]
    load = load.sum(axis=1) / 1e3
    price = pd.Series(pred.price_model.values, index=sns)
    vre = g.carrier[sel].isin(["solar", "onwind", "offwind-ac", "ror"])
    resid = load - avail.loc[:, vre[vre].index].sum(axis=1)
    return g.carrier[sel], avail, mc, load, price, resid


def curve(carrier, avail, mc):
    df = pd.DataFrame({"carrier": carrier, "gw": avail, "mc": mc.round(0)})
    df = df[df.gw > 0.01].groupby(["carrier", "mc"], as_index=False).gw.sum()
    df = df.sort_values(["mc", "carrier"]).reset_index(drop=True)
    df["x0"] = df.gw.cumsum() - df.gw
    return df


def draw(ax, df, loads, price, title, fontsize=9):
    for _, r in df.iterrows():
        h = r.mc if abs(r.mc) >= 3 else 3.0  # bids of about 0 drawn as a thin strip
        ax.bar(r.x0, h, width=r.gw, align="edge", color=st.color(r.carrier), lw=0)
    ax.axhline(0, color="#222222", lw=0.8)
    ax.set_ylim(-165, 200)
    for x, lab in loads:
        ax.axvline(x, color="#222222", lw=0.8, ls=(0, (3, 3)))
        ax.annotate(f"{lab}\n{x:.0f} GW", (x, 200), xytext=(3, -2), textcoords="offset points",
                    va="top", fontsize=7, color="#222222")
    ax.axhline(price, color=st.BLUE, lw=1.0)
    ax.annotate(f"Modellpreis {price:.0f}", (0, price), xytext=(3, 3),
                textcoords="offset points", fontsize=7, color="#222222")
    ax.set_xlim(0, 106)
    ax.set_title(title, loc="left", fontsize=fontsize)


def main():
    st.use()
    carrier, avail, mc, load, price, resid = load_data()
    fig = plt.figure(figsize=(11.2, 8.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1])
    ax = fig.add_subplot(gs[0, :])
    week = curve(carrier, avail.mean(), mc.mean())
    draw(ax, week, [(load.min(), "Last min"), (load.mean(), "Last Mittel"),
                    (load.max(), "Last max")], price.mean(),
         "Merit-Order Deutschland-Luxemburg, Testwoche 15.–21. September 2025 (Modell), "
         "Mittel der Woche, EUR/MWh", fontsize=11)
    ax.set_xlabel("verfügbare Leistung in DE-LU, GW")
    hours = [(resid.idxmin(), "Stunde mit der niedrigsten Residuallast"),
             (price.idxmax(), "Stunde mit dem höchsten Modellpreis")]
    for j, (t, what) in enumerate(hours):
        a = fig.add_subplot(gs[1, j])
        local = t.tz_localize("UTC").tz_convert("Europe/Berlin").strftime("%a %d.%m. %H Uhr")
        draw(a, curve(carrier, avail.loc[t], mc.loc[t]), [(load.loc[t], "Last")], price.loc[t],
             f"{what}: {local}, EUR/MWh")
        a.set_xlabel("verfügbare Leistung, GW")
    present = list(dict.fromkeys(st.group(c) for c in week.carrier))
    items = [(st.GROUPS[gr], gr) for gr in st.GROUPS if gr in present and gr != "Other"]
    items.insert([i for i, (_, gr) in enumerate(items) if gr == "Gas"][0] + 1,
                 (st.color("OCGT"), "Gas (Gasturbine)"))
    st.legend_squares(ax, items, loc="upper left", ncol=2)
    fig.text(0.01, -0.02, "Höhe: Grenzkosten bzw. Gebot (Wind und PV nach EEG-Vergütung, A4; "
             "Gebote um 0 als schmaler Streifen). Breite: verfügbare Leistung. Ohne Speicher, "
             "Import und Export: Der Modellpreis weicht deshalb vom Schnitt mit der Last ab. "
             "Nur Modellwerte.", fontsize=7.5, color="#aaaaaa")
    fig.savefig(HERE / "merit_order_testwoche.png", dpi=300, bbox_inches="tight")
    for t, what in hours:
        print(what, t, "load %.1f, price %.1f, resid %.1f" % (load[t], price[t], resid[t]))


if __name__ == "__main__":
    main()
