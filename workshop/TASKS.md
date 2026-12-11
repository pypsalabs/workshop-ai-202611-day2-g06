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
- **Person B, curtailment** (`curtailment_daily_mae_gwh`): u12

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
| 1 | Fuel prices: monthly gas price, check the lignite merit order | basis | A | done | see log A1 |
| 2 | 1.1 Plant availability (announced outages, seasonal availability) | medium | A | done | see log A2 |
| 3 | Must-run floors (minimum load of CHP, biomass, lignite) | medium | A | done | see log A3 |
| 4 | 1.2 Negative bids for wind and solar | medium | A | done | see log A4 |
| 5 | 2.2 Linear start-up costs | hard | A | done (market run) | see log A5 |
| 1 | 1.3 Wind capacity factors (offshore first) | medium | B | done | see log B1 |
| 2 | Rooftop/distribution solar not curtailable by the TSO; check `s_max_pu` | not rated | B | done (solar) | see log B2 |
| 3 | Cross-border trade limits (net import and export of DE-LU) | hard | B | done (simple cap) | see log B3 |
| 4 | January curtailment too low (128 vs 322 GWh): find where the model misses congestion | not rated | B | diagnosed | see log B4 |
| 5 | Seasonal heat-driven CHP must-run (winter > summer), replaces the gas part of A3 | not rated | B | done | see workshop/PERSON_B.md |
| 6 | Hourly flow-based limits from JAO (Core net position, maxBex) | hard | B | done | see PERSON_B.md, B7 |
| 7 | 2.1 Outside markets: Norway and Sweden done (B8); GB/IT/ES left out | hard | B | done (Nordic) | see PERSON_B.md, B8 |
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

### B2 small rooftop PV (done)
- `split_small_solar()` runs in the **grid run only**. Each German solar
  generator is split into a controllable 50 % and a 50 % share of small
  rooftop systems under 100 kW (Fraunhofer ISE, MaStR evaluation Feb 2024).
  The small systems are outside Redispatch 2.0, so TSOs cannot curtail them.
  They get a dispatch reward of −500 EUR/MWh and are curtailed only as a last
  resort. Both parts keep carrier `solar`, so the score still counts them.
- Effect: June curtailment MAE 63.2 → 57.7. January stays about the same.
- Caution: a first version lost half of the solar capacity because of a
  pandas index error, and its scores looked far too good (Jun 18.8). The
  function now checks that the total capacity stays the same.
- `s_max_pu` is not changed. A seasonal line rating (higher in winter, lower in
  summer) would push both weeks the wrong way.

### B3 net position cap DE-LU (done, simple version)
- Diagnosis (state after the cap: `workshop/figures/net_export_after_B3.png`): in June
  the market run exported up to **35 GW** at midday, against at most 15 GW
  observed. The model disposed of its surplus abroad. That kept the price
  from going negative, and the grid run could not carry those exports, which
  inflated the curtailment.
- `data/custom_extra_functionality.py` → `limit_net_position()`: the hourly
  net export of DE-LU over all borders is between −16.2 and +18.0 GW, in
  both runs. These are the minimum and maximum of the measured net position
  in 2025 without September (Energy-Charts). The yearly extremes are used, not
  a percentile and not the training weeks.
- Effect: June price MAE 16.7 → 14.8 and curtailment MAE 57.7 → 20.9.
  January is unchanged, because the cap hardly binds there.
- Improvement for later: replace the yearly cap with the daily max net
  positions of flow-based market coupling (JAO Publication Tool). They are
  published before the auction, so they are allowed for the test week too.

### B4 January curtailment (diagnosis, nothing committed to the model)
- Map (`workshop/figures/congestion_map_jan_jun.png`): on the windy days 6 to
  8 Jan the model curtails almost only at the coast. The north-south corridor
  is only 30-60 % loaded, so the model moves northern wind south too easily.
  In reality January curtailment comes mostly from this bottleneck.
