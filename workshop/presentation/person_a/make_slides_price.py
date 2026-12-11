# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Presentation of Person A (u11, price): what was changed for the day-ahead price,
why, what it did, and the automatic calibration experiment (A6). Speaker notes
on every slide.

    pixi run python workshop/presentation/person_a/make_slides_price.py
    soffice --headless --convert-to pdf --outdir workshop/presentation/person_a \
        workshop/presentation/person_a/preis_person_a.pptx
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
WS = HERE.parents[1]
FIG = WS / "figures"
REP = WS / "report/figures"
CAL = WS / "calib_search/figures"
OUT = HERE / "preis_person_a.pptx"
sys.path.insert(0, str(WS / "report"))
sys.path.insert(0, str(WS / "plotstyle"))
import make_figures as mf  # noqa: E402
import studystyle as st  # noqa: E402

INK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x66, 0x66, 0x66)
BLUE = RGBColor(0x00, 0x72, 0xB2)
FONT = "Arial"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# --- helpers (same look as the group presentation) ---------------------------------------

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
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2),
                             Inches(pw), Inches(ph))


def table(slide, x, y, w, rows, col_w=None, size=14, bold_rows=()):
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
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.name = FONT
                    r.font.size = Pt(size)
                    r.font.bold = i == 0 or i in bold_rows
    return tbl


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


# --- price-only figures ------------------------------------------------------------------

def price_waterfall() -> Path:
    """Waterfall of price_mae only, A steps and B steps, both weeks."""
    st.use()
    df = mf.steps()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.0))
    mf.waterfall(axes[0], df["pj"], "Preisfehler price_mae, Januar, EUR/MWh")
    mf.waterfall(axes[1], df["pn"], "Preisfehler price_mae, Juni, EUR/MWh")
    st.legend_squares(axes[1], [(mf.BLUE, "besser"), (mf.RED, "schlechter")],
                      loc="upper right", ncol=2)
    fig.text(0.01, -0.04, "A = meine Schritte (Preis), B = Schritte von Person B "
             "(Abregelung, wirken aber auch auf den Preis).", fontsize=7.5, color="#aaaaaa")
    out = HERE / "preis_wasserfall.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def scores():
    df = mf.steps()
    return df.iloc[0], df.iloc[-1]


start, now = scores()
mean0, mean1 = (start.pj + start.pn) / 2, (now.pj + now.pn) / 2
WATERFALL = price_waterfall()

# --- 1 title -----------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
text(s, 0.8, 2.3, 11.5, 1.2, ["Der Strompreis im Backcast 2025"], size=40, bold_first=True)
text(s, 0.8, 3.4, 11.5, 1.0, ["Was ich am Modell geändert habe, warum, und was es gebracht hat"],
     size=22, color=GREY)
text(s, 0.8, 4.6, 11.5, 0.8, ["Person A (u11): Day-ahead-Preis DE-LU, Score price_mae"],
     size=18, color=BLUE)
notes(s, "Ich war in unserer Zweiergruppe für den Preis zuständig, Person B für die Abregelung. "
      "Ich zeige meine fünf Modelländerungen A1 bis A5 und ein Experiment mit automatischer "
      "Kalibrierung (A6). Alles liegt im Repo: Code in workshop/calibration.py, Protokoll in "
      "workshop/TASKS.md, das Experiment in workshop/calib_search/.")

# --- 2 task ------------------------------------------------------------------------------
s = slide_with_title("Die Aufgabe: den Day-ahead-Preis treffen",
                     "Score price_mae = mittlerer absoluter Fehler des Stundenpreises, EUR/MWh")
