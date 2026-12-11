# Automatische Kalibrierung mit Kreuzvalidierung: optuna, nevergrad, scipy

Experiment von Person A (Preis), 11. Dezember 2026, eine Stunde Rechenzeit.
**Nichts davon ist in `workshop/calibration.py` übernommen.** Erzeugt mit
`analyse.py`. Rohdaten: `results/*.csv`.

## Was getestet wurde

- **Score:** nur der Preis (`price_mae`), nur der Marktlauf. Die Testumgebung (`evaluate.py`)
  rechnet exakt wie `solve_week.py` und `compute_metrics.py` und trifft die offiziellen Werte
  genau (Januar 23,226, Juni 16,236).
- **Vier Parameter**, nur innerhalb der Spannen, die unsere Quellen zulassen:

  | Parameter | heute | Spanne |
  |---|---|---|
  | Braunkohle-Must-run | 4 GW | 2–6 GW |
  | Faktor auf die Nichtverfügbarkeit (EWI) | 1,0 | 0,7–1,3 |
  | Gebot Wind mit Marktprämie | −20 EUR/MWh | −40 bis −5 |
  | Faktor auf die Anfahrkosten (PyPSA-Eur) | 1,0 | 0,5–2,0 |

- **Drei Bibliotheken** in ihrer Standardeinstellung, jede startet bei der heutigen
  Kalibrierung:
  - optuna 5.1 (TPE, bayessch);
  - nevergrad 1.0 (NGOpt, wählt selbst eine Strategie);
  - scipy 1.18 (Nelder-Mead).
- **Kreuzvalidierung:** jede Bibliothek fittet auf einer Woche (8 Marktläufe) und wird auf der
  anderen geprüft, in beiden Richtungen. Danach folgt ein Fit auf beiden Wochen (10 Läufe je
  Bibliothek).
- **Kontrollläufe:** nur ein Parameter geändert.

## Ergebnis 1: Kreuzvalidierung

![Kreuzvalidierung](figures/2_kreuzvalidierung.png)

| Bibliothek | Jan gefittet: Jan / **Jun (geprüft)** | Jun gefittet: Jun / **Jan (geprüft)** | überträgt? |
|---|---|---|---|
| optuna (TPE) | −1,7 / **+16,7** | −1,7 / **−0,2** | nein (Jan → Jun) |
| scipy (Nelder-Mead) | −1,5 / **+15,6** | −1,8 / **−0,0** | nein (Jan → Jun) |
| nevergrad (NGOpt) | −0,9 / **−0,4** | −1,8 / **−0,7** | **ja, in beide Richtungen** |

Werte: Änderung von `price_mae` gegenüber heute, EUR/MWh, negativ ist besser.

- Alle drei Bibliotheken verbessern ihre Trainingswoche um 1 bis 2 EUR/MWh.
- Auf dem Januar gefittet, machen optuna und scipy den Juni **doppelt so schlecht** (32 statt
  16). Sie senken den Januar-Preis über mehr Braunkohle-Must-run (über 5 GW) und weniger
  Ausfälle. Im Juni drückt genau das den Preis um 28 EUR/MWh zu tief. Das ist klassische
  Überanpassung.

## Ergebnis 2: Welche Parameter tragen

![Parameter](figures/3_parameter.png)

- **Braunkohle-Must-run und Ausfälle:** Der Januar will 5 GW und weniger Ausfälle, der Juni
  2 GW und ebenfalls weniger Ausfälle. Die Richtung beim Must-run kehrt sich um. Diese
  Parameter sind jahreszeitabhängig, ein fester Wert ist an eine Woche angepasst.
- **Anfahrkosten:** In **allen sechs** Suchen höher, Faktor 1,3 bis 1,9. Das ist das einzige
  Signal, das in beiden Wochen in dieselbe Richtung zeigt.
- **Windgebot:** uneinheitlich (−40 bis −13).

## Ergebnis 3: Fit auf beiden Wochen und Kontrollläufe

![Fit auf beiden Wochen](figures/4_fit_beide_wochen.png)

| | Januar | Juni | Mittel |
|---|---|---|---|
| heute | 23,23 | 16,24 | 19,73 |
| optuna, bester Fit auf beiden Wochen | 22,52 | 14,44 | **18,48** |
| nevergrad, bester Fit auf beiden Wochen | 22,72 | 14,62 | 18,67 |
| **nur Anfahrkosten ×1,9** (Kontrolle) | 22,37 | 15,79 | **19,08** |
| nur Anfahrkosten ×1,5 (Kontrolle) | 22,74 | 15,93 | 19,33 |

