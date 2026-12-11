# Backcast Deutschland 2025: was wir geändert haben und was es gebracht hat

Gruppe: Person A (Preis, u11) und Person B (Abregelung, u12). Stand: `main` nach B7, alle
Zahlen aus einem Lauf auf diesem Stand.

> **Hinweis:** Die Grafiken wurden später auf den Stand nach B8 neu erzeugt (Norwegen und
> Schweden als Märkte). Seitdem: `price_mae` Januar 21,1, Juni 16,7; Abregelung Januar 15,2,
> Juni 14,2. Die Zahlen im Text gehören zum Stand nach B7. Der aktuelle Verlauf steht in
> `workshop/TASKS.md`. Die Grafiken erzeugt
`pixi run python workshop/report/make_figures.py`.

## Kurzfassung

| Score (kleiner ist besser) | Start | Jetzt | Änderung |
|---|---|---|---|
| `price_mae` Januar, EUR/MWh | 22,2 | 23,2 | +1,0 |
| `price_mae` Juni, EUR/MWh | 18,7 | **16,2** | **−13 %** |
| `curtailment_daily_mae_gwh` Januar | 20,4 | **19,3** | **−6 %** |
| `curtailment_daily_mae_gwh` Juni | 72,5 | **22,5** | **−69 %** |
| Mittel Preis | 20,5 | 19,7 | −4 % |
| Mittel Abregelung | 46,5 | 20,9 | **−55 %** |

- **Bei der Abregelung haben wir viel erreicht.** Der Fehler halbiert sich. Im Juni regelt das
  Modell 376 statt 736 GWh ab, beobachtet waren 230 GWh.
- **Beim Preis ist der Fortschritt klein.** Das hat einen Grund: Das Startmodell lag im Januar
  zufällig richtig, weil zwei Fehler sich aufhoben (viel zu viel Offshore-Wind und eine
  falsche Merit-Order). Die korrigierten Daten machen den Januar zunächst schlechter. Erst
  die späteren Schritte holen das wieder auf (Grafik 1).
- Die Form des Preises ist realistischer als am Start: Er streut breiter, hat Morgen- und
  Abendspitzen und eine erste negative Stunde (Grafiken 3 und 4).
- Alle Änderungen haben Quellen und gelten für jede Woche von 2025. Nichts ist an die
  beobachteten Preise oder Abregelungen der Trainingswochen gefittet.

## 1. Was wir geändert haben

Jeder Schritt baut auf dem vorigen auf. Code: `workshop/calibration.py` und
`data/custom_extra_functionality.py`. Details und Quellen: `workshop/TASKS.md` und
`workshop/PERSON_B.md`.

| Schritt | Was | Warum, Quelle |
|---|---|---|
| A1 | Brennstoffpreise: Gas monatlich (TTF-Frontmonat), Steinkohle 15,6, Braunkohle 3,1 EUR/MWh | Die Kostendaten hatten Braunkohle teurer als Steinkohle (EWI Merit-Order-Tool 2025) |
| B1 | Wind: Offshore-Leistung in die Nordsee verschoben, Kapazitätsfaktor auf gemessene Werte 2025 abgebildet (ohne September) | Offshore war 1,5-mal zu hoch (WindGuard, Energy-Charts) |
| A2 | Nichtverfügbarkeit thermischer Kraftwerke (13–20 %), Biomasse mit Kapazitätsfaktor 0,45 | EWI, Energy-Charts 2024 |
| A3 | Must-run: 4 GW Braunkohle, Biomasse flach | BNetzA-Bericht Mindesterzeugung |
| B2 | Kleine Dach-PV kann vom ÜNB nicht abgeregelt werden (nur Netzlauf) | Fraunhofer ISE, MaStR |
| B3 | Netto-Export DE-LU auf −16,2 bis +18,0 GW begrenzt | Messwerte 2025 ohne September |
| A4 | Negative Gebote nach EEG-Vergütung: Festvergütung −150, Marktprämie −100 / −20, Rest 0 | FfE 2024, § 51 EEG, § 5 EEV |
| B1b | Offshore speist an den echten Netzanschlusspunkten ein (Emsland, Büttel, Lubmin) | TenneT, 50Hertz |
| B5 | Gas-KWK-Must-run folgt dem Wärmebedarf (Winter etwa 6 GW, Sommer 2,4 GW) | BMWK KWKG-Evaluierung, ERA5 |
| A5 | Lineare Anfahrkosten und Mindestlast für Kohle- und Gaskraftwerke (nur Marktlauf) | PyPSA-Eur `data/unit_commitment.csv` |
| B7 | Stündliche Handelsgrenzen der flussbasierten Marktkopplung (Core-Netto-Position, maxBex) | JAO, vor der Auktion veröffentlicht |

