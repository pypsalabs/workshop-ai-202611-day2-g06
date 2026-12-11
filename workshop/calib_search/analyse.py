"""
Figures and table of the calibration search (workshop/calib_search/results).

  figures/1_konvergenz.png      best price_mae so far per evaluation, per library
  figures/2_kreuzvalidierung.png change of price_mae on the training and the other week
  figures/3_parameter.png       chosen parameters, per library and training target
  results/summary.csv           the table behind the figures
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plotstyle"))
sys.path.insert(0, str(HERE))
import studystyle as st  # noqa: E402
from evaluate import DEFAULT, PARAMS  # noqa: E402

RES, FIG = HERE / "results", HERE / "figures"
WEEKS = {"2025-01-06": "Januar", "2025-06-23": "Juni"}
LIBS = {"optuna": st.BLUE, "nevergrad": "#D55E00", "scipy": "#222222"}
LIBNAME = {"optuna": "optuna (TPE)", "nevergrad": "nevergrad (NGOpt)",
           "scipy": "scipy (Nelder-Mead)"}
PNAME = {"lignite_mr_gw": "Braunkohle-Must-run, GW", "unavail_scale": "Faktor Nichtverfügbarkeit",
         "wind_bid": "Gebot Wind mit Marktprämie, EUR/MWh",
         "startup_scale": "Faktor Anfahrkosten"}


def load() -> pd.DataFrame:
    return pd.concat([pd.read_csv(f) for f in sorted(RES.glob("*_*.csv"))
                      if not f.name.startswith(("validation", "summary"))], ignore_index=True)


def fig_convergence(df: pd.DataFrame) -> None:
    fits = [f for f in ["2025-01-06", "2025-06-23", "both"] if f in set(df.fit)]
    fig, axes = plt.subplots(1, len(fits), figsize=(3.9 * len(fits), 3.4), squeeze=False)
    for ax, fit in zip(axes[0], fits):
        d = df[df.fit == fit]
        ends = []
        for lib, col in LIBS.items():
            s = d[d.lib == lib].sort_values("eval")
            if s.empty:
                continue
            best = s.loss.cummin()
            ax.plot(s["eval"], s.loss, "o", color=col, ms=2.5, alpha=0.35, mew=0)
            ax.plot(s["eval"], best, color=col, lw=1.5, drawstyle="steps-post")
            ends.append([best.iloc[-1], lib, s["eval"].iloc[-1]])
        start = d[d["eval"] == 1].loss.mean()
        ax.set_ylim(d.loss.min() - 0.4, start + 1.2)  # failed trials far above are cut off
        if (d.loss > start + 1.2).any():
            ax.annotate(f"{(d.loss > start + 1.2).sum()} Versuche über {start + 1.2:.0f} abgeschnitten",
                        (0.98, 0.98), xycoords="axes fraction", ha="right", va="top",
                        fontsize=7, color="#aaaaaa")
        ax.axhline(start, color=st.NEUTRAL, lw=0.8)
        ax.annotate("heute", (1, start), xytext=(0, 3), textcoords="offset points",
                    fontsize=7, color="#aaaaaa")
        ends.sort()
        lo, hi = ax.get_ylim()
        for k in range(1, len(ends)):
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + 0.07 * (hi - lo))
        for y, lib, x in ends:
            ax.annotate(lib, (x, y), xytext=(5, 0), textcoords="offset points",
                        fontsize=7.5, va="center", color="#222222")
        ax.set_xlim(0.5, d["eval"].max() + 3)
        what = "beide Wochen" if fit == "both" else WEEKS[fit]
        ax.set_title(f"Gefittet auf {what}: price_mae, EUR/MWh", loc="left", fontsize=9)
        ax.set_xlabel("Auswertung (Marktlauf)")
    fig.savefig(FIG / "1_konvergenz.png", dpi=300, bbox_inches="tight")


def summary(df: pd.DataFrame, val: pd.DataFrame) -> pd.DataFrame:
    default = df[df["eval"] == 1]  # every search starts with today's calibration
    d0 = {w: default[f"mae_{w}"].dropna().mean() for w in WEEKS}
    rows = []
    for (lib, fit), d in df[df.fit != "both"].groupby(["lib", "fit"]):
        best = d.loc[d.loss.idxmin()]
        other = [w for w in WEEKS if w != fit][0]
        v = val[(val.lib == lib) & (val.fit == fit)]
        rows.append({"lib": lib, "fit": fit, "evals": len(d),
                     "train_default": d0[fit], "train_best": best.loss,
                     "val_week": other, "val_default": d0[other],
                     "val_best": v.val_mae.iloc[0] if len(v) else np.nan,
                     **{k: best[k] for k in PARAMS}})
    s = pd.DataFrame(rows)
    s["train_change"] = s.train_best - s.train_default
    s["val_change"] = s.val_best - s.val_default
    s.to_csv(RES / "summary.csv", index=False)
    return s


def fig_cv(s: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6), sharey=True)
    for ax, (fit, name) in zip(axes, WEEKS.items()):
        d = s[s.fit == fit].set_index("lib").reindex(list(LIBS)).dropna(how="all")
        x = np.arange(len(d))
        other = WEEKS[[w for w in WEEKS if w != fit][0]]
        for dx, col, c in ((-0.18, "train_change", st.BLUE), (0.18, "val_change", "#D55E00")):
            vals = d[col].values
            ax.bar(x + dx, vals, 0.34, color=c)
            for xi, v in zip(x + dx, vals):
                if np.isfinite(v):
                    ax.annotate(f"{v:+.1f}", (xi, v), xytext=(0, 3 if v >= 0 else -3),
                                textcoords="offset points", ha="center",
                                va="bottom" if v >= 0 else "top", fontsize=7.5)
        ax.axhline(0, color="#222222", lw=0.8)
        ax.set_xticks(x, [LIBNAME[l] for l in d.index], fontsize=8)
        ax.set_title(f"Gefittet auf {name}, geprüft auf {other}: Änderung price_mae, EUR/MWh",
                     loc="left", fontsize=9)
    st.legend_squares(axes[0], [(st.BLUE, "Trainingswoche"),
                                ("#D55E00", "andere Woche (Validierung)")], loc="upper center")
    fig.text(0.01, -0.02, "Unter null: besser als die heutige Kalibrierung. Ein Fit, der nur "
             "in der Trainingswoche hilft, ist an diese Woche angepasst.",
             fontsize=7.5, color="#aaaaaa")
    fig.savefig(FIG / "2_kreuzvalidierung.png", dpi=300, bbox_inches="tight")


def fig_params(df: pd.DataFrame) -> None:
    best = df.loc[df.groupby(["lib", "fit"]).loss.idxmin()]
    fig, axes = plt.subplots(1, len(PARAMS), figsize=(11.2, 3.0), sharey=True)
    fits = [f for f in ["2025-01-06", "2025-06-23", "both"] if f in set(best.fit)]
    label = {"2025-01-06": "Fit Januar", "2025-06-23": "Fit Juni", "both": "Fit beide"}
    for ax, k in zip(axes, PARAMS):
        lo, hi, d0 = PARAMS[k]
        for j, fit in enumerate(fits):
            for i, (lib, col) in enumerate(LIBS.items()):
                v = best[(best.lib == lib) & (best.fit == fit)][k]
                if len(v):
                    ax.plot(v.iloc[0], j + (i - 1) * 0.15, "o", color=col, ms=5, mew=0)
        ax.axvline(d0, color=st.NEUTRAL, lw=1)
        ax.set_xlim(lo - 0.04 * (hi - lo), hi + 0.04 * (hi - lo))
        ax.set_title(PNAME[k], loc="left", fontsize=8)
        ax.set_yticks(range(len(fits)), [label[f] for f in fits])
        ax.grid(axis="y", visible=False)
    st.legend_squares(axes[-1], [(c, LIBNAME[l]) for l, c in LIBS.items()] +
                      [(st.NEUTRAL, "heute")], loc="upper right", fontsize=7)
    fig.savefig(FIG / "3_parameter.png", dpi=300, bbox_inches="tight")


def fig_final(df: pd.DataFrame) -> pd.DataFrame:
    """Best fit on both weeks per library against today's calibration."""
    b = df[df.fit == "both"]
    if b.empty:
        return b
    best = b.loc[b.groupby("lib").loss.idxmin()].set_index("lib")
    today = b[b["eval"] == 1].iloc[0]
    rows = [("heute", today)] + [(l, best.loc[l]) for l in LIBS if l in best.index]
    ctrl = RES / "control.csv"
    if ctrl.exists():
        for _, r in pd.read_csv(ctrl).iterrows():
            rows.append((r.label.replace("nur Anfahrkosten ", "nur Anfahr-\nkosten "), r))
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.4))
    for ax, (col, title) in zip(axes, [("mae_2025-01-06", "price_mae Januar"),
                                       ("mae_2025-06-23", "price_mae Juni"),
                                       ("loss", "Mittel beider Wochen")]):
        x = np.arange(len(rows))
        v = [r[col] for _, r in rows]
        cols = [st.NEUTRAL] + [LIBS.get(l, "#56B4E9") for l, _ in rows[1:]]
        st.bars(ax, x, v, color=cols, fmt="{:.2f}")
        ax.set_xticks(x, [l for l, _ in rows], fontsize=7)
        ax.set_ylim(0, max(v) * 1.15)
        ax.set_title(f"{title}, EUR/MWh", loc="left", fontsize=9)
    fig.text(0.01, -0.06, "Bibliotheken: bester Parametersatz, gefittet auf beide Wochen "
             "(10 Marktläufe je Bibliothek). Hellblau: Kontrollläufe, nur der Faktor auf die "
             "Anfahrkosten geändert, alles andere wie heute.", fontsize=7.5, color="#aaaaaa")
    fig.savefig(FIG / "4_fit_beide_wochen.png", dpi=300, bbox_inches="tight")
    return best


def main():
    st.use()
    FIG.mkdir(exist_ok=True)
    df = load()
    vf = sorted(RES.glob("validation_*.csv"))
    val = pd.concat([pd.read_csv(f) for f in vf]) if vf \
        else pd.DataFrame(columns=["lib", "fit", "val_mae"])
    fig_convergence(df)
    s = summary(df, val)
    fig_cv(s)
    fig_params(df)
    fig_final(df)
    print(s[["lib", "fit", "evals", "train_default", "train_best", "val_default", "val_best",
             "train_change", "val_change", *PARAMS]].round(2).to_string())
    if "both" in set(df.fit):
        b = df[df.fit == "both"]
        print(b.loc[b.groupby("lib").loss.idxmin()].round(2).to_string())


if __name__ == "__main__":
    main()
