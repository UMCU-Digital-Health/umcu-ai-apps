# LLM Monitoring: simple metrics

Deze pagina beschrijft de *simple metrics* van de LLM Monitoring pipeline: metrics die
zonder taalmodel of LLM-as-a-judge uit de tekst zelf worden berekend. Ze zijn een selectie
uit de notebook
[`metric_calculation.ipynb`](https://github.com/yuwenchen31/automatic_evaluation_clinical_summary/blob/master/dutch_summary/metric_calculation.ipynb).
De modelgebaseerde metrics uit die notebook (MoverScore, WMD, SMS, WEEM4TS, BERTScore,
Sentence-BERT, perplexity en semantic coherence) zitten er nog niet in. Welke lexicale
metrics bewust zijn weggelaten, staat onder [Weggelaten metrics](#weggelaten-metrics).

## Installatie

De metrics hebben de optionele extra `llm-monitoring` nodig. Die installeert onder andere
sacreBLEU, spaCy en het kleine Nederlandse spaCy-model `nl_core_news_sm` (~13 MB):

```bash
uv sync --extra llm-monitoring
```

Alle tekstverwerking (zinnen, woorden, lemma's, stopwoorden en lettergrepen) loopt via spaCy.
Het kleine model is genoeg, omdat geen enkele metric woordvectoren gebruikt. Er wordt
tijdens het draaien niets gedownload.

## Invoer

De metrics rekenen op de export zoals `load_export` die laadt (zie
`llm_monitoring/pipeline/data.py`): een DataFrame met één rij per generatie.

| Kolom | Inhoud | In de mockdata |
|---|---|---|
| `generation_id` | ID van de generatie | `enc_id` |
| `context` | Het patiëntdossier waaruit het document is gemaakt | De notities van de encounter, met datum en omschrijving, samengevoegd |
| `response` | Het door de LLM gegenereerde document | `generated_doc`, met de rubrieken samengevoegd tot tekst |
| `reference` | Optioneel: een door een mens geschreven referentie | `content` van de notitie `Ontslagbrief` |

De metrics worden per generatie berekend en niet geaggregeerd: elke score wordt in de
tabel `metric_result` opgeslagen met de `generation_id` als `reference_id` (nu de
encounter-id). Gemiddelden, bijvoorbeeld per afdeling of per periode,
worden later in de UI berekend. `run_pipeline` loopt over de generaties en roept per
generatie elke metric aan. Faalt een metric op een generatie, bijvoorbeeld omdat
`reference` ontbreekt, dan wordt de fout gelogd en krijgt die generatie voor die metric
geen score.

## Metrics

**Vergelijking met de referentie** (`response` en `reference`)

| Resultaat | Uitleg |
|---|---|
| `bleu` | SacreBLEU-score: overlap van woord-n-grams (1 t/m 4) met een straf voor te korte documenten (0-100). |
| `chrf_plus_plus` | chrF++: overlap op tekenniveau, aangevuld met woorden en woordparen (0-100). Geeft gedeeltelijk punt voor vervoegingen en samenstellingen. |
| `rouge_1`, `rouge_2`, `rouge_l` | ROUGE-F-scores op lemma's, zonder stopwoorden en leestekens (0-1). |

**Vergelijking met het dossier** (`response` en `context`; SARI gebruikt ook `reference`)

| Resultaat | Uitleg |
|---|---|
| `coverage` | Aandeel van de woorden in het document dat letterlijk uit het dossier komt (0-1). |
| `density` | Gemiddelde lengte van de letterlijk overgenomen stukken; hoger is extractiever. |
| `compression` | Lengte van het dossier gedeeld door de lengte van het document. |
| `novel_1gram`, `novel_2gram` | Percentage unieke woorden of woordparen dat niet in het dossier staat, zonder hoofdletters en leestekens. Een stijging kan wijzen op verzonnen inhoud. |
| `novel_numbers` | Percentage unieke getallen en datums in het document dat niet in het dossier staat. Datums worden in dezelfde vorm gezet (`07-05-2025` = `2025-05-07`), getallen op waarde (`2,5` = `2.5`). Documenten zonder getallen krijgen geen score. Een datum die alleen in woorden of zonder jaartal in het dossier staat, telt als nieuw. Een datum die wel in het dossier staat maar bij een andere gebeurtenis hoort, wordt niet opgemerkt. Romeinse cijfers (zoals Schatzker IV) worden niet herkend. |
| `uniformity` | Hoe gelijkmatig de kernwoorden van het document over het dossier verspreid zijn (0-1). |
| `sari` | Hoe goed het document woorden uit het dossier behoudt, weglaat en toevoegt, vergeleken met de referentie (0-100). |

**Eigenschappen van het document zelf** (alleen `response`)

| Resultaat | Uitleg |
|---|---|
| `self_bleu` | Gemiddelde BLEU van elke zin tegen de andere zinnen; hoger is meer herhaling. |
| `readability` | Flesch-Douma, de Nederlandse variant van Flesch Reading Ease; hoger is makkelijker leesbaar. |
| `response_length` | Aantal woorden in het document, zonder leestekens. |
| `placeholders` | Aantal anonimiseringsplaceholders, zoals `[PERSOON-1]`, in het document. |

## Verschillen met de notebook

Waar de code van de notebook afweek van de eigen beschrijving, volgt de pipeline de
beschrijving:

- **Self-BLEU** scoort alle zinnen. De notebook stopte na de eerste zin.
- **Readability** deelt het aantal lettergrepen door het aantal woorden zonder leestekens.

Daarnaast wijkt de pipeline bewust af van de notebook:

- **Novel n-grams** splitst de teksten met de spaCy-tokenizer en negeert leestekens. De
  notebook splitste op spaties, waardoor "opname," als nieuw woord telde als het dossier
  "opname" bevatte.
- **Readability** gebruikt de constanten van Flesch-Douma
  (`206,835 - 0,93 × woorden per zin - 77 × lettergrepen per woord`). De notebook gebruikte
  de Engelse constanten, die Nederlandse teksten te laag scoren.
- **Zinnen en woorden** worden met spaCy gesplitst in plaats van met NLTK. spaCy ziet een
  rubriekkop ("Reden van opname:") als aparte zin; NLTK plakte die aan de eerste zin vast.
  Dat beïnvloedt Self-BLEU en readability.
- **Uniformity** neemt als kernwoorden de 20 vaakst voorkomende woorden van het document
  die geen stopwoord (spaCy-lijst) of leesteken zijn. De notebook gebruikte RAKE, maar telde
  de woorden van alle RAKE-frasen; dat zijn precies dezelfde woorden, dus de RAKE-ranking
  had geen effect.

De notebook rekende met voorbewerkte teksten (`gpt_preprocessed`, `org_preprocessed`).

De pipeline gebruikt de teksten zoals ze in de export staan.

## Weggelaten metrics

Deze lexicale metrics uit de notebook zitten bewust niet in de pipeline:

| Metric | Reden |
|---|---|
| BLEU-n-gram-precisies | Vier extra, ruizige getallen naast `bleu`. |
| chrF+ | Bijna gelijk aan chrF++. |
| ROUGE-W, ROUGE-S4, ROUGE-SU4 | Varianten van ROUGE-L en ROUGE-2 die daarmee sterk samenhangen. |
| METEOR | Gebruikt een Engelse stemmer en de Engelse WordNet; voor Nederlands blijft een gewone woordovereenkomst over. |
| NIST | De informatiegewichten worden uit één referentie berekend en zijn daardoor instabiel. |
| Jensen-Shannon-divergentie | Kijkt alleen naar woorden uit het document, zodat ontbrekende inhoud niet meetelt. |
| Abstractivity | Ligt bij documenten van honderden woorden bijna altijd tussen 0,95 en 0,99. |
| Redundancy (ROUGE) | Meet hetzelfde als `self_bleu`, maar rekent alle zinsparen door en is daardoor trager. |
| MTLD, distinct-n | Bedoeld voor open tekst en chatbots; voor een ontslagbrief is gevarieerde woordkeus geen kwaliteitskenmerk. Distinct-n hangt bovendien sterk af van de lengte. |
