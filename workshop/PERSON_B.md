# Person B: curtailment, what was done and why

Owner: u12 (Person B, score `curtailment_daily_mae_gwh`). Partner: u11 (Person A, price).
Task list and the shared score table: [TASKS.md](TASKS.md). Rules of the task: [BACKCAST.md](BACKCAST.md).

This document records every step of Person B in order. Each step has the reason, the
data, the method, the intermediate results, and the dead ends, so the group can follow
the work and reuse it in the presentation.

## Summary

| Step | What | Curtailment MAE Jan | Curtailment MAE Jun | Price MAE Jan | Price MAE Jun |
|---|---|---|---|---|---|
| Baseline | PyPSA-Eur defaults | 20.44 | 72.53 | 22.24 | 18.73 |
| B1 | Wind: offshore to the North Sea, availability mapped to measured output | 31.64 | 46.59 | 25.98 | 18.36 |
| B2 | Small rooftop PV cannot be curtailed by TSOs (grid run) | 27.51 | 57.72 | 27.51 | 16.67 |
| B3 | Net position of DE-LU capped at its 2025 range | 27.37 | 20.86 | 27.51 | 14.78 |
| B4 | Diagnosis of the low January curtailment (model unchanged) | – | – | – | – |
| B1b | Offshore wind fed in at its real grid connection points (done by A) | 26.45 | 23.60 | 27.51 | 14.66 |
| B5 | Seasonal, heat-driven gas CHP must-run | 21.47 | 23.15 | 26.36 | 14.97 |
| B6 | Experiment: grid run keeps the market trade (not adopted) | – | – | – | – |
| A5 | Linear unit commitment in the market run (done by A) | 21.47 | 23.47 | 24.08 | 14.67 |
| B7 | Hourly Core flow-based limits from JAO | 19.27 | 22.04 | 23.23 | 16.24 |
| B8 | Norway and Sweden behind 7 HVDC links (flat previous-month price) | 40.02 | 17.97 | 22.05 | 20.39 |
| B8b | Grid run keeps the market schedule of these HVDC links | 17.22 | 15.46 | 22.05 | 20.39 |
| B8c | Nordic price by hour of day from the previous month | 15.19 | 14.02 | 21.13 | 16.68 |
| B9 | Experiment: weather-dependent line rating (not adopted) | 21.56 | 17.28 | 21.13 | 16.68 |
| B10 | Experiment: neighbours' nuclear availability by month (not adopted) | 17.59 | 27.99 | 23.50 | 15.67 |
| B11 | German hard coal capped at its 2024 maximum output (10 GW), on top of B8c | 15.01 | 14.02 | 20.91 | 16.65 |
| A8 + B11 | Person A's seasonal French nuclear (A8) together with B11 (current `main`) | **13.53** | 20.28 | **20.20** | **14.75** |

Each row also contains Person A's changes made before it (fuel prices, plant availability,
must-run, negative bids). The full chain is in the "Scores, step by step" table of
[TASKS.md](TASKS.md). Curtailment MAE is in GWh per day and price MAE in EUR/MWh; lower is
better.

![Scores step by step](figures/status_scores.png)
![Current model against baseline and observed](figures/status_timeseries.png)

**Where we stand:** all four scores are better than the baseline. Curtailment MAE: January
20.4 → 13.5, June 72.5 → 20.3 (−72 %; it was 14.0 before A8). Price MAE: January 22.2 → 20.2, June 18.7 → 14.8.
Two days are still worse than the baseline: 6 January (extreme wind on a regional public
holiday, price +51 EUR/MWh) and 26 June (a 250 EUR/MWh scarcity spike).

### Rules followed in every step

- No data of the test week was used. All measured 2025 series leave out **all of September**.
  Yearly totals are taken from **2024**, because the 2025 totals include the test week.
- Nothing was fitted to the observed training series. Every number has a physical reason and
  a source, or is marked as our assumption.
- The scored quantities are unchanged (`scripts/backcast/compute_metrics.py`).

---

## B1 Wind availability

**Why.** BACKCAST.md names wind as a known weak spot. We compared the model's 2025 wind with
measured German output from Energy-Charts (`public_power`, hourly, Jan to Dec without
September):

| | Model capacity factor | Measured | Correlation (hourly) |
|---|---|---|---|
| Onshore | 0.183 | 0.181 | 0.95 |
| Offshore | 0.476 | 0.310 | 0.76 |

![Model against measured wind](figures/wind_cf_model_vs_measured.png)

- **Onshore:** right on average but too peaky. When the model says 85 %, the real fleet
  delivered about 58 %.
