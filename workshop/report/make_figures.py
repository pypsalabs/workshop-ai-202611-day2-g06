# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Figures for workshop/report/BERICHT.md: what the group changed and how the two
scores moved, baseline against the current model.

Run after `snakemake backcast_all`: pixi run python workshop/report/make_figures.py
Writes workshop/report/figures/*.png.
"""

import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

HERE = Path(__file__).resolve().parent
WS = HERE.parent
ROOT = WS.parent
sys.path.insert(0, str(WS / "plotstyle"))
import studystyle as st  # noqa: E402

OUT = HERE / "figures"
BASE = WS / "backcast-baseline"
CUR = ROOT / "results/de-backcast-2025/backcast/weeks"
WEEKS = {"2025-01-06": "6.–12. Januar", "2025-06-23": "23.–29. Juni"}
INK, BLUE, GREY, RED = "#222222", st.BLUE, st.NEUTRAL, "#D55E00"


def steps() -> pd.DataFrame:
    """The table 'Scores, step by step' of workshop/TASKS.md."""
    text = (WS / "TASKS.md").read_text()
    block = text.split("| Step | price_mae Jan")[1].split("\n\n")[0]
    rows = [r.strip("|").split("|") for r in block.splitlines()[2:] if r.startswith("|")]
    df = pd.DataFrame([[c.strip() for c in r] for r in rows],
                      columns=["step", "pj", "pn", "cj", "cn"])
    df["step"] = [re.sub(r"\s*\(\*\*.*\*\*\)", "", s).split(" ")[0] for s in df.step]
    df["step"] = df.step.str.replace("Baseline", "Start")
    return df.set_index("step").astype(float)


def waterfall(ax, s: pd.Series, title: str) -> None:
    """Start bar, one floating bar per step (blue = better, red = worse), end bar."""
    x = np.arange(len(s) + 1)
    ax.bar(0, s.iloc[0], 0.62, color=GREY)
    ax.annotate(f"{s.iloc[0]:.1f}", (0, s.iloc[0]), xytext=(0, 3),
                textcoords="offset points", ha="center", fontsize=7.5, color=INK)
    for i in range(1, len(s)):
        lo, hi = sorted((s.iloc[i - 1], s.iloc[i]))
        d = s.iloc[i] - s.iloc[i - 1]
        ax.bar(i, max(hi - lo, 0.05), 0.62, bottom=lo, color=BLUE if d < 0 else RED)
        if abs(d) >= 0.5:
            ax.annotate(f"{d:+.1f}", (i, hi), xytext=(0, 3), textcoords="offset points",
                        ha="center", fontsize=7, color=INK)
    ax.bar(len(s), s.iloc[-1], 0.62, color=BLUE)
    ax.annotate(f"{s.iloc[-1]:.1f}", (len(s), s.iloc[-1]), xytext=(0, 3),
                textcoords="offset points", ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(x, [*s.index, "Jetzt"], fontsize=7, rotation=90)
    ax.set_title(title, loc="left")


def fig_waterfall() -> None:
    df = steps()
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 6.8))
    for ax, (col, title) in zip(axes.flat, [
        ("pj", "Preisfehler price_mae, Januar, EUR/MWh"),
        ("pn", "Preisfehler price_mae, Juni, EUR/MWh"),
        ("cj", "Abregelungsfehler, Januar, GWh pro Tag"),
        ("cn", "Abregelungsfehler, Juni, GWh pro Tag"),
    ]):
        waterfall(ax, df[col], title)
    st.legend_squares(axes[0, 1], [(BLUE, "besser"), (RED, "schlechter")],
                      loc="upper right", ncol=2)
    fig.text(0.01, -0.01, "A = Preis (Person A), B = Abregelung (Person B). Jeder Schritt "
             "baut auf dem vorigen auf (workshop/TASKS.md).", fontsize=7.5, color="#aaaaaa")
    fig.savefig(OUT / "1_scores_schritte.png", dpi=300, bbox_inches="tight")


def predictions(folder: Path) -> pd.DataFrame:
    return pd.read_csv(folder / "predictions.csv", parse_dates=["time_local"]).set_index(
        "time_local")


def fig_duration() -> None:
    """Sorted hourly prices: how wide the price spreads."""
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6))
    for ax, (week, name) in zip(axes, WEEKS.items()):
        b, c = predictions(BASE / week), predictions(CUR / week)
        h = np.arange(len(c))
        for y, col, lab in ((b.price_model, GREY, "Start"), (c.price_model, BLUE, "Jetzt"),
                            (c.price_observed, INK, "Beobachtet")):
            v = np.sort(y.values)[::-1]
            ax.plot(np.arange(len(v)), v, color=col, lw=1.5)
            ax.annotate(f"{lab}: {v.max():.0f} bis {v.min():.0f}", (len(v) - 1, v[-1]),
                        xytext=(4, 0), textcoords="offset points", fontsize=7.5,
                        color=INK, va="center")
        ax.axhline(0, color=INK, lw=0.8)
        ax.set_xlim(0, len(h) * 1.45)
        ax.set_xticks([0, 50, 100, 150])
        ax.set_xlabel("Stunden der Woche, nach Preis sortiert")
        ax.set_title(f"Preisdauerlinie DE-LU, {name} 2025, EUR/MWh", loc="left")
    fig.savefig(OUT / "3_preisdauerlinie.png", dpi=300, bbox_inches="tight")


def fig_hour_profile() -> None:
    """Mean price by hour of day: observed, start, now."""
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6))
    for ax, (week, name) in zip(axes, WEEKS.items()):
        b, c = predictions(BASE / week), predictions(CUR / week)
        ends = []
        for y, col, lab in ((b.price_model, GREY, "Start"), (c.price_model, BLUE, "Jetzt"),
                            (c.price_observed, INK, "Beobachtet")):
            prof = y.groupby(y.index.hour).mean()
            st.line(ax, prof.index, prof.values, col)
            ends.append([prof.values[-1], lab])
        # End labels, nudged apart when they would overlap.
        ends.sort()
        span = ax.get_ylim()[1] - ax.get_ylim()[0]
        for k in range(1, len(ends)):
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + 0.06 * span)
        for yv, lab in ends:
            ax.annotate(lab, (23, yv), xytext=(7, 0), textcoords="offset points",
                        va="center", fontsize=7.5, color=INK)
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_xlim(-0.5, 27)
        ax.set_xlabel("Stunde (Ortszeit)")
        ax.set_title(f"Mittlerer Preis nach Tageszeit, {name} 2025, EUR/MWh", loc="left")
    fig.savefig(OUT / "4_tagesprofil.png", dpi=300, bbox_inches="tight")


def fig_merit_order() -> None:
    """Capacity-weighted marginal cost of German thermal plants, start against now."""
    start = pypsa.Network(ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc")
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.4))
    carriers = {"lignite": "Braunkohle", "coal": "Steinkohle", "CCGT": "Gas GuD",
                "OCGT": "Gas Gasturbine"}
    for ax, (week, name) in zip(axes, WEEKS.items()):
        now = pypsa.Network(CUR / week / "solved_market.nc")
        vals = {}
        for net, key in ((start, "start"), (now, "now")):
            g = net.generators
            de = g.bus.map(net.buses.country).isin(["DE"])
            mc = net.get_switchable_as_dense("Generator", "marginal_cost")
            if key == "now":
                mc = mc.loc[:, ~mc.columns.str.endswith("must-run")]
            else:
                mc = mc.loc[now.snapshots.intersection(mc.index)] if len(mc) > 1 else mc
            for c in carriers:
                sel = g.index[de & (g.carrier == c)].intersection(mc.columns)
                w = g.p_nom[sel]
                vals.setdefault(c, {})[key] = float((mc[sel].mean() * w).sum() / w.sum())
        x = np.arange(len(carriers))
        for dx, key, col in ((-0.18, "start", GREY), (0.18, "now", BLUE)):
            v = [vals[c][key] for c in carriers]
            st.bars(ax, x + dx, v, color=col, width=0.34)
        ax.set_xticks(x, carriers.values())
        ax.set_title(f"Grenzkosten deutscher Kraftwerke, {name} 2025, EUR/MWh", loc="left")
    st.legend_squares(axes[0], [(GREY, "Start"), (BLUE, "Jetzt (A1 Brennstoffpreise)")],
                      loc="upper left")
    fig.savefig(OUT / "2_grenzkosten.png", dpi=300, bbox_inches="tight")


def fig_curtailment() -> None:
    """Daily curtailment observed, start, now."""
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6))
    for ax, (week, name) in zip(axes, WEEKS.items()):
        b, c = predictions(BASE / week), predictions(CUR / week)
        day = lambda s: s.groupby(s.index.normalize()).sum() / 1e3  # noqa: E731
        obs, sb, sc = day(c.curtailment_observed), day(b.curtailment_model), day(c.curtailment_model)
        x = np.arange(len(obs))
        w = 0.27
        for dx, s, col in ((-w, obs, INK), (0, sb, GREY), (w, sc, BLUE)):
            ax.bar(x + dx, s.reindex(obs.index).values, w, color=col)
        ax.set_xticks(x, obs.index.strftime("%a %d"))
        ax.set_title(f"TSO-Abregelung Wind und Solar, {name} 2025, GWh/Tag", loc="left", pad=16)
        ax.text(0, 1.0, f"Woche: beobachtet {obs.sum():.0f}, Start {sb.sum():.0f}, "
                f"jetzt {sc.sum():.0f} GWh", transform=ax.transAxes, fontsize=7.5,
                color="#444444", va="bottom")
    st.legend_squares(axes[1], [(INK, "Beobachtet"), (GREY, "Start"), (BLUE, "Jetzt")],
                      loc="upper right")
    fig.savefig(OUT / "5_abregelung.png", dpi=300, bbox_inches="tight")


def main() -> None:
    st.use()
    OUT.mkdir(parents=True, exist_ok=True)
    fig_waterfall()
    fig_merit_order()
    fig_duration()
    fig_hour_profile()
    fig_curtailment()


if __name__ == "__main__":
    main()