- Sensitivity (`workshop/figures/sensitivity_line_limit.png`): with German
  lines at 50 % instead of 70 % of their rating in the grid run, January hits
  322 GWh exactly (MAE 27.4 → 13.1), but June doubles (245 → 532 GWh,
  MAE 20.9 → 43.1). **Not adopted.** A uniform limit fails one of the two
  weeks. A seasonal line factor would be tuning to the two weeks, and the
  physics points the other way: cold air lets lines carry more in winter.
- So the missing factor must be seasonal. Best candidate: **heat-driven CHP
  in winter** in the north (Hamburg, Berlin, Kiel, Bremen). Today the gas
  CHP must-run is 1.5 GW flat all year. A winter must-run would block grid
  capacity in the north and lower the January price (+19 too high). This
  overlaps A3, so A and B have to agree on it first.

### B1b offshore at its landing points (done by A, **B please review**)
- Check of the offshore distribution after B1: only North Sea vs Baltic was
  right. Within the North Sea, PyPSA-Eur put 2.4 GW at DE0 35 (Kiel/Neumünster)
  and 1.8 GW at DE0 86 (Hamburg-West), where no farm is connected, and
  **0 GW in the Emsland** (Diele, Dörpen West), where most of it lands.
  In the Baltic, 0.8 GW sat at Rostock instead of Lubmin.
- `connect_offshore_at_landing_points()` (B's section, after
  `reallocate_offshore`): the North Sea total is split by the grid connections
  in operation (TenneT project list): DE0 56 Emsland 3.8 GW, DE0 36
  Emden Ost/Jade 2.1 GW, DE0 44 Büttel 2.1 GW. Baltic: Lubmin (DE0 37)
  1.5 GW, Bentwisch (DE0 62) 0.05 GW. One generator per landing bus with the
  capacity-weighted profile of its sea, so B1's mapping and the total
  (9.5 GW) stay unchanged. DolWin5/BorWin5 (2025) left out.
- Market run unchanged (one zone). Grid run: Jan 130 → 137 GWh (MAE
  27.37 → 26.45), Jun 269 → 347 GWh (MAE 21.15 → 23.60). A small effect
  either way. Kept because it is the physical location, not fitted.

### Open points for B
- **For A (B8b changed the workflow):** `rules/backcast.smk` gives the grid run the solved
  market run as input, and `solve_week.py` calls `calibrate_grid_from_market(n, market)` from
  calibration.py if it exists. So the grid run now waits for the market run of the same week.
- **For A (after B7):** the June price is now 9 EUR/MWh too low on average (MAE 14.7 → 16.2).
  The Core limits keep the midday surplus in Germany. In the model it is curtailed at about 0,
  while in reality it sells at negative prices or is stored. Batteries (missing in the model) or
  the negative bids are candidates.
- **January curtailment is too low** (128 against 322 GWh). On 7 Jan the
  observed value is 103 GWh, the model has 17.
- **For A:** in January the model exports 6.8 GW on average, against 2.3 GW
  observed, even without the cap binding. The neighbours look too expensive in
  the model, or German plants too cheap. This probably also explains part of
  the January price bias (+19).
- The solar weekend in June (Sat 28, Sun 29) is still too high.

### A1 fuel prices (done)
- `workshop/calibration.py` → `_fuel_prices()`, for all countries:
  - The cost data had lignite at 7.94 EUR/MWh thermal, the same as hard coal
    (7.82), so lignite plants cost more than hard coal plants (92–119 against
    76–103 EUR/MWh) and barely ran.
  - Gas: TTF front-month index of EEX, set before each month, so it is known
    before every auction (also in the test week). It is multiplied by 1.11
    for the lower heating value, plus 0.5 transport.
  - Hard coal: 14.30 + 1.25 transport. Lignite: 3.10. Both from the EWI
    Merit-Order Tool 2025 documentation.
- Result: the merit order is lignite < hard coal < gas, and lignite runs as
  base load in January.