- **Offshore:** too high almost everywhere. Many hours sit at the model's ceiling (the flat
  wake factor of 0.885).
- **Offshore placement:** the model had 4.9 of its 9.5 GW at Baltic nodes. In reality the
  North Sea has 7.4 GW and the Baltic 1.8 GW (Deutsche WindGuard, end of 2024).

**What we changed** (`reallocate_offshore()` and `map_wind_availability()` in
[calibration.py](calibration.py), fitted by [fit_wind.py](fit_wind.py)):

1. **Offshore placement.** The Baltic gets 1.8 GW; no new farm went online there in 2025.
   The rest goes to the North Sea nodes. Within each sea, the model's split between nodes
   stays as it was.
2. **Quantile mapping.** The hourly German fleet capacity factor is mapped, quantile by
   quantile, onto the measured distribution. Every generator of a carrier is scaled by the
   same factor in a given hour, so the spatial pattern of the weather is kept.
3. **Curtailment added back.** Measured output is after curtailment. Without this step, the
   grid run would lose exactly the curtailment it is supposed to produce. We raise the
   measured series by the 2024 shares curtailed for congestion (BNetzA/SMARD: offshore
   4.56 TWh of 30.3 TWh = 15 %, onshore 3.38 of 114 TWh = 3 %).

| Fit result | Mean CF before | Mean CF after | Target | Hourly MAE before | Hourly MAE after |
|---|---|---|---|---|---|
| Onshore | 0.183 | 0.187 | 0.187 | 0.037 | 0.025 |
| Offshore | 0.475 | 0.368 | 0.366 | 0.149 | 0.121 |

Moving offshore capacity to the North Sea alone raised its correlation from 0.76 to 0.81.

![Mapping curves](figures/wind_cf_mapping.png)

**Result.**

- **June:** curtailment MAE 73.3 → 46.6.
- **January:** worse, 19.4 → 31.6. The available wind per day now matches reality (checked
  day by day). Before, the model got close to the January curtailment only because offshore
  wind was far too high.
- **Price:** correlation in January rose from 0.83 to 0.91, but the price level went up,
  because there is less wind.

We kept the change, because the input is now right. The January gap became visible and is
handled in B4 and B5.

**Files:**
- `data/backcast/measured_wind_de_2025_without_september.csv`
- `data/backcast/wind_cf_mapping.csv`
- After a new fit, rerun with `--forcerun solve_week`, because Snakemake does not track the
  CSV.

---

## B2 Small rooftop PV is out of reach of the TSOs

**Why.** In the June week, more than half of the model's curtailment was solar, in tall
weekend peaks.

![Curtailment by technology after B1](figures/curtailment_by_tech_after_B1.png)

In reality solar is a small part of grid-ordered curtailment (2024: 1.4 TWh solar against
7.9 TWh wind). About half of the German PV capacity is in rooftop systems below 100 kW
(Fraunhofer ISE, MaStR evaluation Feb 2024: below 10 kW 17 %, 10–20 kW about 11 %,
20–30 kW 8 %, 30–100 kW about 12 %). These systems are outside Redispatch 2.0, so the TSOs
cannot curtail them.

**What we changed** (`split_small_solar()`, **grid run only**):

- Each German solar generator is split into a controllable 50 % and a 50 % part for small
  rooftop systems.
- The small part gets a dispatch reward of −500 EUR/MWh, so it is curtailed only as a last
  resort.
- Both parts keep carrier `solar`. The score counts curtailment by carrier name, so a new
  carrier would silently drop out of the score.

**Bug found and fixed.**

- **What happened:** the first version lost half of the solar capacity. A pandas index
  mismatch gave the new generators a capacity of 0, and `drop_unused()` then removed them.
- **Warning sign:** the scores looked far too good (June MAE 18.8).
- **How it was found:** a test run with the split switched off showed German solar output
  falling from 126 to 65 GWh on 11 January.
- **Fix:** the function now asserts that the total solar capacity is unchanged.

**Result (correct version).** June curtailment MAE 63.2 → 57.7. January is about the same.

![Curtailment by technology after B2](figures/curtailment_by_tech_after_B2.png)

**Not changed:** the line limit `s_max_pu`. A seasonal line rating would push both weeks the
wrong way (see B4).

---

## B3 Cap on the net position of DE-LU

**Why.** We compared Germany's net export in the model with the measured cross-border trade
(Energy-Charts; allowed for the training weeks):

| | Market run, mean | Market run, max | Observed, mean | Observed, max |
|---|---|---|---|---|
| Jan week | 6.8 GW | 18.2 GW | 2.3 GW | 10.7 GW |
| Jun week | 2.7 GW | **35.4 GW** | 0.7 GW | 15.1 GW |

