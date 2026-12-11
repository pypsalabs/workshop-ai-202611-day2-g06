"""Daily errors of price and curtailment: baseline against the current model, both training weeks."""
import pandas as pd
rows = []
for w in ["2025-01-06", "2025-06-23"]:
    b = pd.read_csv(f"workshop/backcast-baseline/{w}/predictions.csv", index_col=0, parse_dates=True)
    c = pd.read_csv(f"results/de-backcast-2025/backcast/weeks/{w}/predictions.csv", index_col=0, parse_dates=True)
    start = pd.Timestamp(w); end = start + pd.Timedelta(days=7)
    b, c = b[(b.index >= start) & (b.index < end)], c[(c.index >= start) & (c.index < end)]
    for day, cd in c.groupby(c.index.date):
        bd = b[b.index.date == day]
        rows.append(dict(
            day=pd.Timestamp(day).strftime("%a %d %b"),
            price_err_base=(bd.price_model - bd.price_observed).abs().mean(),
            price_err_now=(cd.price_model - cd.price_observed).abs().mean(),
            price_bias_now=(cd.price_model - cd.price_observed).mean(),
            curt_obs=cd.curtailment_observed.sum() / 1e3,
            curt_base=bd.curtailment_model.sum() / 1e3,
            curt_now=cd.curtailment_model.sum() / 1e3,
        ))
d = pd.DataFrame(rows).set_index("day")
d["curt_err_base"] = (d.curt_base - d.curt_obs).abs()
d["curt_err_now"] = (d.curt_now - d.curt_obs).abs()
d["price_worse"] = d.price_err_now > d.price_err_base
d["curt_worse"] = d.curt_err_now > d.curt_err_base
print(d.round(1).to_string())
d.round(2).to_csv("/home/coder/extdata/daily_vs_baseline.csv")