### A2 plant availability (done)
- `_thermal_availability()`: average unavailability (EWI, Table 5) for all
  countries: lignite 13 %, hard coal 20 %, gas 13 %, oil and waste 15 %.
- `_biomass_availability()`: German biomass capacity factor 0.45 instead of
  1.0 (36 TWh from 9.1 GW in 2024, Energy-Charts). 2024 is used because the
  2025 total includes the test week.
- **Correction:** B1 was pulled in before the A2 runs. The A2 numbers in
  commit `2ab1c27` therefore include B1. The table below compares with the
  fuel + B1 state from log B1.

### A3 must-run floors (done)
- `_must_run()`: German lignite 4 GW and gas CHP 1.5 GW in every hour. The
  BNetzA report on minimum generation (2021) found 13–14 GW of conventional
  generation in hours with negative prices in 2019/20. About 8 GW of that was
  nuclear, which leaves about 5.5 GW. **The split between lignite and gas is
  our assumption.**
- `_biomass_must_run()`: German biomass feeds in flat at its capacity factor
  (mostly biogas on fixed EEG tariffs).

### Scores, step by step (each row on top of the one before)

| Step | price_mae Jan | price_mae Jun | curtailment Jan | curtailment Jun |
|---|---|---|---|---|
| Baseline | 22.24 | 18.73 | 20.44 | 72.53 |
| A1 fuel prices | 21.74 | 17.69 | 19.35 | 73.27 |
| B1 wind | 25.98 | 18.36 | 31.64 | 46.59 |
| A2a thermal availability | 26.79 | 18.23 | 30.87 | 46.92 |
| A2b biomass CF 0.45 | 28.18 | 18.68 | 34.23 | 45.22 |
| A3a must-run lignite and gas | 27.51 | 17.39 | 31.87 | 52.38 |
| A3b biomass flat | 27.51 | 16.67 | 26.93 | 63.16 |
| B2 small rooftop PV not curtailable (grid run) | 27.51 | 16.67 | 27.51 | 57.72 |
| B3 net position cap DE-LU | 27.51 | 14.78 | 27.37 | 20.86 |
| A4 negative bids, market run only | 27.51 | 14.66 | 27.37 | 21.15 |
| B1b offshore at landing points (by A) | 27.51 | 14.66 | 26.45 | 23.60 |
| B5 seasonal gas CHP must-run | 26.36 | 14.97 | 21.47 | 23.15 |
| A5 linear unit commitment, market run only | 24.08 | 14.67 | 21.47 | 23.47 |
| B7 JAO Core limits: net position and maxBex per hour | 23.23 | 16.24 | 19.27 | 22.04 |
| B8 Norway and Sweden as markets behind 7 HVDC links, flat previous-month price | 22.05 | 20.39 | 40.02 | 17.97 |
| B8b grid run keeps the market schedule of the Nordic HVDC links | 22.05 | 20.39 | 17.22 | 15.46 |
| B8c Nordic price by hour of day from the previous month | 21.13 | 16.68 | 15.19 | 14.02 |
| A8 seasonal French nuclear availability | 20.28 | 14.76 | 13.61 | 19.97 |
| B11 German hard coal capped at its 2024 maximum output, 10 GW | 20.20 | 14.75 | 13.53 | 20.28 |
| A9 wind and solar bids by support cohort (Hirth 2026), on top of B11 (**current `main`**) | 20.20 | 14.69 | 13.53 | 20.85 |

Current `main`: price bias Jan +7.1, Jun −4.5. Price correlation Jan 0.84,
Jun 0.94 (0.935).