text(s, 0.6, 1.7, 6.2, 5.2, [
    "Modell: Deutschland mit 100 Knoten, 9 Nachbarländer",
    "Preis = Grenzpreis im Marktlauf",
    "  DE-LU ist eine Preiszone ohne interne Netzengpässe, wie an der Börse",
    "Training: 6.–12. Januar und 23.–29. Juni 2025",
    "Test: 15.–21. September, bewerten nur die Organisatoren",
    "Regel: jede Änderung braucht einen Grund, der für jede Woche 2025 gilt",
    "  nicht an die beobachteten Preise anpassen",
], size=18, bullet=True)
table(s, 7.2, 2.0, 5.6, [
    ["price_mae", "Start", "Jetzt"],
    ["Januar", f"{start.pj:.1f}", f"{now.pj:.1f}"],
    ["Juni", f"{start.pn:.1f}", f"{now.pn:.1f}"],
    ["Mittel", f"{mean0:.1f}", f"{mean1:.1f}"],
], col_w=[2.2, 1.7, 1.7], size=18, bold_rows=(3,))
text(s, 7.2, 4.0, 5.6, 1.5, [f"{100 * (mean1 / mean0 - 1):+.0f} % im Mittel beider Wochen, "
                             "Stand main nach A1–A5 und B1–B8"], size=14, color=GREY)
notes(s, "Wichtig: Der Preis kommt aus dem Marktlauf. Dort ist ganz Deutschland mit Luxemburg "
      "eine Kupferplatte, genau wie die echte Börse. Interne Netzengpässe beeinflussen den "
      "Day-ahead-Preis also nicht, die gehen über die Abregelung in den Score von Person B ein. "
      "Bewertet wird am Ende die Testwoche im September, deren Daten wir nicht sehen. Deshalb "
      "die Regel: Jede Änderung muss physikalisch oder aus einer Quelle begründet sein. Wer an "
      "die zwei Trainingswochen fittet, wird in der Testwoche meist schlechter. Die Zahlen "
      "rechts sind der aktuelle Stand des gemeinsamen Modells, also inklusive der Schritte von "
      "Person B, die auch auf den Preis wirken.")

# --- 3 baseline problem ------------------------------------------------------------------
s = slide_with_title("Ausgangslage: Der Preis war zu flach",
                     "Alle Stunden der Woche, nach Preis sortiert")
image(s, REP / "3_preisdauerlinie.png", 0.4, 1.5, 12.5, 4.3)
text(s, 0.6, 5.9, 12.2, 1.4, [
    "Start (grau): Januar 30 bis 107, Juni 0 bis 96. Beobachtet (schwarz): 5 bis 165 und −33 bis 247",
    "Es fehlten Abendspitzen, negative Preise und tiefe Preise an windigen Tagen",
], size=16, bullet=True)
notes(s, "Die Preisdauerlinie sortiert die 168 Stunden einer Woche vom teuersten zum billigsten "
      "Preis. Je flacher die Linie, desto weniger schwankt der Preis. Das Startmodell, grau, war "
      "in beiden Wochen viel zu flach: keine Spitzen, nie negativ. Der Grund: Im Startmodell "
      "sind alle Kraftwerke immer verfügbar, haben keine Mindestlast und keine Anfahrkosten, "
      "und Wind und Solar bieten zu null. So setzt fast immer dasselbe Kraftwerk den Preis. "
      "Blau ist der heutige Stand: Er streut breiter, im Juni gibt es eine erste negative Stunde.")

# --- 4 steps overview --------------------------------------------------------------------
s = slide_with_title("Meine fünf Änderungen", "Alle in workshop/calibration.py, je mit Quelle")
table(s, 0.5, 1.6, 12.3, [
    ["Schritt", "Was", "Warum / Quelle"],
    ["A1 Brennstoffpreise", "Gas monatlich (TTF-Frontmonat), Steinkohle 15,6, Braunkohle 3,1 EUR/MWh",
     "Braunkohle war teurer als Steinkohle; EWI Merit-Order-Tool 2025"],
    ["A2 Verfügbarkeit", "Thermische Kraftwerke 13–20 % nicht verfügbar, Biomasse Kapazitätsfaktor 0,45",
     "EWI (Ausfälle, Revisionen); Energy-Charts 2024"],
    ["A3 Must-run", "4 GW Braunkohle laufen immer, Biomasse speist flach ein",
     "BNetzA-Bericht Mindesterzeugung 2021"],
    ["A4 Negative Gebote", "Wind und PV bieten nach EEG-Vergütung: −150 / −100 / −20 / 0 EUR/MWh",
     "FfE 2024, § 51 EEG, § 5 EEV"],
    ["A5 Anfahrkosten", "Mindestlast, Mindestlaufzeit, Anfahrkosten für Kohle und Gas (linear)",
     "PyPSA-Eur data/unit_commitment.csv"],
], col_w=[2.4, 5.4, 4.5], size=13)
notes(s, "Die Reihenfolge folgt den Schwierigkeitsstufen der Organisatoren: erst die mittleren "
      "Hebel, Anfahrkosten als schweren Hebel zuletzt. Alle Zahlen stammen aus Quellen, die vor "
      "der Auktion bekannt sind, und gelten für jede Woche 2025. Für die Testwoche wurde nichts "
      "aus dem September verwendet. Beim Gaspreis nehme ich den Frontmonat, der jeweils vor "
      "Monatsbeginn feststeht.")

