"""Overview of a backcast run: price, curtailment and German dispatch for both training weeks.

Usage: pixi run python workshop/analysis/plot_overview.py [output.png]
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

WEEKS = {"2025-01-06": "January week", "2025-06-23": "June week"}
RUN = ROOT / "results/de-backcast-2025/backcast/weeks"
OBS, MODEL = st.TEXT, "#0072B2"


def german_dispatch(week, index):
    """Hourly German dispatch per technology group in the market run, GW."""
    n = pypsa.Network(RUN / week / "solved_market.nc")
    de = n.buses.index[n.buses.country == "DE"]
    gen = n.generators[n.generators.bus.isin(de)]
    p = n.generators_t.p[gen.index].T.groupby(gen.carrier).sum().T
    su = n.storage_units[n.storage_units.bus.isin(de)]
    if len(su):
        ps = n.storage_units_t.p[su.index].clip(lower=0).T.groupby(su.carrier).sum().T
        p = p.join(ps)
    load = n.loads_t.p_set[n.loads.index[n.loads.bus.isin(de)]].sum(axis=1)
    p.index = p.index.tz_localize("UTC")
    load.index = load.index.tz_localize("UTC")
    return st.by_group(p.T).T.reindex(index) / 1e3, load.reindex(index) / 1e3


def main(out):
    st.use()
    fig, axes = plt.subplots(3, 2, figsize=(11.2, 8.4), sharey="row")
    for col, (week, name) in enumerate(WEEKS.items()):
        pred = pd.read_csv(RUN / week / "predictions.csv", parse_dates=["time_utc"]).set_index("time_utc")
        pred.index = pred.index.tz_localize("UTC")
        m = pd.read_csv(RUN / week / "metrics.csv").iloc[0]
        t = pred.index

        # 1. hourly price
        ax = axes[0, col]
        ax.plot(t, pred.price_observed, color=OBS, lw=1.2, label="Observed")
        ax.plot(t, pred.price_model, color=MODEL, lw=1.2, label="Model")
        ax.axhline(0, color="#aaaaaa", lw=0.6)
        ax.set_title(f"{name}: day-ahead price DE-LU, EUR/MWh", loc="left", pad=16)
        ax.text(0.0, 1.02, f"MAE {m.price_mae:.1f}  ·  bias {m.price_bias:+.1f}  ·  r {m.price_correlation:.2f}",
                transform=ax.transAxes, fontsize=7.5, color="#666666", va="bottom", ha="left",
                bbox=dict(fc="white", ec="none", pad=0))

        # 2. daily curtailment
        ax = axes[1, col]
        day = pd.to_datetime(pred.time_local).dt.normalize().values
        daily = pred[["curtailment_observed", "curtailment_model"]].groupby(day).sum() / 1e3
        x = np.arange(len(daily))
        w = 0.38
        st.bars(ax, x - w / 2, daily.curtailment_observed.values, OBS, width=w, labels=False)
        st.bars(ax, x + w / 2, daily.curtailment_model.values, MODEL, width=w, labels=False)
        ax.set_xticks(x, [d.strftime("%a %d") for d in daily.index])
        ax.set_title(f"{name}: grid curtailment of wind and solar, GWh per day", loc="left", pad=16)
        ax.text(0.0, 1.02, f"MAE {m.curtailment_daily_mae_gwh:.1f} GWh/d  ·  week: observed "
                f"{m.curtailment_observed_gwh:.0f}, model {m.curtailment_model_gwh:.0f} GWh",
                transform=ax.transAxes, fontsize=7.5, color="#666666", va="bottom", ha="left")

        # 3. German dispatch, market run
        ax = axes[2, col]
        disp, load = german_dispatch(week, t)
        ax.stackplot(t, disp.T.values, colors=[st.GROUPS[g] for g in disp.columns], lw=0)
        ax.plot(t, load, color=OBS, lw=1.0)
        ax.set_title(f"{name}: generation in Germany (model, market run), GW", loc="left")

        for ax in (axes[0, col], axes[2, col]):
            ax.xaxis.set_major_locator(mdates.DayLocator())
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
            ax.set_xlim(t[0], t[-1])

    st.legend_squares(axes[0, 0], [(OBS, "Observed"), (MODEL, "Model")], loc="upper right")
    st.legend_squares(axes[2, 1], [(st.GROUPS[g], g) for g in reversed(disp.columns)] + [(OBS, "Load (line)")],
                      loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7.5)
    fig.savefig(out, dpi=300)
    print(f"saved {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/de-backcast-2025/backcast/overview.png")