### A4 negative bids for wind and solar (done)
- `_negative_bids()`, called last in `calibrate()` so that B1 sees whole
  generators: every German solar, onshore and offshore generator is split into
  tranches with the same profile and carrier (the curtailment metric counts by
  carrier, so nothing changes there).
  - Shares from FfE, "German electricity prices on EPEX Spot 2024" (Dec 2024):
    74.5 % of PV and 65.5 % of wind get a fixed tariff or a market premium that
    § 51 EEG does not cut. About 60 GW of the PV is on the fixed tariff
    (Strommarkttreffen, Sept 2024).
  - Bids: fixed-tariff PV −150 (the TSOs sell it with price limits of −200 to
    −100 since 21.02.2025, § 5 EEV), PV with an unrestricted premium −100, wind
    with an unrestricted premium −20 (support value minus market value, rough),
    the rest (plants under § 51, plants out of the EEG) at about 0.
  - Result: GW at each bid: solar 67.6 / 14.0 / 27.9, wind 49.4 / 0 / 26.0.
- Only in the **market** run. In the grid run, B2 already keeps small rooftop
  PV running. If both splits ran there, B's tranches would be split again.
  (A first try in both runs, before B2/B3, moved curtailment a lot:
  Jun 63 → 35, Jan 27 → 32.)
- Result on top of B3: Jun price_mae 14.78 → 14.66, the first negative hour
  (model −20, observed −24). Jan unchanged. Curtailment Jun 20.86 → 21.15.
- Why so little: the June market curtails 490 GWh, but almost all of it at
  a price of 0, from the plants that bid 0 (27 GW of solar, 26 GW of wind).
  In 31 of the 32 observed negative hours the model is at 0, usually
  0.01 to 30 EUR/MWh above the observed price. The surplus seldom uses up
  the zero tranche. Making more plants bid negative than the sources show
  would be fitting to the price.
- Kept: it is sourced and acts as soon as a week has more surplus
  (spring, holidays).

### A5 linear start-up costs, 2.2 (done, market run only)
- `_unit_commitment()`: OCGT, CCGT, hard coal and lignite in all countries
  become committable with PyPSA-Eur's own parameters
  (`data/unit_commitment.csv`: minimum load 0.2/0.45/0.38/0.5, minimum up
  time 0/4/8/8 h, start-up cost 24/60/49/49 EUR/MW). Linearised: each
  clustered generator is a fleet, its status is the share online.
  `scripts/backcast/solve_week.py` now passes
  `linearized_unit_commitment=True` (no effect without committable plants).
- Must-run stays in force: with UC, `p_min_pu` is the minimum load of a
  *running* unit. So the A3 lignite floor (4 GW, `_must_run_blocks()`) and
  B5's heat-driven CHP series (`_split_must_run_series()`) are split off as
  non-committable blocks, and only the rest is committable. Checked: in the
  January market run, CHP blocks are 4.3 to 6+ GW and lignite is 4.0 GW.
  `_unit_commitment()` therefore runs after `_curtailment_changes()`.
- **Market run only:** the grid run takes 195 s instead of 25 s with UC (a
  round 9 instead of 3 to 4 minutes), and the price comes from the market run.
  A test with UC in both runs (before B5) gave the same price.
- Result on top of B5: price_mae Jan 26.36 → 24.08, Jun 14.97 → 14.67.
  Before B5 it was Jan 27.51 → 25.52, Jun 14.66 → 13.98. With UC the June
  evening is about 10 higher (observed still 30 higher) and the midday
  lower; in January the nights are about 5 lower and morning and evening
  peaks appear. Correlation Jan 0.92 → 0.84, Jun 0.93. Curtailment Jun
  23.15 → 23.47, Jan unchanged.
- **Where the January bias comes from** (before B5): daily means
  model/observed: 6 Jan 95/25, 7 Jan 104/58, 8 to 12 Jan only 0 to +10. The
  bias is almost all the windy 6 and 7 January: surplus that does not get
  out (exports, neighbours), not start-up costs.

### A6 experiment: automatic calibration with cross-validation (not adopted)
- `workshop/calib_search/`, details in `ERGEBNIS.md`. optuna, nevergrad and scipy tuned four
  parameters within their source ranges (lignite must-run 2–6 GW, unavailability ×0.7–1.3,
  wind premium bid −40 to −5, start-up cost ×0.5–2), price only, market run only. Each
  library fitted one week and was checked on the other, then fitted both weeks.