# --- 5 A1 merit order --------------------------------------------------------------------
s = slide_with_title("A1: Die Merit-Order stimmt jetzt",
                     "Mittlere Grenzkosten deutscher Kraftwerke mit CO2-Preis 74 EUR/t")
image(s, REP / "2_grenzkosten.png", 0.4, 1.5, 12.5, 4.2)
text(s, 0.6, 5.9, 12.2, 1.4, [
    "Start: Braunkohle (107) teurer als Steinkohle (89). Jetzt: Braunkohle 94, Steinkohle 109",
    "Gas folgt dem Monatspreis: im Januar teurer, im Juni billiger",
], size=16, bullet=True)
notes(s, "Die Kostendaten von PyPSA-Eur setzen Braunkohle mit 7,9 EUR/MWh thermisch fast gleich "
      "teuer an wie Steinkohle. Braunkohle wird aber nicht gehandelt, sie kommt direkt aus dem "
      "Tagebau, die Kosten liegen bei etwa 3 EUR/MWh. Weil Braunkohlekraftwerke einen "
      "schlechteren Wirkungsgrad haben und mehr CO2 ausstoßen, lag Braunkohle am Start in der "
      "Merit-Order hinter Steinkohle. Das ist in der Realität umgekehrt. Nach A1 läuft "
      "Braunkohle wie in Wirklichkeit als Grundlast. Für den Score hat A1 allein wenig gebracht "
      "(Januar −0,5, Juni −1,0), aber jede weitere Änderung baut auf der richtigen Reihenfolge auf.")

# --- 6 A4 negative bids ------------------------------------------------------------------
s = slide_with_title("A4: Wind und PV bieten nach ihrer EEG-Vergütung",
                     "Warum der Preis unter null fallen kann")
table(s, 0.6, 1.7, 7.4, [
    ["Anlagengruppe", "Anteil", "Gebot"],
    ["PV mit fester Einspeisevergütung", "~60 GW", "−150"],
    ["PV mit Marktprämie, ohne Kürzung", "~14 GW", "−100"],
    ["Wind mit Marktprämie, ohne Kürzung", "65 %", "−20"],
    ["Neue Anlagen (§ 51) und ohne EEG", "Rest", "≈ 0"],
], col_w=[4.4, 1.5, 1.5], size=15)
text(s, 8.4, 1.7, 4.5, 5.0, [
    "Wirkung: im Juni die erste negative Stunde (−20, beobachtet −24)",
    "Score nur −0,1, weil der Überschuss fast nie die Gruppe mit Gebot 0 aufbraucht",
    "Mehr negative Gebote als die Quellen zeigen wäre Fitten: bewusst nicht gemacht",
], size=16, bullet=True)
notes(s, "Im Startmodell bieten Wind und Solar zu null. Dann kann der Preis nie negativ werden, "
      "obwohl der Juni 32 negative Stunden hatte. In Wirklichkeit hängt das Gebot an der "
      "Förderung: Wer eine feste Einspeisevergütung bekommt, produziert bei jedem Preis, die "
      "Übertragungsnetzbetreiber verkaufen diesen Strom seit Februar 2025 mit Preisgrenzen "
      "zwischen −200 und −100. Wer eine Marktprämie bekommt, produziert, bis der Preis unter "
      "minus Prämie fällt. Neue Anlagen bekommen bei negativen Preisen nichts mehr und bieten "
      "etwa null. Die Anteile stammen von FfE, Stand Dezember 2024. Der Effekt auf den Score war "
      "klein: Das Modell regelt im Juni zwar 490 GWh ab, aber fast immer reicht dafür die Gruppe, "
      "die zu null bietet. Ich habe das bewusst nicht nachgeschärft, weil es sonst eine Anpassung "
      "an den beobachteten Preis wäre.")