At midday in June the model exported up to 35 GW. That did two things:

1. The price never went negative: the surplus left the country.
2. The grid run could not carry those exports through the German grid, so the difference
   showed up as grid-caused curtailment.

**What we changed** (`limit_net_position()` in
[data/custom_extra_functionality.py](../data/custom_extra_functionality.py), both runs):

- The hourly net export of DE-LU over all AC and DC borders is bounded to **−16.2 …
  +18.0 GW**.
- These are the minimum and maximum of the measured net position in 2025 without September.
  We used the yearly extremes, not a percentile and not the training weeks.
- This is a stand-in for the daily flow-based limits (JAO max net positions).

**Result.**

| | Price MAE Jun | Curtailment MAE Jun | January |
|---|---|---|---|
| Before | 16.67 | 57.72 | – |
| After | **14.78** | **20.86** | unchanged; the cap hardly binds |

![Net export after the cap](figures/net_export_after_B3.png)
![Curtailment by technology after B3](figures/curtailment_by_tech_after_B3.png)

**Possible improvement:** use the daily max net positions from the JAO Publication Tool.
They are published before the auction, so they are allowed for the test week too.

---

## B4 Why January curtails too little (diagnosis only, model unchanged)

**Map of the grid run** on the windy days 6 to 8 January against 23 to 24 June:

![Congestion map](figures/congestion_map_jan_jun.png)

In January the model curtails almost only right at the coast. The north-south corridor
through central Germany is only 30–60 % loaded. In reality the January curtailment comes
mostly from this bottleneck: wind in the north, high demand in the south.

**Sensitivity test** (not adopted): German lines in the grid run at 50 % of their rating
instead of 70 %.

| | Jan model | Jan observed | Jan MAE | Jun model | Jun observed | Jun MAE |
|---|---|---|---|---|---|---|
| Lines at 70 % (current) | 128 GWh | 322 | 27.4 | 245 | 230 | 20.9 |
| Lines at 50 % (test) | 322 GWh | 322 | 13.1 | 532 | 230 | 43.1 |

![Line limit sensitivity](figures/sensitivity_line_limit.png)

**Conclusion.** A uniform line limit fits one week and ruins the other, so the missing factor
must be seasonal. A seasonal line factor would just be tuning to the two weeks, and the
physics points the other way: cold air lets lines carry more in winter. The best physical
candidate is heat-driven CHP in winter, which becomes B5.

**Idea rejected on the way:** we considered letting the grid run ramp lignite below Person
A's must-run floor, because TSOs redispatch conventional plants before renewables. A's
reasons for the floor are negative balancing reserve and heat supply. Both are physical and
stay binding in redispatch, so we dropped the idea.

---

## B1b Offshore wind at its grid connection points (done by Person A)

PyPSA-Eur attached North Sea wind near Kiel and Hamburg (4.2 GW) and none in the Emsland,
where BorWin1/2 and DolWin1-3 land. `connect_offshore_at_landing_points()` replaces the
offshore generators of each sea by one generator per landing bus:

| Landing point | GW |
|---|---|
| Emsland (Diele, Dörpen West) | 3.8 |
| Emden Ost / Jade | 2.1 |
| Büttel | 2.1 |
| Lubmin | 1.5 |
| Bentwisch | 0.05 |

The source is the TenneT and 50Hertz project lists. The totals per sea and the capacity
factor mapping of B1 are unchanged.

**Review by B:** OK. Each landing bus gets the capacity-weighted profile of its sea, so the
weather differences within a sea are lost. That matters little compared with the location
error it fixes.

**Result** (before B5): curtailment MAE Jan 27.37 → 26.45, Jun 21.15 → 23.60. The price is
unchanged, because the market run is one zone.

---

## B5 Seasonal, heat-driven gas CHP must-run

**Why.** Gas CHP plants must run when the cities need district heat, regardless of the power
price. In winter that is much more than in summer. Person A's must-run had a flat 1.5 GW for
gas all year, spread evenly over all gas plants.

**Method** ([fit_chp.py](fit_chp.py)):

1. **Temperature.** Daily German mean temperature 2025, weighted by population, from the
   ERA5 weather the model already uses. January averaged 2.2 °C, June 18.8 °C. The weather of
   the test week is already in the model, so this is allowed.
2. **Heat demand index.** Heating degree days below 15 °C, plus a constant for hot water
   (20 % of the yearly district heat).