- **Cross-validation:** fitted on January, optuna and scipy make June twice as bad (+16.7 and
  +15.6 EUR/MWh). They raise the lignite must-run to over 5 GW. Fitted on June, every library
  lowers it to 2 GW. **The lignite must-run is seasonal; a fixed fitted value overfits.**
- Best fit on both weeks: optuna 18.48 (today 19.73). It relies on the seasonal levers
  (must-run 2.6 GW, unavailability ×0.78), so it is not adopted.
- **Start-up costs went up in all six searches.** Start-up ×1.9 alone gives 19.08 (Jan
  22.37, Jun 15.79), ×1.5 gives 19.33. This is the one candidate that holds in both weeks, but
  it **needs a source** before adoption; otherwise it is fitted too.
- Libraries: optuna converges fastest, nevergrad (NGOpt) generalises best but wastes the
  first evaluations at small budgets, scipy Nelder-Mead is slowest. Use any of them only
  with cross-validation.

### A7 diagnosis: influence of the neighbours' prices (training weeks only)
- `workshop/neighbour_prices/`, see its README. Observed day-ahead prices of 12 neighbouring
  zones (Energy-Charts), **training weeks only**, never used for the test week, nothing in
  `calibration.py`. Each neighbour is set to its observed price in the market run; trade
  limits unchanged.
- All neighbours at their real price: price_mae Jan 21.1 → **12.0**, Jun 16.7 → **6.8**.
  About half of the price error comes in through the neighbours.
- Biggest single effects: June France −6.8 (FR is 32 EUR/MWh too cheap in the model; heat wave
  at the end of June), Switzerland −6.3, Austria −5.1. January France −4.6, Netherlands −3.8.
  Fixing one zone alone can hurt (Jan CH +4.0, Jun Nordics +6.0), because errors cancel.
- With real neighbours, 6 and 7 January stay too expensive. That part is German (wind,
  lignite flexibility).
- **Allowed next step:** model the causes with pre-auction data, first the French nuclear
  availability from announced outages (REMIT/ENTSO-E).

### A8 seasonal French nuclear availability (done)
- Found by A7: in June the model's French price was 32 EUR/MWh too low. The model gave French
  nuclear one yearly factor, 0.715 × 65.7 GW = 47 GW in every month. That is more than the
  real yearly mean (about 43.5 GW), and EDF schedules its refuelling outages in summer.
- `_fr_nuclear_seasonal()`: availability in GW per month = French nuclear net generation of
  2024 in that month (Energy-Charts, `workshop/fr_nuclear/`) plus the usual gap between
  availability and output (Argus: 1.5 GW, 4 GW in April to August). Jan 49.6, Jun 40.5,
  Sep 39.4 GW. 2024 is a closed year, so the test week uses nothing from 2025. Announced
  outages (REMIT) would be better but need an ENTSO-E or RTE token.
- French price in the model minus observed (diagnosis only): Jan +5 → −0.6, Jun −32 → −2.7.
- Scores against B8c: price_mae Jan 21.13 → **20.28**, Jun 16.68 → **14.76**. Curtailment
  Jan 15.17 → **13.61**, **Jun 14.16 → 19.97 (worse)**.
- **Why B10 failed and A8 works (for B):** B10 and A8 were done at the same time. B10
  multiplied its monthly factors by the existing `p_max_pu`, which is already 0.715 for French
  nuclear (from `data/nuclear_p_max_pu.csv`). The fleet was thus cut twice: about 39 GW in
  January and 32 GW in June, instead of about 49 and 40. That is why France overshot (June 80
  against 62 EUR/MWh) and January got worse. A8 sets the availability in GW and *replaces*
  the factor. B10's hook stays switched off, so the two do not stack. BE, CH and CZ from B10
  could be redone the same way.
- **For B:** June curtailment gets worse (363 GWh against 230 observed). With a more expensive
  France, the June trade changes. Please check whether the June curtailment now shows a
  different weakness of the grid run.