# --- 7 A5 start-up -----------------------------------------------------------------------
s = slide_with_title("A3 und A5: Kraftwerke sind nicht beliebig flexibel",
                     "Mittlerer Preis nach Tageszeit, Start gegen jetzt")
image(s, REP / "4_tagesprofil.png", 0.4, 1.5, 12.5, 4.2)
text(s, 0.6, 5.9, 12.2, 1.4, [
    "Januar: Morgen- und Abendspitze an den richtigen Stunden. Juni: Mittag tiefer, Abend höher",
    "A5 allein: Januar −2,3, Juni −0,3 EUR/MWh",
], size=16, bullet=True)
notes(s, "Must-run (A3): Ein Teil der Braunkohle und die Gas-KWK laufen immer, wegen Regelenergie "
      "und Wärme. Person B hat den KWK-Teil später durch einen jahreszeitlichen Must-run ersetzt "
      "(B5). Anfahrkosten (A5): Ein Kraftwerk, das abends gebraucht wird, fährt nicht für zwei "
      "Stunden hoch und wieder herunter, sondern bleibt nachts mit Mindestlast am Netz. Das macht "
      "die Nacht billiger und die Spitze teurer. Linearisiert heißt: Jeder Kraftwerkspark im "
      "Modell kann zu einem beliebigen Anteil online sein, das bleibt ein lineares Problem und ist "
      "schnell lösbar. Wichtig: Must-run und Anfahrkosten haben sich zuerst gegenseitig "
      "ausgehebelt, mit Anfahrkosten bedeutet p_min_pu nur noch Mindestlast eines laufenden "
      "Blocks. Ich habe den Must-run deshalb als festen Block abgetrennt. Im Netzlauf ist A5 aus, "
      "weil der Solve dort achtmal so lange dauert und der Preis nur aus dem Marktlauf kommt.")

# --- 8 waterfall -------------------------------------------------------------------------
s = slide_with_title("Welcher Schritt hat den Preis wie verändert",
                     "Jeder Balken: Änderung von price_mae durch einen Schritt, aufeinander aufbauend")
image(s, WATERFALL, 0.3, 1.5, 12.7, 4.6)
text(s, 0.6, 6.15, 12.2, 1.2, [
    "B1 (realistischer Wind) macht den Januar erst um 4,2 schlechter: Das Startmodell lag nur zufällig richtig",
    "Danach holen B5, A5, B7 und B8 den Januar unter den Startwert",
], size=15, bullet=True)
notes(s, "Diese Grafik ist der Kern. Grau ist der Startwert, blau ganz rechts der heutige. "
      "Dazwischen jeder Schritt, blau besser, rot schlechter. Im Januar sieht man einen großen "
      "roten Balken bei B1: Person B hat den viel zu starken Offshore-Wind korrigiert. Vorher "
      "hatte das Modell an den windigen Tagen zu viel Wind und dadurch zufällig ungefähr den "
      "richtigen, tiefen Preis. Zwei Fehler haben sich aufgehoben. Nach der Korrektur stieg der "
      "Fehler, und die eigentliche Arbeit war, den Januar mit richtigen Gründen wieder "
      "herunterzubringen: wärmegeführte KWK (B5), Anfahrkosten (A5), echte Handelsgrenzen aus "
      "JAO (B7) und Norwegen und Schweden als Märkte (B8). Im Juni haben Brennstoffpreise, "
      "Must-run und die Exportgrenze (B3) am meisten gebracht. B7 hat den Juni etwas "
      "verschlechtert: Mit realistischen Exportgrenzen bleibt der Mittagsüberschuss im Land.")

# --- 9 remaining error -------------------------------------------------------------------
s = slide_with_title("Wo der Preisfehler heute noch steckt",
                     "Modell minus beobachtet: grau Start, blau jetzt")