- **optuna** erreicht auf beiden Wochen den niedrigsten Wert (−1,25). Dafür nutzt es aber
  genau die Hebel, die in der Kreuzvalidierung nicht übertragen: Braunkohle-Must-run 2,6 GW
  und Ausfälle ×0,78. nevergrad landet unabhängig davon beim selben Punkt (2,7 GW, ×0,80,
  Anfahrkosten ×1,6, 18,67). Auf beiden Wochen gemeinsam ist das also ein klares Optimum.
  Die Kreuzvalidierung zeigt aber, dass es ein Kompromiss zweier Jahreszeiten ist. Für die
  Testwoche im September ist es unsicher.
- **Nur die Anfahrkosten ×1,9** bringen die Hälfte davon (−0,65). Dieser Gewinn verteilt sich
  auf beide Wochen, ist in jeder Suche bestätigt und wächst gleichmäßig mit dem Faktor (×1,5:
  −0,40). Das ist der robusteste Kandidat.

![Konvergenz](figures/1_konvergenz.png)

## Die beiden Wochen im Vergleich

![Beide Wochen](figures/5_wochen.png)

- Die Kandidaten liegen fast überall auf der heutigen Linie. Die Kalibrierung verschiebt den
  Preis nur um wenige EUR/MWh.
- **Anfahrkosten ×1,9** wirken genau dort, wo sie sollen: Die Spitze am 26. Juni steigt von 140
  auf 180 (beobachtet 247), und in den Januar-Nächten wird der Preis etwas tiefer.
- **optuna** gewinnt im Juni vor allem, weil es das Niveau in den Abend- und Nachtstunden um
  etwa 5 EUR/MWh anhebt (weniger Braunkohle-Must-run).
- Die großen Fehler bleiben bei allen Kandidaten:
  - der windige 6. und 7. Januar (Modell 40 bis 120, beobachtet 5 bis 85);
  - die negativen Mittagspreise im Juni;
  - die Juni-Abende.

  Diese Fehler lassen sich mit den vier Parametern nicht beheben, sie sind strukturell.

## Welche Bibliothek am besten funktioniert hat

| Rang | Bibliothek | Stärke | Schwäche |
|---|---|---|---|
| 1 | **optuna (TPE)** | Senkt den Fehler am schnellsten, bester Fit auf beiden Wochen (18,48). Lässt sich leicht bei der heutigen Kalibrierung starten | Läuft ohne Kreuzvalidierung direkt in die Überanpassung |
| 2 | **nevergrad (NGOpt)** | Als einzige in beiden Richtungen übertragbar | Vor allem, weil es vorsichtig sucht: Bei kleinem Budget wertet es den Startpunkt bis zu 4-mal aus und verschwendet so Läufe |
| 3 | **scipy (Nelder-Mead)** | Keine Zusatzinstallation, deterministisch | Braucht viele Läufe, um sich in 4 Dimensionen zu bewegen, und überanpasst wie optuna |

**Fazit:** Bei teuren Modellläufen (1 bis 2 Minuten) und wenigen Parametern ist **optuna**
das beste Werkzeug, aber **nur zusammen mit Kreuzvalidierung**. Welche Parameter sich
überhaupt zum Fitten eignen, hat erst die Kreuzvalidierung gezeigt.

## Empfehlung

1. **Nicht** den optuna-Fit übernehmen: Er stützt sich auf jahreszeitabhängige Hebel.
2. **Anfahrkosten erhöhen** ist der Kandidat, der in der Kreuzvalidierung trägt. Bevor wir ihn
   übernehmen, braucht ×1,9 eine Quelle. Die Werte in `data/unit_commitment.csv`
   (49 EUR/MW für Kohle) sind eher niedrig. Es ist zu prüfen, ob Studien mit Brennstoff und
   Verschleiß bei etwa dem Doppelten liegen. Sonst wäre auch das gefittet.
3. Der Effekt ist klein (−0,65 EUR/MWh). Die großen Fehler bleiben: windige Januartage und
   der Juni-Abend.

Grenzen: 8 bis 10 Läufe je Suche, ein Startwert (Seed), nur der Preis. Die Abregelung wurde
nicht mitgerechnet, der Netzlauf ist nicht betroffen, weil die Anfahrkosten nur im Marktlauf
wirken.