3. **Gas CHP output.** 54 TWh per year (2023, BMWK KWKG evaluation / AGEB), about 6.2 GW on
   average. **Assumption:** half is industry and runs flat; half is district heating and
   follows the heat demand index.
4. **Must-run.** 65 % of that output. In the periods the Bundesnetzagentur analysed, plants
   with rigid output fed in 63–66 % of CHP power (Bericht über die Mindesterzeugung 2019).
5. **Location.** Gas plants flagged CHP in the plant database, capacity per model bus. Only
   their distribution is used, because the database marks far too much capacity as CHP.
   Within a bus, the must-run goes to the CCGT generators first.

| | January week | June week | Year min | Year max | Before (A3) |
|---|---|---|---|---|---|
| Gas CHP must-run | 6.0 GW | 2.4 GW | 2.4 GW | 7.6 GW | 1.5 GW flat |

![CHP must-run](figures/chp_must_run.png)

**Code changes.**

- `chp_must_run()` in [calibration.py](calibration.py), applied in both runs, because heat
  demand is physical.
- Person A's `MUST_RUN_DE_GW` now holds only lignite (4 GW); the gas part was replaced.
- Capacity limits cut off only 1 % of the must-run (4,305 of 4,349 MW on 6 January).

**Result.**

| | Price MAE Jan | Price MAE Jun | Curtailment MAE Jan | Curtailment MAE Jun |
|---|---|---|---|---|
| Before (after A4) | 27.51 | 14.66 | 27.37 | 21.15 |
| After B5 | **26.36** | 14.97 | **23.16** | **20.66** |
| After B5, together with B1b (current `main`) | 26.36 | 14.97 | **21.47** | 23.15 |

- **January curtailment:** 130 → 160 GWh; 172 GWh together with B1b (observed 322).
- **January price bias:** +19.2 → +16.9 EUR/MWh.
- **June:** about the same.

**Files:**
- `data/backcast/chp_must_run_de_2025.csv`
- `data/backcast/chp_gas_bus_share.csv`

---

## B6 Experiment: the grid run keeps the market's cross-border trade (not adopted)

**Why.** After B5, January still curtails half of the observed value. The standard grid run
re-optimises everything, including exports. Real redispatch starts from the market result:
the TSOs re-dispatch German plants, and the exchange with each neighbour stays as the market
cleared it.

**Method** ([person_b/exp_fixed_trade.py](person_b/exp_fixed_trade.py); the workflow is not
changed):

- The grid run is rebuilt exactly as in `solve_week.py`.
- One constraint is added per neighbour country and hour: the net exchange of DE-LU with that
  country equals the market run.
- The exact equality was infeasible. The market run is a German copper plate, so some of its
  exchanges cannot be delivered through the real grid. The constraint is therefore soft:
  deviations cost 1000 EUR/MWh, which stands for cross-border redispatch.

**Result** (GWh per week; daily MAE here includes the lead-in Sunday, so it differs slightly
from the official score):

| | Jan total | Jun total | Tue 7 Jan | Mon 6 Jan | Mon 23 Jun |
|---|---|---|---|---|---|
| Observed | 322 | 230 | 103 | 76 | 61 |
| Grid run as now | 172 | 345 | 25 | 67 | 126 |
| Grid run, market trade fixed | 503 | 1,176 | 104 | 226 | 265 |

![Fixed-trade experiment](figures/experiment_fixed_trade.png)

**Conclusion.**

- Fixing the trade overshoots almost everywhere: June gets 5 times too much curtailment.
  Only 7 and 8 January happen to fit.
- The cause is the market run: as a copper plate with only the border lines limited, it
  trades volumes the German grid cannot carry. In reality, flow-based market coupling limits
  the trade beforehand to what the grid can carry.
- "Keep the market trade" therefore only makes sense once the market trade itself is
  realistic, that is, with border limits from flow-based market coupling (JAO, published
  before the auction and allowed for the test week).
- Not adopted.

**Re-run on the current model (after B7 JAO limits and B8 Nordic links).** Same experiment;
the grid run now also keeps the Nordic HVDC schedule, as `solve_week.py` does since B8.

| GWh per week | Jan total | Jun total | Mon 6 Jan | Wed 8 Jan |
|---|---|---|---|---|
| Observed | 322 | 230 | 76 | 88 |
| Grid run as now (B8c) | 403 | 260 | 130 | 127 |
| Grid run, market trade fixed | 782 | 720 | 266 | 181 |

Still 2× too much in January and 3× in June, even with the flow-based JAO limits in the
market. The market run treats Germany as one copper plate, and those limits only cap the net position and the
border exchanges. The internal German grid cannot deliver all of that trade. Fixing it therefore adds congestion,
the opposite of what January (already too high) needs. Still not adopted. *Redispatch from
the market schedule* fixes even more than the trade (all dispatch outside Germany), so it can
only raise curtailment further.