image(s, FIG / "price_gap.png", 0.3, 1.45, 12.7, 4.9)
text(s, 0.6, 6.4, 12.2, 1.0, [
    "Januar-Nächte zu teuer; Juni-Abende zu billig (Spitzen bis 247 fehlen); Juni im Mittel 10 zu tief",
], size=15, bullet=True)
notes(s, "Links der Fehler Stunde für Stunde, in der Mitte nach Tageszeit gemittelt, rechts der "
      "Score. Über null ist das Modell zu teuer. Im Januar sind vor allem die Nächte zu teuer. "
      "Im Juni sind die Abende zu billig, das Modell hat keine Knappheit, die Spitzen bis 247 "
      "EUR/MWh erklären würde. Kandidaten dafür: fehlende Batterien und Speicher, Nachfrage, die "
      "auf den Preis reagiert, oder zu billige Nachbarn am Abend. Das ist der offene Punkt.")

# --- 10 optimisation 1: setup and cross-validation ---------------------------------------
s = slide_with_title("A6: Automatisch kalibrieren mit Kreuzvalidierung",
                     "optuna, nevergrad und scipy drehen vier Parameter in ihren Quellen-Spannen "
                     "(Stand vor B8)")
image(s, CAL / "2_kreuzvalidierung.png", 0.3, 1.5, 8.4, 3.6)
text(s, 8.9, 1.55, 4.2, 5.6, [
    "Fitten = Parameter so drehen, dass der Score in den Trainingswochen sinkt",
    "Gefahr: das Modell lernt die Woche auswendig statt die Physik",
    "Test: auf einer Woche fitten, auf der anderen prüfen",
    "Januar-Fit von optuna und scipy: Juni wird doppelt so schlecht (+16,7 / +15,6)",
], size=15, bullet=True)
table(s, 0.5, 5.35, 8.2, [
    ["Parameter", "heute", "Spanne"],
    ["Braunkohle-Must-run", "4 GW", "2–6 GW"],
    ["Faktor Nichtverfügbarkeit / Anfahrkosten", "1,0 / 1,0", "0,7–1,3 / 0,5–2,0"],
    ["Gebot Wind mit Marktprämie", "−20", "−40 bis −5"],
], col_w=[4.2, 1.6, 2.4], size=12)
notes(s, "Was heißt Fitten? Ein Optimierer probiert Parameterwerte aus, rechnet jedes Mal den "
      "Marktlauf, gut eine Minute, und sucht die Werte mit dem kleinsten price_mae. Das klingt "
      "nach der Lösung, ist aber gefährlich: Mit genug Parametern findet ein Optimierer immer "
      "Werte, die zwei Wochen gut treffen, auch wenn sie physikalisch falsch sind. Dann ist das "
      "Modell an die Trainingswochen angepasst und wird in der Testwoche schlechter. Deshalb "
      "Kreuzvalidierung: Jede Bibliothek fittet nur auf einer Woche, und wir prüfen das Ergebnis "
      "auf der anderen, die der Optimierer nie gesehen hat. Blau ist die Trainingswoche, orange "
      "die geprüfte Woche. Links: Auf dem Januar gefittet, verbessern optuna und scipy den "
      "Januar um 1,5 bis 1,7, machen den Juni aber um über 15 EUR/MWh schlechter. Das ist "
      "Überanpassung, sichtbar gemacht. Nur nevergrad überträgt in beide Richtungen, allerdings "
      "vor allem, weil es vorsichtig sucht. Die Parameter durften nur innerhalb der Spannen "
      "unserer Quellen variieren. Das Experiment lief auf dem Stand vor B8.")

# --- 11 optimisation 2: which parameters carry, result -----------------------------------
s = slide_with_title("A6: Was trägt, und was ich übernehme",
                     "Bester Fit auf beiden Wochen gegen den einen robusten Parameter "
                     "(Stand vor B8, Ausgangswert damals 19,7)")
