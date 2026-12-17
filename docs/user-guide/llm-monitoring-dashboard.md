# LLM Monitoring Dashboard

Het monitoringsdashboard laat zien hoe de metrics van de LLM-projecten zich over de tijd
ontwikkelen. Het dashboard is nog in ontwikkeling: op dit moment toont het alleen
mock data, en alleen voor het model `gpt-4o`.

Lokaal starten:

```bash
uv run streamlit run src/umcu_ai_apps/llm_monitoring/dashboard/app.py
```

## Omgeving

Met de keuze **Omgeving** kies je waar de data vandaan komt:

- `MOCK`: de testdata in `data/processed/mock_data/`.
- `ACC` en `PROD`: nog niet beschikbaar.

## Overzicht

Per project staat er een blok met de metrics waarvan de laatste run **meer dan 5%**
afwijkt van het gemiddelde van de runs in de twee weken daarvoor. Is er niets
afwijkends, dan staat er *Geen afwijkingen!*. Projecten zonder data tonen
*Nog geen data.*

## Projectpagina

- **Laatste run**: de waarde van elke metric in de laatste run. Het pijltje toont de
  verandering ten opzichte van het gemiddelde van de twee weken daarvoor. Groen
  betekent een verbetering, rood een verslechtering. Bij `compression` geldt een
  lagere waarde als beter; bij de andere metrics een hogere.
- **Filters**: kies de omgeving, de afdeling (`Alle` is het gemiddelde over de
  afdelingen), de metric voor de grafiek en de periode. De afdeling geldt ook voor
  de waarden van de laatste run.
- **Grafiek**: de waarde van de gekozen metric per monitoring run. De y-as loopt van
  0 tot 1, of van 0 tot 100 voor `readability`.
- **Metadata**: het model, de monitoring run, de MLflow-run en de datum van de
  laatste run.