---

## B7 Hourly Core flow-based limits from JAO

**Why.** B6 showed that the market's cross-border trade is unrealistic. The market run is a
German copper plate, limited only by the border lines and B3's yearly cap. In reality, Core
flow-based market coupling limits the trade every hour to what the grids can carry. In
January the model exported 6.8 GW on average, against 2.3 GW observed.

**Data** (JAO Publication Tool, Core):

- Only limits that are published **before** the auction were downloaded, which BACKCAST.md
  allows for every week, including the test week:
  - `maxNetPos`: minimum and maximum net position of DE-LU within Core;
  - `maxExchanges`: the maximum bilateral exchange (maxBex) per border.
- Auction results (net positions, flows) were **not** downloaded for any week.
- Coverage: the two training weeks and the test week, each with its lead-in days, so
  648 hours. The interface allows 2 days per request.
- Scripts: [person_b/fetch_jao.py](person_b/fetch_jao.py) downloads the data,
  [person_b/build_jao_limits.py](person_b/build_jao_limits.py) builds
  `data/backcast/jao_core_limits_2025.csv`.

| Mean of the hourly limits, GW | Jan week | Jun week | Sep week |
|---|---|---|---|
| Max export of DE-LU within Core | 14.2 | 13.1 | 12.6 |
| Max import of DE-LU within Core | 17.8 | 15.2 | 14.5 |
| maxBex DE→NL | 2.6 | 3.1 | 2.1 |
| maxBex DE→PL | 2.9 | 2.8 | 2.6 |
| maxBex DE→FR | 7.4 | 7.7 | 5.8 |

(The table averages each month's downloaded days, which are the week plus its lead-in days.)

**What we changed** (`limit_core_trade()` in
[data/custom_extra_functionality.py](../data/custom_extra_functionality.py), both runs):

- Every hour, the sum of DE-LU's exchanges with the Core neighbours (AT, BE, CZ, FR, NL, PL)
  stays within the published net position range.
- The exchange with each Core neighbour stays within its maxBex in both directions.
- Denmark and Switzerland are not in Core. They keep the line limits, and B3's yearly cap
  still bounds the total.
- Hours without JAO data fall back to B3's yearly cap only.
- The log confirms 216 of 216 hours constrained in all four solves.

**Result.**

| | Price MAE Jan | Price MAE Jun | Curtailment MAE Jan | Curtailment MAE Jun |
|---|---|---|---|---|
| Before (B5) | 26.36 | 14.97 | 21.47 | 23.15 |
| After B7 | **24.58** | 15.58 | **19.27** | **21.96** |
| After B7, together with A5 (current `main`) | **23.23** | 16.24 | **19.27** | **22.04** |

- January curtailment: 172 → 190 GWh.
- January price bias: +16.9 → +14.2 EUR/MWh.
- Three of the four scores improve. January curtailment is now better than the baseline for
  the first time.
- Together with A's unit commitment (A5), the June price gets worse (14.67 → 16.24, bias
  −9 EUR/MWh). The Core limits keep the midday surplus in Germany. This is handed to A in
  TASKS.md.

**B6 repeated with the realistic market trade:** it still overshoots (Jan 437, Jun 838 GWh;
observed 322 and 230). The market exchanges are now plausible in total, but the copper-plate
market still places them in a way the German grid cannot deliver. B6 stays rejected.

---

## B8 Norway and Sweden (task 2.1)

**Why.** Two days were still worse than the baseline: 6 and 7 January, the windiest days.
Against measured generation (Energy-Charts), the model ran lignite at 8.5 GW where reality
ran 4.7 GW, and lignite set a German price of about 90 EUR/MWh instead of 5–40. The model
price was held up by the neighbours. Against their observed day-ahead prices (allowed for
the training weeks):

![Neighbour prices](figures/neighbour_prices_jan67.png)

On 6–7 January the north-western neighbours were 30–65 EUR/MWh too expensive. Denmark was
wrong all week (model 158, observed 82). The model leaves out Norway and Sweden
(BACKCAST.md, "Known limits"), whose hydropower flows into Denmark, Germany, the Netherlands
and Poland.

**What we changed** (`add_nordic_markets()` in [calibration.py](calibration.py), both runs):

