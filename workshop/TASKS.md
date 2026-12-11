# Our calibration plan: German backcast 2025

Shared task list for our group. The full rules are in [BACKCAST.md](BACKCAST.md).

## Goal

Make the model reproduce two things observed in Germany in 2025 (lower scores are better):

| Quantity | Model definition | Score |
|---|---|---|
| **Day-ahead price** DE-LU, hourly | marginal price of the German zone in the `market` run | `price_mae` (EUR/MWh) |
| **TSO wind and solar curtailment** | unused wind and solar in the `grid` run minus the same in the `market` run | `curtailment_daily_mae_gwh` |

The target is the **day-ahead** price, not the intraday price. The definitions in
`scripts/backcast/compute_metrics.py` must not change.

- **Training weeks** (tune and score here): 6 to 12 Jan and 23 to 29 Jun 2025.
- **Test week** (hand in, scored by the organisers): 15 to 21 Sep 2025.

**Rules for every change:**

- It needs a reason that holds for any week of 2025. Tuning numbers until they
  match the observed training series is overfitting.
- Do not use any observed outcomes of 15 to 21 Sep 2025. That covers prices of
  any zone, flows, generation, curtailment and redispatch, and monthly
  aggregates that include those days. Data known before the auction is
  allowed: fuel and CO2 prices, capacities, announced outages, published trade
  limits.

**Run and score:**
`pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml`
(about 2 min) and then check `results/de-backcast-2025/backcast/metrics_summary.csv`.

**Baseline problems to fix** (from BACKCAST.md):

- The price is too flat: it misses the evening peaks (120 to 250 EUR/MWh) and
  never goes negative, although June had 32 negative hours.
- In January the price is too high on the windy first day.
- In June the model curtails 3 times too much, in midday solar peaks. The
  observed curtailment follows the wind.

---

## Direction 1: Change the numbers (`workshop/calibration.py`, seconds per run)

### 1.1 Plant availability
Right now thermal plants are always 100 % available. Add planned and forced
outages, for example from announced unavailability on the ENTSO-E Transparency
Platform or EEX, or from typical seasonal availability factors, by setting
`p_max_pu` below 1. *Expected effect:* less supply, so higher prices and
sharper evening peaks.

### 1.2 Negative bids for wind and solar
Wind and solar currently bid at about 0 EUR/MWh, so the price can never go
below zero. Give part of the fleet a negative `marginal_cost`, based on market
premiums or support schemes (EEG: no payment after several negative hours for
new plants, older plants still paid). Do not fit this to the observed price.
*Expected effect:* negative prices in sunny and windy hours.

### 1.3 Rescale the wind capacity factors
The model's wind is off: offshore is about 1.5 times too high (capacity factor
0.48 against 0.32 measured), and onshore is right on average but too peaky.
Calibrate it against real 2025 output from online sources (for example
Energy-Charts or ENTSO-E):

- Move offshore `p_nom` from Baltic nodes to North Sea nodes, where the farms are.
- Map the hourly `p_max_pu` onto a curve fitted to measured output.

Cautions:

- Measured output is after curtailment. Only correct for losses (wakes,
  outages, cable losses), or the `grid` run loses the curtailment it should
  produce.
- Leave September out of any fit.
- The alternative in the workflow (other turbine type, `smooth: true`) takes
  about 15 minutes per change.

---

## Direction 2: Add constraints and components

### 2.1 Trade with markets outside the model (GB, IT, ES, also NO, SE)
The model ends at the nine land neighbours, so imports and exports to Great
Britain, Italy, Spain, Norway and Sweden are missing, and western Denmark sheds
load in January. Add these markets as external nodes or generators with limits
on the cross-border transfer capacity (NTC). Their price must come from
allowed data, such as fuel and CO2 prices or a simple supply curve, and **not**
from their observed prices or flows in the test week. Goes in `calibrate()`.

### 2.2 Linear start-up costs
Thermal plants currently have no start-up costs and no must-run. Add
linearised unit commitment (start-up cost, minimum load) for coal, lignite and
gas. Use `committable` with linearised UC, or a custom constraint in
`data/custom_extra_functionality.py`. *Expected effect:* evening price peaks,
plants running through low-price hours, and lower prices on windy hours.
Check the solve time.

---

## Direction 3: Change the workflow (`scripts/backcast/solve_week.py` and rules)

### 3.1 The grid run keeps the market trade
Today the `grid` run re-optimises everything, including cross-border flows.
In reality redispatch happens after the market: the trade from the day-ahead
market is fixed. Fix the cross-border flows (and possibly the dispatch outside
Germany) of the `grid` run to the results of the `market` run, so that
curtailment comes only from internal German congestion. This needs the
`market` run to be solved first. *Expected effect:* more realistic curtailment,
especially in June.

### 3.2 Flow-based market coupling
Now the `market` run uses NTC-like line limits between the zones. Central
Western Europe actually uses flow-based market coupling. Model it with PTDFs
and RAM limits on critical branches, for example from the JAO Publication
Tool. Trade limits published before the auction are allowed for any week,
including the test week. *Expected effect:* more realistic imports and exports,
so a better price.

---

## Who does what

We are two people. Each of us owns one score, so our changes rarely touch the
same thing. Write your name next to "Person A" or "Person B".

- **Person A, price** (`price_mae`): u11
- **Person B, curtailment** (`curtailment_daily_mae_gwh`): ______