## 2. Welcher Schritt hat was bewirkt

![Scores Schritt für Schritt](figures/1_scores_schritte.png)

*Grafik 1. Grau: Startwert. Jeder Balken ist die Änderung durch einen Schritt: blau besser,
rot schlechter. Blau ganz rechts: der heutige Wert.*

- **Juni-Abregelung (unten rechts):** Drei Schritte tragen fast die ganze Verbesserung von
  72,5 auf 22,5:
  - B1 Wind (−26,7);
  - B2 Dach-PV (−5,4);
  - vor allem B3 Exportgrenze (−36,9). Ohne die Grenze exportierte das Modell mittags bis zu
    35 GW (beobachtet höchstens 15 GW). Diese Exporte kann das Netz nicht tragen, und die
    Folge war viel zu viel Abregelung.
- **Januar-Preis (oben links):** B1 macht den Preis um 4,2 schlechter, weil der zu hohe
  Offshore-Wind den Januar vorher künstlich billig machte. Danach holen B5 (−1,2), A5 (−2,3)
  und B7 (−0,8) das schrittweise wieder auf.
- **Juni-Preis (oben rechts):** Vier Schritte verbessern ihn:
  - A1 Brennstoffpreise (−1,0);
  - A3 Must-run (−1,3, mit A3b −2,0);
  - B3 Exportgrenze (−1,9);
  - A5 Anfahrkosten (−0,3).

  B7 macht ihn zuletzt um 1,6 schlechter, weil der Mittagsüberschuss jetzt in Deutschland
  bleibt (siehe Abschnitt 5).
- **Zielkonflikte sind sichtbar:** Must-run (A3) verbessert den Preis, erhöht aber die
  Abregelung im Juni (+7,2 und +10,8). Mehr Kraftwerke, die laufen müssen, blockieren
  Netzkapazität im Norden.

## 3. Der Preis

### Die Merit-Order stimmt jetzt

![Grenzkosten](figures/2_grenzkosten.png)

*Grafik 2. Mittlere Grenzkosten der deutschen Kraftwerke, gewichtet nach Leistung, mit
CO2-Preis 74 EUR/t.*

- Am Start war Braunkohle (107) teurer als Steinkohle (89). Dadurch lief Braunkohle kaum,
  was der Realität widerspricht.
- Mit A1 kehrt sich die Reihenfolge um: Braunkohle 94, Steinkohle 109.
- Gas folgt jetzt dem Monatspreis: im Januar teurer (131 statt 117), im Juni billiger
  (111 statt 117).

### Der Preis streut jetzt breiter

![Preisdauerlinie](figures/3_preisdauerlinie.png)

*Grafik 3. Alle Stunden der Woche, nach Preis sortiert.*

| | Spanne Januar | Spanne Juni |
|---|---|---|
| Start | 30 bis 107 | 0 bis 96 |
| Jetzt | 50 bis 128 | −20 bis 138 |
| Beobachtet | 5 bis 165 | −33 bis 247 |

- **Juni:** Die blaue Linie folgt der schwarzen über fast die ganze Woche. Zum ersten Mal
  geht der Preis unter null.
- **Januar:** Das obere Ende passt jetzt besser. Das untere Ende fehlt, siehe nächster
  Abschnitt.

### Tagesprofil: Spitzen ja, aber nicht hoch genug

![Tagesprofil](figures/4_tagesprofil.png)

*Grafik 4. Mittlerer Preis je Stunde des Tages.*

- **Januar:** Das Startmodell war fast flach (82–103). Jetzt hat das Modell eine Morgen- und
  eine Abendspitze an den richtigen Stunden (8 Uhr, 18 Uhr), wie beobachtet. Die Nächte sind
  aber um etwa 25–30 EUR/MWh zu teuer.
- **Juni:** Der Mittag passt besser als am Start, durch die negativen Gebote (A4) und die
  Anfahrkosten (A5). Die Abendspitze fehlt weiterhin: um 21 Uhr 93 statt 134.

### Wo der Preisfehler heute steckt

![Preisabweichung](../figures/price_gap.png)