### Test week with A8 (candidate, not handed in)
- `workshop/submission/candidates/2025-09-15_with_A8.csv`, made with `backcast_test` on the
  current main (A1–A5, A8, B1–B8, B10 off). **Update (B):** the group decided to hand in the
  version with A8 + B11; `workshop/submission/2025-09-15.csv` now holds it (commit 4f81128).
- Model only (`testwoche_vergleich.png`): mean price 39.5 → 54.0 EUR/MWh (French nuclear in
  September 39.4 instead of 47 GW), peak 161 in both; curtailment 266 → 337 GWh.

### A9 negative prices: wind and solar bids by support cohort (done)
- Why the model had almost no negative prices: in the 32 observed negative hours of June,
  the wind and solar that bid 0 (24 GW available) absorbed the surplus; only once was it used
  up, and then the price fell to −20 (observed −24).
- `BID_TRANCHES` (A4 kept as `BID_TRANCHES_A4`): cohorts from Hirth (2026), *Do wind and solar
  curtail at negative electricity prices?*, arXiv 2609.10053, Figure 4 (capacity per cohort from
  the plant register). Solar: 54 % no incentive (−150), 8 % old premium (−110), **24 % under the
  6/4/3-hour rules (0 to −50)**, 14 % at 0 (A4 had 25.5 % at 0). Wind: 68 % premium cohorts
  (0 to −41), 28 % at 0, 3 % deep. Cohorts with a range are spread over four steps in that range.
- The paper's measured response rates (wind 27 %, solar 9 % in 2025) are **not** used: the 2025
  values include the test week, and without the flexibility that absorbs the rest in reality
  (batteries, flexible demand) they push the price to −150.
- Result, re-scored on top of B11: June negative hours 1 → 11 (observed 32), all 11 in observed
  negative hours (no false alarm), at the weekend. price_mae Jun 14.75 → 14.69, Jan unchanged
  (20.20). Curtailment Jun 20.24 → 20.85, Jan 13.51 → 13.53. A first version with the middle of each range (−20 flat) gave Jun 15.34
  (too deep on Saturday). Test week, model only: 0 → 2 negative hours (minimum −6),
  mean price and curtailment unchanged (54.0 EUR/MWh, 334 → 336 GWh). The handed-in file
  (A8 + B11) is not regenerated; with A9 it would differ only in these hours.
- Not reached: the weekday negatives of 23 and 24 June (−20 to −33). There the model exports
  about 19 GW at midday, of which ~7 GW over non-Core borders (DK, CH, Nordics) — for B.
- Figure: `workshop/negative_prices/negative_preise.png`.

### Open points for A (next session)
- **January is too high by about 20 EUR/MWh.** Error by time of day (model
  minus observed): night +40, morning and day +14, evening +6, late +23. At
  night hard coal sets the price (93–127 EUR/MWh) while lignite runs anyway.
  Must-run does not change that. Candidates:
  - start-up costs (2.2), because lignite bids below its costs at night
    instead of shutting down;
  - cross-border limits and neighbours, because the January price stays at
    about 80–100 even on the windy 6 and 7 Jan;
  - check the VOM of the cost data: lignite and coal 4.1, CCGT 5.7 EUR/MWh,
    against 1.3–1.7 at EWI.
- **June:** midday is +10 too high and the evening −20 too low. The negative
  bids (A4) are in place, but the surplus is too small to reach them; look at
  more surplus (no batteries in the model, exports) or start-up costs (2.2).
- The biomass cap (A2b) makes January worse (+1.4). It is well sourced; keep
  it unless a cause is found.
- CO2 is still the yearly mean of 74 EUR/t. Monthly values would be a small
  extra step; the monthly figures we have so far are only rough.
- **For B:** A2b and A3 move the curtailment a lot. More must-run in the
  north means more curtailment in June (46.6 → 63.2), and January gets
  better (31.6 → 26.9).

