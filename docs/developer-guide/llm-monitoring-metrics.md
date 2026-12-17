# LLM Monitoring: simple metrics

Deze pagina beschrijft de *simple metrics* van de LLM Monitoring pipeline: metrics die
zonder taalmodel of LLM-as-a-judge uit de tekst zelf worden berekend. Ze zijn overgenomen
uit de notebook
[`metric_calculation.ipynb`](https://github.com/yuwenchen31/automatic_evaluation_clinical_summary/blob/master/dutch_summary/metric_calculation.ipynb).
De modelgebaseerde metrics uit die notebook (MoverScore, WMD, SMS, WEEM4TS, BERTScore,
Sentence-BERT, perplexity en semantic coherence) zitten er nog niet in.

## Installatie

De metrics hebben de optionele extra `llm-monitoring` nodig. Die installeert onder andere
sacreBLEU, NLTK, spaCy en het Nederlandse spaCy-model `nl_core_news_lg` (~550 MB):

```bash
uv sync --extra llm-monitoring
```

Bij het eerste gebruik downloadt NLTK de benodigde data (`punkt_tab`, `stopwords` en
`wordnet`) naar `~/nltk_data`.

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
| `bleu`, `bleu_precision_1` t/m `_4` | SacreBLEU-score en n-gram-precisies (0-100). |
| `chrf_plus`, `chrf_plus_plus` | chrF+ en chrF++: overlap op tekenniveau (0-100). |
| `rouge_1`, `rouge_2`, `rouge_l`, `rouge_w_1_2`, `rouge_s4`, `rouge_su4` | ROUGE-F-scores op lemma's, zonder stopwoorden en leestekens (0-1). |
| `meteor` | METEOR (0-1). Synoniemen komen uit de Engelse WordNet, dus voor Nederlands telt vooral de woordovereenkomst. |
| `nist` | NIST-score. |
| `js_divergence` | Jensen-Shannon-divergentie tussen de woordverdelingen; lager is meer gelijk. |

**Vergelijking met het dossier** (`response` en `context`; SARI gebruikt ook `reference`)

| Resultaat | Uitleg |
|---|---|
| `coverage` | Aandeel van de woorden in het document dat letterlijk uit het dossier komt (0-1). |
| `density` | Gemiddelde lengte van de letterlijk overgenomen stukken; hoger is extractiever. |
| `compression` | Lengte van het dossier gedeeld door de lengte van het document. |
| `abstractivity` | `1 - density / lengte document`; hoger is abstracter. |
| `novel_1gram`, `novel_2gram` | Percentage unieke woorden of woordparen dat niet in het dossier staat. |
| `uniformity` | Hoe gelijkmatig de kernwoorden van het document over het dossier verspreid zijn (0-1). |
| `sari` | Hoe goed het document woorden uit het dossier behoudt, weglaat en toevoegt, vergeleken met de referentie (0-100). |

**Eigenschappen van het document zelf** (alleen `response`)

| Resultaat | Uitleg |
|---|---|
| `self_bleu` | Gemiddelde BLEU van elke zin tegen de andere zinnen; hoger is meer herhaling. |
| `redundancy_rouge_1`, `_2`, `_l` | Gemiddelde ROUGE tussen alle zinsparen; hoger is meer herhaling. |
| `mtld` | Lexicale diversiteit (MTLD) op lemma en woordsoort; hoger is gevarieerder. |
| `distinct_1`, `distinct_2`, `distinct_3` | Aantal unieke n-grams gedeeld door het aantal woorden. |
| `readability` | Flesch Reading Ease met de Engelse constanten; alleen bruikbaar om documenten onderling te vergelijken. |

## Verschillen met de notebook

Waar de code van de notebook afweek van de eigen beschrijving, volgt de pipeline de
beschrijving:

- **Self-BLEU** scoort alle zinnen. De notebook stopte na de eerste zin.
- **Distinct-n** deelt door het totale aantal woorden. De notebook deelde door het aantal
  woorden van de laatste zin.
- **Readability** deelt het aantal lettergrepen door het aantal woorden zonder leestekens.
- **Redundancy** gebruikt `rouge-metric` op kleine letters in plaats van `rouge-score`,
  omdat die tokenizer letters als "ë" en "ö" weggooit.
- **MTLD** is zelf geïmplementeerd, omdat `taaled` niet werkt met recente versies van
  setuptools. De uitkomst is gelijk aan `mtldo` van `taaled`.

De notebook rekende met voorbewerkte teksten (`gpt_preprocessed`, `org_preprocessed`).
De pipeline gebruikt de teksten zoals ze in de export staan.