image(s, CAL / "4_fit_beide_wochen.png", 0.3, 1.5, 8.4, 3.3)
image(s, CAL / "3_parameter.png", 0.3, 4.85, 8.4, 2.4)
text(s, 8.9, 1.55, 4.2, 5.7, [
    "Braunkohle-Must-run: Januar will 5 GW, Juni 2 GW, hängt also von der Jahreszeit ab",
    "  ein fester gefitteter Wert ist ein Kompromiss zweier Wochen",
    "Anfahrkosten: in allen 6 Suchen höher (×1,3–1,9)",
    "optuna-Fit: 18,5 statt 19,7, nutzt aber die jahreszeitlichen Hebel. Nicht übernommen",
    "Nur Anfahrkosten ×1,9: 19,1, trägt in beiden Wochen. Übernahme erst mit Quelle",
    "Bibliotheken: optuna am schnellsten, nevergrad am vorsichtigsten, scipy am langsamsten",
], size=14, bullet=True)
notes(s, "Oben: Auf beiden Wochen zusammen erreicht optuna 18,5 statt 19,7, nevergrad landet "
      "unabhängig davon beim selben Punkt. Unten sieht man, welche Werte die Suchen gewählt haben. "
      "Beim Braunkohle-Must-run zeigen Januar und Juni in entgegengesetzte Richtungen: Der Januar "
      "will mehr, der Juni weniger. Das heißt, der Parameter ist in Wirklichkeit jahreszeitabhängig, "
      "etwa über Wärmebedarf und Regelenergie. Ein fester gefitteter Wert ist nur ein Kompromiss "
      "zweier Wochen, im September vermutlich falsch. Deshalb übernehme ich den optuna-Fit nicht. "
      "Das einzige Signal, das überall gleich ist: höhere Anfahrkosten. Nur diesen einen "
      "Parameter auf ×1,9 zu setzen bringt die Hälfte des Gewinns (19,1) und verbessert beide "
      "Wochen. Der Effekt wächst gleichmäßig mit dem Faktor, ist also kein Zufallstreffer. Aber: "
      "Auch ×1,9 ist gefittet, solange ich keine Quelle habe, die doppelt so hohe Anfahrkosten "
      "stützt, etwa mit Brennstoff und Verschleiß. Erst dann kommt es ins Modell. Fazit zu den "
      "Werkzeugen: Bei teuren Modellläufen ist optuna das effizienteste, aber nur zusammen mit "
      "Kreuzvalidierung sinnvoll. Das eigentliche Ergebnis ist nicht ein Parametersatz, sondern "
      "die Information, welche Parameter sich überhaupt zum Kalibrieren eignen.")

# --- 12 conclusion -----------------------------------------------------------------------
s = slide_with_title("Fazit")
text(s, 0.6, 1.5, 12.2, 5.6, [
    f"price_mae im Mittel {mean0:.1f} → {mean1:.1f} EUR/MWh, beide Wochen besser als am Start",
    "Der Preis hat jetzt Form: Morgen- und Abendspitzen, breitere Streuung, erste negative Stunde",
    "Jede Änderung hat eine Quelle und gilt für jede Woche 2025; nichts an die Trainingswochen gefittet",
    "Lehre aus A6: Automatisches Fitten findet schnell bessere Trainingswerte, die oft nicht übertragen",
    "  Kreuzvalidierung zeigt, welche Parameter robust sind (Anfahrkosten) und welche nicht (Must-run)",
    "Offen: Juni-Abende zu billig, Januar-Nächte zu teuer, Quelle für höhere Anfahrkosten",
], size=19, bullet=True)
notes(s, "Kurz zusammengefasst: Der Preisfehler ist im Mittel um etwa acht Prozent gesunken, und "
      "beide Wochen liegen jetzt unter dem Startwert. Der größere Gewinn ist die Form des Preises. "
      "Er reagiert jetzt auf Tageszeit, Wind und Sonne wie der echte Markt, auch wenn die "
      "Ausschläge noch zu klein sind. Das Experiment mit den Optimierern war lehrreich: Es ist "
      "leicht, die Trainingswochen besser zu treffen, aber schwer, das auf andere Wochen zu "
      "übertragen. Ohne Kreuzvalidierung hätten wir einen Fit übernommen, der den Juni verdoppelt.")

prs.save(OUT)
print(OUT)