### Why this order
The baseline price is squeezed into too narrow a range (model 0 to 107 EUR/MWh,
observed −33 to 247). It is too high at night (+20 in Jan), too low in the
evening (−20 to −49 in Jun) and never negative. Start-up costs, plant outages
and negative bids are what is missing. In June the model curtails 3 times too
much, in solar peaks, while the observed curtailment follows the wind.

The order follows the organisers' difficulty hints: medium first, hard later,
and leave out what they advised against. Fuel prices are not on their list but
come first, because every other change builds on the merit order: today
lignite (92 to 119 EUR/MWh) is more expensive than hard coal (76 to 103), and
gas is fixed at 42.9 EUR/MWh instead of the monthly price.

| Priority | Task | Difficulty (organisers) | Owner | Status | Effect on scores |
|---|---|---|---|---|---|
| 1 | Fuel prices: monthly gas price, check the lignite merit order | basis | A | done | price_mae Jan 22.24 → 21.74, Jun 18.73 → 17.69; curtailment Jan 20.44 → 19.35, Jun 72.53 → 73.27 |
| 2 | 1.1 Plant availability (announced outages, seasonal availability) | medium | A | done | thermal unavailability (EWI) and German biomass capacity factor 0.45: price_mae Jan 21.74 → 28.18, Jun 17.69 → 18.68 (price correlation Jan 0.84 → 0.92, night prices now too high, see must-run); curtailment Jan 19.35 → 34.23, Jun 73.27 → 45.22 |
| 3 | Must-run floors (minimum load of CHP, biomass, lignite) | medium | A | done | lignite 4 GW + gas CHP 1.5 GW must-run, biomass flat: price_mae Jan 28.18 → 27.51, Jun 18.68 → 16.67; curtailment Jan 34.23 → 26.93, Jun 45.22 → 63.16 |
| 4 | 1.2 Negative bids for wind and solar | medium | A | open | |
| later | 2.2 Linear start-up costs | hard | A | open | |
| 1 | 1.3 Wind capacity factors (offshore first) | medium | B | done | see log B1 |
| 2 | Rooftop/distribution solar not curtailable by the TSO; check `s_max_pu` | not rated | B | open | |
| later | Cross-border trade limits (net import and export of DE-LU) | hard | | open | |
| later | 2.1 Outside markets GB/IT/ES (mainly fixes DK load shedding) | hard | | open | |
| skip | 3.1 Grid run keeps market trade | don't try | | | |
| skip | 3.2 Flow-based market coupling | don't try | | | |

### Working together without conflicts

- **A:** put your changes in a function of your own in `workshop/calibration.py`,
  for example `_price_changes(n)`.
- **B:** do the same, for example `_curtailment_changes(n)`.
- `calibrate()` only calls the two functions. That way you rarely edit the same
  lines.
- Wind (1.3) also changes the price. Tell A when it is pushed, and A reruns
  before comparing scores.
- Change one thing at a time, rerun, and write down the scores from
  `metrics_summary.csv` in the table.
- Commit small and often. Before every push: `git pull --rebase`. Never
  force-push.
- Only one agent runs in each workspace at a time.

## Log

### B1 wind (done)
- `workshop/calibration.py` → `_curtailment_changes()`:
  - Offshore: the Baltic Sea gets 1.8 GW (WindGuard, end of 2024) and the rest
    goes to the North Sea. The model had half of the capacity in the Baltic.
  - The hourly German wind capacity factor is mapped quantile by quantile onto
    measured 2025 output (Energy-Charts, **without September**), with the 2024
    curtailment shares from BNetzA added back (offshore 15 %, onshore 3 %).
    The mean offshore capacity factor drops from 0.48 to 0.37, and onshore
    peaks are flatter.
- Fit: `pixi run python workshop/fit_wind.py`. It writes
  `data/backcast/wind_cf_mapping.csv` and the figures in `workshop/figures/`.
  Snakemake does not see changes to the CSV, so rerun with
  `--forcerun solve_week` after a new fit.
- Result: the wind availability per day now matches reality. January
  curtailment is worse (81 instead of 322 GWh). Before, the model got it
  roughly right only because offshore wind was far too high. The real cause
  is visible now: on windy days (6 and 7 Jan) the model price stays at about
  80 instead of 5 to 40, so thermal plants keep running. The next steps are
  A (start-up costs, must-run) and B (3.1).
- Scores of B1 alone (baseline → B1): Jan price MAE 22.2→25.5, corr
  0.83→0.91, curtailment MAE 20.4→34.4; Jun price MAE 18.7→19.3, curtailment
  MAE 72.5→47.0.
- **Scores with A's fuel prices and B1 together** (current state of `main`):

  | Week | price_mae | price_bias | price corr | curtailment_daily_mae_gwh |
  |---|---|---|---|---|
  | Jan | 25.98 | +15.5 | 0.91 | 31.64 |
  | Jun | 18.36 | +0.6 | 0.90 | 46.59 |

- **For A:** with less wind in the model, the January price is now too high on
  average (bias +15.5). On windy days the model stays at about 100 instead of
  5 to 40, and the evening peaks are still missing. Must-run and plant
  availability will change this. Pull and rerun before you compare scores.
- **Next for B:** 3.1 is "don't try" according to the organisers. Next is
  solar that the TSO cannot curtail, and `s_max_pu`.