- **Interconnectors.** Seven HVDC links with their nominal capacities. Each lands at the
  nearest model bus.

  | Link | Connects | GW |
  |---|---|---|
  | NordLink | DE–NO2 | 1.4 |
  | Baltic Cable | DE–SE4 | 0.6 |
  | Skagerrak | DK1–NO2 | 1.7 |
  | Konti-Skan | DK1–SE3 | 0.7 |
  | Øresund | DK2–SE4 | 1.3 |
  | NorNed | NL–NO2 | 0.7 |
  | SwePol | PL–SE4 | 0.6 |

- **Nordic markets.** NO2, SE3 and SE4 are price takers: each buys or sells any amount at a
  given price.
- **Price (B8c).** The previous month's mean day-ahead price of the zone for each hour of the
  day (Energy-Charts). It is known before every auction of the week, so it is allowed for the
  test week too: January uses December 2024, June uses May 2025, and the test week uses
  August 2025. Files: `data/backcast/nordic_prices_previous_month_by_hour.csv`, plus the flat
  version.
- **Left out:** GB, IT and ES. Their prices follow their own wind and solar hour by hour, and
  a flat price would represent them badly.

**B8b: the grid run keeps the HVDC schedule.**

- **Problem.** With B8 alone, January curtailment collapsed (MAE 19.3 → 40.0). The grid run
  used NordLink and Baltic Cable to relieve the north-south bottleneck, the same redispatch
  freedom as in B6.
- **Reality.** Market-coupled HVDC links run exactly on their market schedule.
- **Change.** The grid run now gets the solved market run as input:
  - `rules/backcast.smk` adds an input `market` for the grid variant;
  - `scripts/backcast/solve_week.py` calls `calibrate_grid_from_market(n, market)`;
  - that function fixes these links to their market flow, hour by hour.

**B8c: the price by hour of day.** With a flat price, the June evening was 30–47 EUR/MWh too
low: the flat Nordic supply at 64 EUR/MWh undercut the evening peak. Nordic hydro prices its
water against the coupled continental market, with an evening premium. The previous month's
profile by hour of day captures this without any information from the target week.

**Result.**

| | Price MAE Jan | Price MAE Jun | Curtailment MAE Jan | Curtailment MAE Jun |
|---|---|---|---|---|
| B7 | 23.23 | 16.24 | 19.27 | 22.04 |
| B8 (flat price) | 22.05 | 20.39 | 40.02 | 17.97 |
| B8 + B8b | 22.05 | 20.39 | 17.22 | 15.46 |
| B8 + B8b + B8c (current `main`) | **21.13** | **16.68** | **15.19** | **14.02** |

- **Denmark** now matches (model 82, observed 82). Load shedding in western Denmark is gone.
- **6 January** improves (price error 62 → 51) but is still worse than the baseline.
- **7 January curtailment** now fits (94 against 103 GWh).

**Test week checked.** `backcast_test` runs. The JAO limits and the Nordic links are active,
and the file has 168 hours and no gaps. The model's test week is windy (wind 40–44 GW on the
first days, mean 28.5 GW), so its price is low (mean 39.5 EUR/MWh). That conclusion comes
from the model's inputs only; no observed data of the test week was looked at.

---

## B9 Experiment: weather-dependent line rating (not adopted)

**Why.** January curtails too much (403 against 322 GWh), mostly on 8 January. At the peak
(8 Jan, 11 UTC) the grid run curtails 15.3 GW: 7.7 of the 7.8 GW offshore wind available
that hour, 5.6 GW onshore and 2 GW solar, all behind three full lines from Emsland towards the
Ruhr (72–81, 78–9, 71–78). Behind these lines conventional plants already run at their
minimum (about 1.2 GW of biomass and gas CHP must-run), so there is nothing left to ramp down.
In reality TSOs run many northern lines with weather-dependent ratings
(Freileitungsmonitoring, VDE-AR-N 4210-5): wind cools the conductor, and the line carries more.

**Method** ([fit_dlr.py](fit_dlr.py); hook `weather_dependent_line_rating()` in
`calibration.py`, switched off):

- Heat balance of IEEE 738 (atlite `line_rating`, same conductor as PyPSA-Eur's
  `build_line_rating`) for the 170 lines inside Germany, on the model's own 2025 weather; the
  weakest weather cell along a line counts.
- Wind scaled from 100 m to 40 m conductor height with the cutout's shear exponent.
- Factor = current in this hour's weather / current at the static rating conditions of
  EN 50182 (35 °C, 0.6 m/s across the line, 900 W/m² sun), clipped to [1, 1.3]: at most the
  ~30 % that BMWi and 50Hertz report for strong wind in northern Germany. Cap fixed before any
  run.

![Line rating factor](figures/line_rating_factor.png)

