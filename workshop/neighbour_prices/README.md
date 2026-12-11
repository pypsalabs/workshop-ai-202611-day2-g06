# Diagnose A7: Einfluss der Nachbarpreise auf den deutschen Preis

**Nur Diagnose, nur Trainingswochen.** Beobachtete Preise anderer Gebotszonen sind für die
Testwoche (15.–21. September) verboten. Deshalb ist nichts davon in `workshop/calibration.py`,
und die Daten enden am 1. Juli 2025.

- `fetch_prices.py`: Day-ahead-Preise von FR, NL, BE, AT, CZ, PL, CH, DK1, DK2, NO2, SE3 und
  SE4 von Energy-Charts (CC BY 4.0), 3.–14. Januar und 20. Juni bis 1. Juli 2025.
- `run_experiment.py`: Marktlauf mit der heutigen Kalibrierung (Stand nach B8). Die gewählten
  Nachbarzonen bekommen an jedem Knoten einen Anbieter und einen Abnehmer mit je 100 GW zum
  beobachteten Preis. Die Handelsgrenzen bleiben unverändert. Pro Woche 11 Varianten.
- `plot_influence.py`: die zwei Grafiken in `figures/`.

## Ergebnis (price_mae DE-LU, EUR/MWh)

| | Januar | Juni |
|---|---|---|
| heute | 21,1 | 16,7 |
| alle Nachbarn mit realem Preis | **12,0** (−44 %) | **6,8** (−59 %) |
| größter Einzeleffekt | FR −4,6, NL −3,8, BE −3,5 | FR −6,8, CH −6,3, AT −5,1 |
| Gegenrichtung | CH +4,0 | Nordics +6,0, PL +1,2 |

- Gut die Hälfte des Preisfehlers kommt über die Nachbarn ins Modell. Im Juni ist es vor allem
  Frankreich, das im Modell im Mittel 32 EUR/MWh zu billig ist. Damit sind die Abende zu
  billig, die Spitze am 26. Juni erreicht mit realem Preis 160 statt 140.
- Einzelne Länder richtig zu setzen kann schaden. Die Schweiz im Januar und Norwegen/Schweden
  im Juni sind im Modell in die jeweils "hilfreiche" Richtung falsch und gleichen andere Fehler
  aus.
- Auch mit realen Nachbarpreisen bleibt der 6. und 7. Januar zu teuer (40–80 statt 5–40). Dieser
  Teil des Fehlers liegt in Deutschland selbst: Wind, Braunkohle-Flexibilität.

## Was davon erlaubt umsetzbar wäre

Nicht die Preise selbst, sondern ihre Ursachen, mit Daten, die vor der Auktion bekannt sind:

- französische Kernkraft-Verfügbarkeit aus angekündigten Ausfällen (REMIT/ENTSO-E), im Juni
  2025 wegen Hitze gedrosselt;
- Schweizer und österreichische Wasserkraft;
- Brennstoffpreise der Nachbarn.