*Grafik 5. Modell minus beobachtet: grau Start, blau jetzt. Über null ist das Modell zu
teuer.*

- **6. und 7. Januar:** Das Modell ist 50–80 EUR/MWh zu teuer. Das ist der größte
  Einzelfehler. An diesen sehr windigen Tagen lag der beobachtete Preis bei 5–40.
  - Im Modell übernimmt Deutschland den Gaspreis der Nachbarn, statt sich abzukoppeln.
  - Mit B7 (echte Handelsgrenzen) ist der Bias im Januar von +17 auf +14 gesunken. Die Lücke
    bleibt aber.
- **Juni-Abende:** 20–35 EUR/MWh zu billig.

## 4. Die Abregelung

![Abregelung](figures/5_abregelung.png)

*Grafik 6. Vom ÜNB angeordnete Abregelung pro Tag: schwarz beobachtet, grau Start, blau
jetzt.*

- **Juni:** Das Startmodell regelte an jedem Tag 2- bis 20-mal zu viel ab, in hohen
  Mittagsspitzen der Solarenergie. Jetzt liegt das Modell an den meisten Tagen nahe an der
  Beobachtung. Montag und Samstag sind noch zu hoch.
- **Januar:** Die Tage ohne Abregelung (9., 10., 12.) trifft das Modell. An den windigen
  Tagen fehlt aber Menge, besonders am 7. Januar (34 statt 103 GWh). B's Diagnose dazu: Der
  Nord-Süd-Korridor ist im Modell nur zu 30–60 % ausgelastet, das Modell bringt Windstrom zu
  leicht nach Süden.

Die zugehörigen Grafiken von Person B:

| Grafik | Was sie zeigt |
|---|---|
| ![Wind](../figures/wind_cf_model_vs_measured.png) | B1: Offshore-Wind im Modell gegen gemessen. Das Modell lag systematisch zu hoch (0,48 statt 0,31) |
| ![Abregelung nach Technologie](../figures/curtailment_by_tech_current.png) | Abregelung nach Technologie, heute. Im Juni ist es vor allem Offshore-Wind, nicht mehr Solar |
| ![Engpässe](../figures/congestion_map_jan_jun.png) | B4: Wo das Netz im Modell voll ist. Im Januar fast nur an der Küste |

## 5. Was wir bewusst nicht übernommen haben

Drei Änderungen hätten die Trainingswochen besser getroffen. Wir haben sie trotzdem
verworfen, weil sie nur an diese zwei Wochen angepasst wären:

- **Leitungen auf 50 % statt 70 %** (`../figures/sensitivity_line_limit.png`): Der Januar
  wäre exakt getroffen (MAE 13,1), aber der Juni hätte sich verdoppelt. Eine Grenze, die
  nach Jahreszeit wechselt, wäre an die beiden Wochen angepasst. Außerdem spricht die Physik
  dagegen: Im Winter können Leitungen mehr tragen, nicht weniger.
- **Mehr Anlagen mit negativem Gebot** als die Quellen zeigen (A4): Das hätte mehr negative
  Stunden gebracht, aber nur durch Anpassen an den beobachteten Preis.
- **Grenzüberschreitenden Handel aus dem Marktlauf im Netzlauf festhalten** (B6,
  `../figures/experiment_fixed_trade.png`): Die Abregelung schießt weit über das Ziel
  hinaus (Januar 437, Juni 838 GWh). Verworfen.

## 6. Offene Punkte

1. **Januar-Preis an windigen Tagen:** Nicht geklärt ist, warum sich Deutschland im Modell
   nicht vom Gaspreis der Nachbarn abkoppelt. Ein erster Schritt: die Preise der Nachbarn am
   6. und 7. Januar prüfen. Für Trainingswochen ist das erlaubt.
2. **Juni:** Seit B7 ist der Juni-Preis im Mittel 9 EUR/MWh zu niedrig, und die Abendspitze
   fehlt. Mögliche Ursachen:
   - fehlende Speicher und Batterien;
   - Nachfrage, die auf den Preis reagiert;
   - zu billige Abende bei den Nachbarn.
3. **Januar-Abregelung:** Der Nord-Süd-Engpass wird im Modell zu selten erreicht.
4. **Testwoche:** Ob die Verbesserungen auch im September tragen, sehen erst die
   Organisatoren. Weil keine Änderung an die Trainingswochen gefittet ist, erwarten wir, dass
   sie übertragbar sind.