**Result.**

- The factor sits at its cap in 92 % of hours, in north and south alike. The static rating is
  a worst case that almost never happens, so the change acts like a flat +30 % on every line
  (0.7 → 0.91).
- Curtailment drops to half of observed in both weeks. The price does not change, because the
  market run has no German lines.

| | curtailment Jan | curtailment Jun | Jan total, GWh | Jun total, GWh |
|---|---|---|---|---|
| Observed | | | 322 | 230 |
| B8c (current `main`) | 15.19 | 14.02* | 403 | 259 |
| B9 weather-dependent rating | 21.56 | 17.28 | 171 | 109 |

\* Re-solving B8c unchanged gives 14.18 for June (260 GWh). The solver (COPT, interior
point) picks between equally cheap solutions, so differences of about 0.2 GWh per day are
noise.

**Conclusion.** Not adopted. On a 100-node grid the static `s_max_pu` of 0.7 stands in for
more than the n-1 margin. It also covers loop flows and the detail lost by merging lines.
Raising the rating on top counts the same headroom twice. Lowering the cap until January
fits (e.g. 1.1) would be tuning to the training weeks.

**What this means for the other ideas on January.**

- *Grid run keeps the market trade* (B6) and *redispatch from the market schedule* add
  constraints to the grid run. They can only keep curtailment the same or raise it; B6 raised
  January 3× and June 5×. Wrong direction while January is already too high.
- *Mindestfaktor* (Redispatch 2.0: renewables are curtailed only after conventional plants) cannot help
  either: behind the congested lines only must-run plants are left.
- *Flow-based market coupling* with PTDFs is rated "don't try" by the organisers (TASKS.md
  3.2). B7 already takes the published flow-based results (net position, maxBex).

---

## B10 Experiment: seasonal nuclear availability of the neighbours (not adopted)

**Why.** Nuclear had no unavailability in the model (A2 covers fossil plants only): all
65.7 GW of French nuclear was available every hour, and France was 30 EUR/MWh too cheap in June.

**Method** ([fit_nuclear.py](fit_nuclear.py); hook `nuclear_availability()` in
`calibration.py`, switched off). Availability per month = high percentile of the hourly
nuclear output of **2024** (Energy-Charts `public_power`; no 2025 outcomes) / capacity in
operation through 2024 (FR 61.4, BE 3.9, CH 3.0, CZ 4.0 GW). FR: 0.84 in January, 0.66–0.67 in
June, 0.68–0.70 in September. First try: 95th percentile. Second try: maximum. We chose the
maximum *after* seeing the first result: output can never exceed availability, so the maximum is the tighter bound.

| | price Jan | price Jun | curtailment Jan | curtailment Jun |
|---|---|---|---|---|
| B8c (current `main`) | 21.13 | 16.68 | 15.17 | 14.26 |
| B10, 95th percentile | 23.55 | 16.17 | 17.64 | 28.58 |
| B10, maximum | 23.50 | 15.67 | 17.59 | 27.99 |

**Conclusion.** Not adopted. France now overshoots (June 80 against 62 EUR/MWh), German nights
in June sit flat at 98 EUR/MWh, and the dearer neighbours draw more German export at midday,
which the grid cannot carry: June curtailment doubles. Only the June price improves.

---

## B11 Hard coal: only what the market really offers

**Why.** Model availability after A2 against the highest hourly output measured (Energy-Charts
`public_power`, Germany):

| GW | Model after A2 | Highest hourly output 2024 | Highest hourly output 2025 by month |
|---|---|---|---|
| Lignite | 13.0 | 17.1 | 9.8–13.7 (fits) |
| Hard coal | **12.2** | **10.0** (99th percentile 8.1) | 3.0–8.5 |
| Gas | 30.9 | 17.3 | 6.2–17.6 |

- **Hard coal.** In January 2025 prices reached 165 EUR/MWh, far above coal's cost, yet hard
  coal never produced more than 7.3 GW. Part of the 15.3 GW installed sits in grid reserve or
  the capacity reserve, outside the day-ahead market.
- **Gas is left alone.** The public-power data leave out industrial plants that supply their own factories, which are
  mostly gas, so they cannot be compared with the model's 35.5 GW.

**Change** (`coal_market_fleet()` in `calibration.py`, both runs). German hard coal is capped at
10.0 GW available, the 2024 maximum: known before every week of 2025 and above the 2025
maximum of 8.5 GW, so on the cautious side. This maximum already includes outages, so it
replaces A2's 20 % for German coal. Cap fixed before the run.

**Result.**

