# LLM Monitoring Dashboard

Het monitoringsdashboard laat zien hoe de metrics van de LLM-projecten zich over de tijd
ontwikkelen. Het dashboard is nog in ontwikkeling: op dit moment toont het mock data
en de data uit de ACC-database.

Lokaal starten:

```bash
uv run streamlit run src/umcu_ai_apps/llm_monitoring/dashboard/app.py
```

## Omgeving

Met de keuze **Omgeving** kies je waar de data vandaan komt:

- `MOCK`: de testdata in `data/processed/mock_data/`.
- `ACC`: de echte resultaten uit de ACC-database (schema `llm_monitoring`, tabellen
  `monitoring_run` en `metric_result`). Hiervoor zijn de `DB_*`-variabelen in `.env`
  nodig. Het dashboard haalt de data hooguit eens per uur opnieuw op. Lukt de
  verbinding niet, dan toont het dashboard een foutmelding.
- `PROD`: nog niet beschikbaar.

## Overzicht

Het overzicht is bedoeld voor de ontwikkelaar met supportdienst: in één oogopslag
zie je hoe alle tools presteren. Bovenaan de pagina staat een korte uitleg; onder
*Hoe lees ik dit overzicht?* staat meer detail.

Per project staat er een blok met de metrics waarvan de laatste run **meer dan 5%**
afwijkt van het gemiddelde van de runs in de twee weken daarvoor. De waarden zijn
het gemiddelde over alle patiënten in de run.

- **Waarschuwing** (oranje): het aantal afwijkende metrics en de datum van de
  laatste run, met daaronder per metric de waarde en de verandering in procenten.
- **Geen afwijkingen** (groen): alle metrics liggen binnen 5%.
- **Nog geen data**: voor dit project zijn nog geen monitoring runs opgeslagen.

## Projectpagina

- **Laatste run**: de waarde van elke metric in de laatste run. Het pijltje toont de
  verandering ten opzichte van het gemiddelde van de twee weken daarvoor. Groen
  betekent een verbetering, rood een verslechtering. Bij `compression` geldt een
  lagere waarde als beter; bij de andere metrics een hogere.
  Beweeg met de muis over het vraagteken bij een metric voor uitleg over wat de
  metric meet.
- **Filters**: kies de omgeving, de afdeling (`Alle` is het gemiddelde over alle
  patiënten, een afdeling het gemiddelde over de patiënten van die afdeling), de
  metric voor de grafiek en de periode. De afdeling geldt ook voor de waarden van
  de laatste run. Heeft een afdeling in een run geen patiënten, dan ontbreekt die
  run in de grafiek van die afdeling.
- **Grafiek**: de waarde van de gekozen metric per monitoring run, gemiddeld over
  de patiënten in de run. De lichte band om de lijn is de spreiding over de
  patiënten: het gemiddelde plus en min één standaarddeviatie. De y-as zoomt in
  op de data van de gekozen periode, zodat kleine verschillen goed zichtbaar zijn.
  Let op: de y-as begint daardoor meestal niet bij 0. De as blijft wel binnen de
  mogelijke waarden van de metric (0 tot 1, of 0 tot 100 voor `readability`).
  De achtergrondkleur laat zien hoeveel een waarde afwijkt van het gemiddelde van
  alle punten in de gekozen periode: **groen** binnen 5%, **geel** tussen 5% en 10%
  en **rood** meer dan 10% erboven of eronder. Het gemiddelde staat in de legenda.
  Kies je een andere periode, dan verschuiven de kleurvlakken mee.
- **Metadata**: het model, de monitoring run, de MLflow-run en de datum van de
  laatste run.
