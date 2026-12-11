# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Build the group presentation (PowerPoint) from the figures in workshop/figures.

    pixi run python workshop/presentation/make_slides.py
    soffice --headless --convert-to pdf --outdir workshop/presentation workshop/presentation/backcast_results.pptx
"""

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
BASE = HERE.parent / "backcast-baseline"
OUT = HERE / "backcast_results.pptx"

INK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x66, 0x66, 0x66)
BLUE = RGBColor(0x00, 0x72, 0xB2)
FONT = "Arial"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, lines, size=18, bold_first=False, color=INK, bullet=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        sub = line.startswith("  ")
        content = line.strip()
        run = p.add_run()
        run.text = (("– " if sub else "• ") if bullet and content else "") + content
        run.font.name = FONT
        run.font.size = Pt(size - 2 if sub else size)
        run.font.color.rgb = GREY if sub else color
        run.font.bold = bold_first and i == 0
        p.space_after = Pt(6)
        if sub:
            p.level = 1
    return box


def slide_with_title(title, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    text(s, 0.5, 0.3, 12.3, 0.8, [title], size=30, bold_first=True)
    if subtitle:
        text(s, 0.5, 0.95, 12.3, 0.5, [subtitle], size=16, color=GREY)
    return s


def image(slide, path, x, y, w, h):
    """Place an image inside the box (inches), keeping its aspect ratio, centred."""
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2),
                             Inches(pw), Inches(ph))


def table(slide, x, y, w, rows, col_w=None, size=14, highlight_last=False):
    nr, nc = len(rows), len(rows[0])
    shape = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(0.4 * nr))
    tbl = shape.table
    if col_w:
        for j, cw in enumerate(col_w):
            tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = str(val)
            cell.fill.background()
            para = cell.text_frame.paragraphs[0]
            for r in para.runs:
                r.font.name = FONT
                r.font.size = Pt(size)
                r.font.bold = i == 0 or (highlight_last and i == nr - 1)
                r.font.color.rgb = BLUE if (highlight_last and i == nr - 1 and j > 0) else INK
    return tbl


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


# 1 Title
s = prs.slides.add_slide(BLANK)
text(s, 0.8, 2.2, 11.7, 1.2, ["Backcasting the German power system of 2025"], size=40, bold_first=True)
text(s, 0.8, 4.0, 11.7, 1.0, ["Day-ahead price and TSO curtailment of wind and solar, calibrated in PyPSA-Eur"],
     size=22, color=GREY)
text(s, 0.8, 5.2, 11.7, 1.0, ["Group: L and F (u11: price, u12: curtailment)",
                              "PyPSA x AI workshop 2, December 2026"], size=16, color=GREY)
notes(s, "Two people, one score each. Everything shown is on the shared main branch; the full log "
         "is in workshop/TASKS.md and workshop/PERSON_B.md.")

# 2 Task and rules
s = slide_with_title("The task", "Reproduce two observed quantities of 2025 with a 100-node model of Germany")
text(s, 0.5, 1.6, 6.3, 5.5, [
    "Day-ahead price DE-LU, hourly",
    "  Score: price_mae (EUR/MWh) from the market run (Germany as one zone)",
    "Wind and solar curtailment ordered by the TSOs",
    "  Model: unused wind and solar in the grid run minus the market run",
    "  Score: curtailment_daily_mae_gwh (GWh per day)",
    "Tuning: 6–12 Jan and 23–29 Jun 2025",
    "Test: 15–21 Sep 2025, scored by the organisers",
], size=18, bullet=True)
text(s, 7.1, 1.6, 5.8, 5.5, [
    "Our rules for every change",
    "A physical reason that holds for any week of 2025",
    "A source for every number, or marked as our assumption",
    "No observed outcomes of the test week: measured series without September, yearly totals from 2024",
    "Nothing fitted to the observed training series",
    "One change at a time, scored and logged",
], size=17, bold_first=True, bullet=False)
notes(s, "The second column is important: we deliberately did not tune to the two training weeks, "
         "because the test week is scored separately.")

# 3 Baseline
s = slide_with_title("Where we started: the baseline",
                     "PyPSA-Eur defaults, 23 to 29 June 2025 (black observed, blue model)")
image(s, BASE / "2025-06-23" / "comparison.png", 0.4, 1.5, 7.6, 5.8)
text(s, 8.3, 1.6, 4.7, 5.6, [
    "Price too flat: no evening peaks, never negative (June: 32 negative hours)",
    "June curtailment 3× too high, in midday solar peaks; observed follows the wind",
    "Offshore wind 1.5× too high, onshore too peaky",
    "The model exported up to 35 GW at midday; observed at most 15 GW",
], size=17, bullet=True)
table(s, 8.3, 5.4, 4.6, [["Baseline", "Jan", "Jun"], ["price_mae", "22.2", "18.7"],
                          ["curtailment MAE", "20.4", "72.5"]], size=13)
notes(s, "The baseline scores poorly on purpose. Finding out why was the work.")

# 4 Results overview
s = slide_with_title("Result: scores step by step",
                     "Each step on top of the one before. A = price (u11), B = curtailment (u12). Lower is better.")
image(s, FIG / "status_scores.png", 0.3, 1.5, 12.7, 4.1)
table(s, 1.6, 5.75, 10.1, [
    ["", "price_mae Jan", "price_mae Jun", "curtailment Jan", "curtailment Jun"],
    ["Baseline", "22.2", "18.7", "20.4", "72.5"],
    ["Now (A1–A5, A8, B1–B8, B11)", "20.2", "14.8", "13.5", "20.3"],
], col_w=[2.9, 1.8, 1.8, 1.8, 1.8], size=14, highlight_last=True)
notes(s, "All four scores are better than the baseline. June curtailment improved by 72 % (81 % before A8), January "
         "curtailment by 34 %, June price by 21 %, January price by 9 %. The January curtailment dip after B1 "
         "was expected: the baseline matched January only because offshore wind was far too high.")

# 4b What the steps mean
s = slide_with_title("What the steps mean",
                     "A = Person A (u11, price), B = Person B (u12, curtailment). Order as in the score chart")
table(s, 0.4, 1.45, 6.1, [
    ["Step", "Person A: what it changes"],
    ["A1", "Fuel prices: monthly gas price; lignite cheaper than hard coal"],
    ["A2a", "Thermal plants 13–20 % unavailable (outages), all countries"],
    ["A2b", "German biomass at capacity factor 0.45"],
    ["A3a", "Must-run: 4 GW lignite, 1.5 GW gas CHP (gas later B5)"],
    ["A3b", "German biomass runs flat (biogas cannot stop)"],
    ["A4", "Negative bids of wind and solar (EEG), market run"],
    ["A5", "Unit commitment: minimum load, start-up costs, market run"],
    ["A8", "French nuclear availability by month (summer outages)"],
], col_w=[0.8, 5.3], size=11)
table(s, 6.8, 1.45, 6.1, [
    ["Step", "Person B: what it changes"],
    ["B1", "Wind output mapped to measured; offshore to the North Sea"],
    ["B2", "Small rooftop PV cannot be curtailed by the TSOs"],
    ["B3", "Net export of DE-LU capped at its 2025 range"],
    ["B1b", "Offshore wind fed in at its real grid connection (done by A)"],
    ["B5", "Gas CHP must run for heat, higher in winter"],
    ["B7", "Hourly trade limits published by JAO before the auction"],
    ["B8", "Norway and Sweden added behind their HVDC links"],
    ["B8b", "Grid run keeps the market schedule of these links"],
    ["B8c", "Nordic price by hour of day (previous month)"],
    ["B11", "German hard coal capped at 10 GW (2024 maximum)"],
], col_w=[0.8, 5.3], size=11)
text(s, 0.4, 6.35, 12.5, 0.9, [
    "Tried, not in the model: A6 automatic calibration, A7 and B4 diagnoses, B6 grid run keeps market trade, "
    "B9 weather-dependent line rating, B10 nuclear availability (A8 kept instead)",
], size=12, color=GREY)
notes(s, "Each step is added on top of all steps before it; the score chart shows the four scores after each step. "
         "Details and sources: workshop/TASKS.md (A) and workshop/PERSON_B.md (B).")

# 5 Current time series
s = slide_with_title("The model now against observed",
                     "Hourly price (top) and hourly curtailment (bottom) of both training weeks")
image(s, FIG / "status_timeseries.png", 0.3, 1.45, 12.7, 6.0)
notes(s, "June: price shape and curtailment pattern follow observed well; the evening peaks are still too "
         "low. January: 7 Jan curtailment now fits; 6 Jan (extreme wind, regional holiday) is still too "
         "expensive and curtails too much.")

# 6 Price steps (A)
s = slide_with_title("Price (A): merit order, availability, inflexibility")
table(s, 0.5, 1.4, 12.3, [
    ["Step", "What and why", "Source"],
    ["A1 fuel prices", "Monthly gas (TTF front month, known before the auction); lignite 3.1 instead of 7.9 "
                       "EUR/MWh_th, so lignite runs before hard coal", "EEX, EWI Merit-Order Tool 2025"],
    ["A2 availability", "Thermal plants 13–20 % unavailable; German biomass at capacity factor 0.45",
     "EWI Table 5, Energy-Charts 2024"],
    ["A3 must-run", "4 GW lignite floor (balancing reserve), biomass flat", "BNetzA Mindesterzeugung 2021"],
    ["A4 negative bids", "PV −150/−100, wind −20 EUR/MWh for plants paid at negative prices (market run)",
     "FfE 2024, § 51 EEG"],
    ["A5 unit commitment", "Linearised minimum load, up/down times and start-up costs of thermal plants (market run)",
     "PyPSA-Eur unit_commitment.csv"],
    ["A8 French nuclear", "Availability by month from 2024 output plus the availability gap (summer refuelling)",
     "Energy-Charts 2024, Argus"],
    ["B11 hard coal", "German hard coal capped at its 2024 maximum output, 10 instead of 12.2 GW; the rest "
                      "sits in grid or capacity reserve", "Energy-Charts 2024"],
], col_w=[2.2, 7.4, 2.7], size=13)
text(s, 0.5, 5.7, 12.3, 1.5, [
    "Effect: price correlation in June 0.90 → 0.93; together with B's trade limits and Nordic markets the "
    "January price error fell from 28.2 (after realistic wind) to 20.2, below the baseline's 22.2.",
], size=15, color=GREY)
notes(s, "Person A's steps. Details and per-step scores in workshop/TASKS.md.")

# 7 Wind (B1)
s = slide_with_title("Curtailment (B1): wind as it really blows",
                     "Hourly capacity factor 2025 (September left out): model against measured (Energy-Charts)")
image(s, FIG / "wind_cf_model_vs_measured.png", 0.3, 1.5, 8.2, 3.9)
text(s, 8.7, 1.6, 4.4, 5.6, [
    "Offshore 0.48 in the model, 0.31 measured",
    "Half of offshore sat in the Baltic; really 1.8 of 9.2 GW",
    "Fix: capacity to the North Sea, at the real landing points (B1b, by A)",
    "Fix: map hourly capacity factor quantile by quantile to measured output",
    "Measured is after curtailment: add back the 2024 curtailment shares (offshore 15 %, onshore 3 %), "
    "or the grid run loses what it should curtail",
], size=15, bullet=True)
image(s, FIG / "wind_cf_mapping.png", 0.3, 5.3, 4.6, 2.1)
text(s, 5.0, 5.5, 3.5, 1.8, ["Offshore CF 0.48 → 0.37", "Onshore hourly error −33 %"], size=15, color=BLUE)
notes(s, "This made January curtailment worse at first: the baseline matched January only because of too "
         "much offshore wind. We kept the change because the input is now right.")

# 8 Trade limits (B3, B7)
s = slide_with_title("Curtailment (B3, B7): realistic trade limits",
                     "Net export of DE-LU: market run (blue), grid run (grey), observed (black)")
image(s, FIG / "net_export_current.png", 0.3, 1.45, 7.9, 5.9)
text(s, 8.4, 1.6, 4.7, 5.6, [
    "Without limits the market exported 35 GW at midday in June",
    "  The surplus left the country: no negative prices",
    "  The grid could not carry it: too much curtailment",
    "B3: net position within its measured 2025 range (−16.2 … +18.0 GW)",
    "B7: hourly Core flow-based limits published by JAO before the auction: net position and maxBex per border",
    "  Allowed for the test week; no auction results used",
    "June curtailment MAE 57.7 → 22.0",
], size=15, bullet=True)
notes(s, "The single most effective change for curtailment. JAO data are pre-auction limits, explicitly allowed.")

# 9 Curtailment by technology
s = slide_with_title("Curtailment (B2, B5): who is curtailed",
                     "Grid-caused curtailment by technology, GWh per day; line = observed. Left: after B1, right: now")
image(s, FIG / "curtailment_by_tech_after_B1.png", 0.2, 1.5, 6.4, 3.4)
image(s, FIG / "curtailment_by_tech_current.png", 6.7, 1.5, 6.4, 3.4)
text(s, 0.5, 5.1, 6.1, 2.3, [
    "B2: half of German PV is in rooftop systems below 100 kW, outside Redispatch 2.0, so TSOs cannot curtail "
    "it (Fraunhofer ISE / MaStR); in the grid run it is curtailed only as a last resort",
], size=14, bullet=True)
text(s, 6.9, 5.1, 6.1, 2.3, [
    "B5: gas CHP must run for district heating: 6 GW in January, 2.4 GW in summer (next slide)",
    "Wind is now most of it, as in reality; solar only on sunny days with wind",
], size=14, bullet=True)
notes(s, "The by-technology chart clips per technology, so its totals are a bit above the scored ones.")

# 10 CHP
s = slide_with_title("Curtailment (B5): heat-driven CHP in winter",
                     "Must-run of German gas CHP from the 2025 temperatures of the model's own weather data")
image(s, FIG / "chp_must_run.png", 0.3, 1.45, 8.2, 5.9)
text(s, 8.7, 1.6, 4.4, 5.6, [
    "Gas CHP: 54 TWh per year (BMWK KWKG evaluation 2023)",
    "Half industry (flat), half district heating (heating degree days, population-weighted)",
    "65 % runs regardless of price (BNetzA Mindesterzeugung 2019: 63–66 %)",
    "Placed at the gas CHP sites of the plant database",
    "Replaces A3's flat 1.5 GW",
    "January curtailment MAE 27.4 → 23.2, January price error 27.5 → 26.4",
], size=15, bullet=True)
notes(s, "The 50/50 split between industry and district heating is our assumption.")

# 10b Nordic markets (B8)
s = slide_with_title("Both scores (B8): Norway and Sweden",
                     "On windy days the whole north-west was cheap; the model's neighbours were not")
image(s, FIG / "neighbour_prices_jan67.png", 0.3, 1.45, 8.0, 3.6)
text(s, 8.5, 1.5, 4.6, 5.8, [
    "6–7 Jan: lignite ran at 8.5 GW in the model, 4.7 GW in reality; the price stayed at 90 instead of 5–40",
    "Cause: Norway and Sweden are missing (BACKCAST.md); Denmark was 158 instead of 82 EUR/MWh",
    "7 HVDC links (NordLink, Skagerrak, NorNed, …, 6.9 GW) to price-taking NO2, SE3, SE4",
    "Price: previous month's mean by hour of day, known before the auction",
    "Grid run keeps the HVDC market schedule, as in reality",
], size=14, bullet=True)
table(s, 0.5, 5.3, 7.8, [
    ["", "price Jan", "price Jun", "curt. Jan", "curt. Jun"],
    ["before (B7)", "23.2", "16.2", "19.3", "22.0"],
    ["flat Nordic price", "22.1", "20.4", "40.0", "18.0"],
    ["+ HVDC schedule kept", "22.1", "20.4", "17.2", "15.5"],
    ["+ price by hour (B8c)", "21.1", "16.7", "15.2", "14.0"],
], col_w=[2.6, 1.3, 1.3, 1.3, 1.3], size=12, highlight_last=True)
notes(s, "Each sub-step has a physical reason: without the fixed schedule the grid run abused NordLink for "
         "redispatch; a flat price undercut the evening peaks that Nordic hydro also earns. Denmark now matches "
         "(82 against 82) and load shedding in western Denmark is gone. GB, IT, ES are left out because their "
         "prices follow their own wind and solar hour by hour.")

# 10b2 Hard coal (B11)
s = slide_with_title("Both scores (B11): hard coal in the market",
                     "Model availability checked against measured output: lignite fits, hard coal was 2 GW too high")
image(s, FIG / "coal_market_fleet.png", 0.3, 1.45, 8.0, 4.0)
text(s, 8.5, 1.5, 4.6, 5.8, [
    "15.3 GW installed, 12.2 GW offered in the model after A2's outages",
    "Even at 165 EUR/MWh (Jan 2025) hard coal never ran above 7.3 GW: part of the fleet is in grid or "
    "capacity reserve, outside the day-ahead market",
    "Cap: 10.0 GW, the highest hourly output of 2024, known before every week of 2025",
    "Gas not capped: measured data leave out industrial self-supply, so not comparable",
], size=14, bullet=True)
table(s, 0.5, 5.6, 7.8, [
    ["", "price Jan", "price Jun", "curt. Jan", "curt. Jun"],
    ["before (B8c)", "21.1", "16.7", "15.2", "14.3"],
    ["+ B11", "20.9", "16.6", "15.0", "14.0"],
    ["with A8 + B11 (handed in)", "20.2", "14.8", "13.5", "20.3"],
], col_w=[2.8, 1.25, 1.25, 1.25, 1.25], size=12, highlight_last=True)
notes(s, "A small gain, but all four scores improve and the reason holds for any week. On top of Person A's "
         "A8 (French nuclear by month) it still helps a little; June curtailment moves within solver noise "
         "(about 0.2 GWh per day). Script: workshop/person_b/plot_coal_market.py; change: coal_market_fleet() "
         "in workshop/calibration.py.")

# 11 What did not work
s = slide_with_title("What we tried and did not adopt")
image(s, FIG / "sensitivity_line_limit.png", 0.2, 1.3, 6.4, 3.0)
image(s, FIG / "experiment_fixed_trade.png", 6.7, 1.3, 6.4, 3.0)
text(s, 0.4, 4.4, 6.2, 3.0, [
    "Tighter German lines (50 % instead of 70 % of the rating, B4)",
    "  January fits exactly, June doubles; a seasonal line factor would be tuning",
    "Weather-dependent line rating (B9, the opposite direction)",
    "  Factor at its +30 % cap in 92 % of hours: curtailment halves (Jan 171, Jun 109 GWh)",
], size=13, bullet=True)
text(s, 6.9, 4.4, 6.2, 3.0, [
    "Grid run keeps the market's cross-border trade (B6, real redispatch)",
    "  Overshoots 2–3× (Jan 782, Jun 720 GWh against 322, 230), even with JAO limits",
    "Neighbours' nuclear by month from 2024 output (B10)",
    "  June price better, January price and June curtailment worse; A8 kept instead",
], size=13, bullet=True)
notes(s, "All documented with numbers in PERSON_B.md (B4, B6, B9, B10); A6 (automatic calibration) in TASKS.md. "
         "The line results bracket the model: tighter lines fit January but double June, looser lines halve both. "
         "Also caught on the way: a solar split that lost half the PV and looked too good (June MAE 18.8).")

# 10c Test week prediction (model only, no observed data of the test week)
s = slide_with_title("Our prediction for the test week, 15–21 September",
                     "Handed in: workshop/submission/2025-09-15.csv. Model lines only, the organisers score it")
image(s, FIG / "test_week_prediction.png", 0.3, 1.45, 8.0, 5.8)
text(s, 8.5, 1.5, 4.6, 2.6, [
    "Same model as for the training weeks (A1–A5, A8, B1–B8, B11), no extra tuning",
    "Only pre-auction inputs: JAO limits, Nordic prices of August, fuel and CO2 prices",
    "No observed test week data used",
], size=14, bullet=True)
table(s, 8.5, 3.45, 4.5, [
    ["UTC day", "price", "curt. GWh"],
    ["Mon 15", "36.5", "54.9"],
    ["Tue 16", "39.8", "59.4"],
    ["Wed 17", "68.5", "67.3"],
    ["Thu 18", "64.0", "44.3"],
    ["Fri 19", "70.0", "30.4"],
    ["Sat 20", "50.9", "1.0"],
    ["Sun 21", "47.8", "78.0"],
    ["Week", "54.0", "335"],
], col_w=[1.5, 1.4, 1.6], size=11, highlight_last=True)
notes(s, "Windy start and end of the week, so lower prices on Mon, Tue and Sun; curtailment highest Sun, Wed, Tue. "
         "29 hours at about 0 EUR/MWh at midday but none below zero: the negative bids of A4 set the price "
         "only when PV and wind are marginal in the whole zone. Evening peaks reach 160 EUR/MWh on Thu and Fri. "
         "With A8 (less French nuclear in September) the week mean rose from 39.5 to 54 EUR/MWh. Day sums are by UTC day; the hand-in file covers Sun 14 Sep 22:00 to Sun 21 Sep 21:00 UTC.")

# 12 Open points
s = slide_with_title("Open points and next steps")
text(s, 0.5, 1.4, 12.3, 5.8, [
    "January price still too high at night: +14 to +20 EUR/MWh from 23 to 5 h (local)",
    "Curtailment too high on windy days: Jan 394 against 322 GWh (6 Jan 110/73, 8 Jan 133/91)",
    "  Tried: weather-dependent line rating (B9) halves it; grid run keeps market trade (B6) doubles it",
    "June curtailment rose with A8 (365 against 230 GWh): a dearer France draws midday export",
    "  the German grid cannot carry; worst on 23 and 27 June",
    "June evening price still 28–36 EUR/MWh too low at 20–22 h; France itself now fits (58 against 62)",
    "GB, IT and ES still missing: they need an hourly price model, not a flat price",
    "Test week handed in with A1–A5, A8, B1–B8, B11 (slide 15)",
], size=18, bullet=True)
notes(s, "All data for the test week that we use (JAO limits, fuel prices, Nordic prices of August, 2024 "
         "availability profiles, temperatures) are pre-auction or weather inputs, so the submission follows the rules. "
         "A8 is a trade-off: June price 16.7 -> 14.8, June curtailment 14.0 -> 20.3; the group kept it.")

# 13 Reproduce
s = slide_with_title("Reproduce and read more")
text(s, 0.5, 1.4, 12.3, 5.8, [
    "Run: pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml",
    "Changes: workshop/calibration.py (A and B), data/custom_extra_functionality.py (trade limits)",
    "Fits: workshop/fit_wind.py, fit_chp.py, fit_dlr.py, fit_nuclear.py, workshop/person_b/ (JAO, diagnostics)",
    "Logs: workshop/TASKS.md (all steps, scores), workshop/PERSON_B.md (curtailment, with figures)",
    "Sources: Energy-Charts, BNetzA/SMARD, Deutsche WindGuard, Fraunhofer ISE, BMWK, AGEB, EWI, FfE, JAO",
], size=18, bullet=True)

prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