| | price Jan | price Jun | curtailment Jan | curtailment Jun |
|---|---|---|---|---|
| B8c | 21.13 | 16.68 | 15.17 | 14.26* |
| B11 | **20.91** | **16.65** | **15.01** | **14.02*** |

\* Solver noise about 0.2 GWh per day.

- A small gain, but no score gets worse.
- **Test week:** mean price 39.5 EUR/MWh as before, curtailment 264 instead of 266 GWh. It is a
  windy week, so coal rarely sets the price.
- **Together with A8** (Person A's seasonal French nuclear, pushed at the same time): A8 alone
  20.28 / 14.76 / 13.61 / 19.97, A8 + B11 20.20 / 14.75 / 13.53 / 20.28 (price Jan, price Jun,
  curtailment Jan, curtailment Jun). B11 still helps a little; the June curtailment change is
  near solver noise.
- The test week was re-solved with A8 + B11 and the submission file regenerated.

---

## Open points

1. **6 January** is still worse than the baseline: price +51 EUR/MWh, curtailment 130
   against 76 GWh. It was an extreme wind day and a public holiday in Bavaria,
   Baden-Württemberg and Saxony-Anhalt. In reality lignite was turned down further than in the
   model.
2. **January curtailment is now a bit too high in total** (403 against 322 GWh), mainly on
   6 and 8 January. It was too low before B8b, so the north-south corridor now congests,
   perhaps slightly too much.
3. **June evening price** is still about 30 EUR/MWh too low at 18–19 UTC. France is 30 EUR/MWh
   too cheap in June (model 29, observed 62), perhaps because of nuclear outages in the late
   June heat. Announced unavailability (REMIT) would be the allowed source.
4. **GB, IT and ES** are still missing. They would need an hourly price model, not a flat
   price.
5. **26 June scarcity spike** (250 EUR/MWh) is out of reach for this model.

## Reproducing

```bash
pixi run python workshop/fit_wind.py      # B1: needs data/backcast/measured_wind_de_2025_without_september.csv
pixi run python workshop/fit_chp.py       # B5: needs the 2025 cutout under /data/europe/...
pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml
pixi run python workshop/plot_status.py   # status figures
```

The analysis scripts behind the diagnostic figures are in [person_b/](person_b/):

- wind comparison;
- curtailment by technology;
- net export (takes the folder with the Energy-Charts JSON downloads as its argument);
- congestion map;
- line limit sensitivity.

They read the solved networks in `results/de-backcast-2025/backcast/weeks/`.

## Sources

- Energy-Charts API (Fraunhofer ISE), `public_power` for DE, 2024 and 2025 without September, CC BY 4.0: https://api.energy-charts.info/
- Bundesnetzagentur / SMARD, Netzengpassmanagement 2024: https://www.smard.de/page/home/topic-article/444/216636/volumen-und-kosten-gesunken
- Deutsche WindGuard, Status des Offshore-Windenergieausbaus, Jahr 2024: https://www.windguard.de/jahr-2024.html
- Fraunhofer ISE, Photovoltaik- und Batteriespeicherzubau in Deutschland in Zahlen (Feb 2024): https://www.ise.fraunhofer.de/content/dam/ise/de/documents/publications/studies/2024-02-photovoltaik-und-batteriespeicherzubau-in-deutschland.pdf
- BMWK, Evaluierung KWKG (gas CHP 54 TWh in 2023): https://www.bundeswirtschaftsministerium.de/Redaktion/DE/Downloads/J-L/kwkg-evaluierung.pdf
- AG Energiebilanzen, Auswertungstabellen (CHP 103 TWh in 2023): https://ag-energiebilanzen.de/wp-content/uploads/2023/11/awt_2023_d.pdf
- Bundesnetzagentur, Bericht über die Mindesterzeugung 2019 and 2021: https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/Versorgungssicherheit/Erzeugungskapazitaeten/Mindesterzeugung/start.html
- Energy-Charts API (Fraunhofer ISE), `public_power` for DE, FR, BE, CH, CZ 2024 and `installed_power` (B10, B11), CC BY 4.0: https://api.energy-charts.info/
- BMWi, Technologieübersicht: Das deutsche Höchstspannungsnetz (B9): https://www.bundeswirtschaftsministerium.de/Redaktion/DE/Publikationen/Energie/technologieuebersicht.pdf
- 50Hertz, Witterungsabhängiger Freileitungsbetrieb (B9): https://www.50hertz.com/xspProxy/api/staticfiles/50hertz-client/dokumente/netz/witterungsabhaengiger%20freileitungsbetrieb%20wafb/50hertz_faltblatt_wafb_web.pdf
