# Refactoring plan: `llm_monitoring`

Review of `src/umcu_ai_apps/llm_monitoring/` on branch `refactor_2`, 2026-12-17. Paths
are relative to that folder unless they start with `tests/`, `docs/` or name a file in
the repository root.

## Progress

The decisions in section 5 were taken as recommended. D3 was approved by the request
to carry out the whole plan, so Phase 6 is done and step 1.6 is skipped.

| Phase | Status | Package lines | Modules | Packages | Test lines | Tests |
|---|---|---|---|---|---|---|
| 0 Baseline | done | 2,184 | 28 | 7 | 796 | 68 passed |
| 1 Bugs | done | 2,198 | 28 | 7 | 861 | 76 passed |
| 2 Cleanups | done | 2,178 | 27 | 6 | 861 | 76 passed |
| 3 Judges as data | done | 2,016 | 22 | 5 | 841 | 76 passed |
| 4 Simple metrics as functions | done | 1,856 | 19 | 4 | 812 | 76 passed |
| 5 Typed `Generation` | done | 1,896 | 19 | 4 | 828 | 77 passed |
| 6 One NLP stack | done | 1,863 | 19 | 4 | 828 | 77 passed |
| 7 Independent review | done | 1,825 | 19 | 4 | 822 | 77 passed |

The Phase 0 snapshot is a script outside the repository. It runs the real
`run_pipeline` on the mock export, with a fake judge LLM and a SQLite database and
MLflow store in a temporary folder. It dumps:

- the 306 stored results (17 generations × 18 values);
- the MLflow metrics, tags and table shape;
- the `judges/` artifacts;
- every judge call, with its prompt and settings.

Two runs give identical output.

Phase 1 notes:

- Each new regression test fails on the old code (8 tests).
- Snapshot diff: only `rouge_1`, `rouge_2` and `rouge_l` change, on 2 of the 17
  generations (B2, as intended).
- Step 1.6 is skipped, because Phase 6 removes NLTK.
- The fix for B2 matches `(PERSOON|LEEFTIJD|ZIEKENHUIS)(-\d+)?` on the token text. It
  is still unchecked against real exports (D2).

Phases 2–4 notes:

- In each phase the snapshot matches the previous one exactly: every result, every
  judge prompt and settings file, and the MLflow metrics.
- `JudgeMetric.compute` already returns a `float` in Phase 4 rather than Phase 5.
  That way the pipeline builds every `MetricResult` in one helper from Phase 4 on.
- SARI with a single reference keeps the original order of the float sums, so its
  values stay identical to the last bit.

Phase 5 notes:

- The snapshot is identical.
- The phase adds 40 lines rather than the estimated ±0: the `Generation` dataclass
  and `to_generations`, with their docstrings, outweigh the removed constants. In
  return, ty checks every field access in the metrics, and missing values become
  `None` in one place.

Phase 6 notes:

- `nltk` and `rake-nltk` are removed from the `llm-monitoring` extra, so nothing is
  downloaded at run time any more.
- spaCy splits blank lines between sections into whitespace-only sentences (36 of 518
  on the mock data), so `sentences()` drops those.
- The snapshot changes only these results (17 mock generations):

  | Result | Changed | Mean before | Mean after | Largest change |
  |---|---|---|---|---|
  | `self_bleu` | 17/17 | 32.85 | 26.14 | 8.99 |
  | `readability` | 17/17 | 32.01 | 35.40 | 4.41 |
  | `uniformity` | 16/17 | 0.672 | 0.744 | 0.295 |
  | `novel_1gram` | 4/17 | 67.22 | 67.14 | 0.77 |
  | `novel_2gram` | 3/17 | 94.71 | 94.68 | 0.39 |

  `self_bleu` and `readability` move most. spaCy treats a section header such as
  "Reden van opname:" as its own sentence, where NLTK merged it into the next one, and
  `uniformity` now uses spaCy's larger Dutch stopword list.

Phase 7 notes (independent review of the whole branch against `13b1b5f`):

- No regressions found. The snapshot diff against the baseline shows only the changes
  listed above. The real CLI runs end-to-end on the mock export with the DEBUG
  database, and empty Azure values in the environment or in `.env` skip the judges.
- `normalize` and `sari_sentence` are folded into `sari`; the snapshot is identical.
- The unparseable-answer test runs over all four judges, so the separate
  medical-device test goes.
- Kept after review: `SimpleMetric` as a dataclass (a bare function would save no lines,
  and ty does not know `__name__` on a `Callable`), `Generation`, and
  `AzureOpenAIClient.from_settings`.

Result: the package went from 2,184 to 1,863 lines (−15 %), and from 28 modules in 7
packages to 19 modules in 4 packages, with 2 dependencies fewer. The five confirmed
bugs are fixed, with 9 regression tests. The tests went from 796 to 828 lines, and
from 68 to 77 tests. The reduction is smaller than the 1,750 lines estimated in the
plan, for two reasons:

- the `Generation` type adds 40 lines;
- the judge dataclass is about as long as the protocol it replaced.

Most of what remains is NumPy docstrings and 190 lines of prompt text.

## Summary

The package works and is carefully documented: 68 tests pass, and ruff and ty report
nothing. Its size (2,184 lines in 28 modules) comes mostly from two patterns:

- **Judge metrics as classes.** The four judge metrics are four near-identical modules
  of ~90 lines. They differ only in name, prompt and answer parser, and sit behind a
  `JudgeMetric` protocol built from read-only properties.
- **Simple metrics as classes.** The nine simple metrics are frozen dataclasses whose
  only field is `name`. They are spread over seven modules that do not follow the
  grouping of the docs. Each one repeats its result names, the type `"simple"` and the
  column-constant imports.

The review also found **five confirmed bugs** and five potential ones. The worst three:

- Leaving the Azure variables empty, as `.env_example` advises, aborts the run.
- ROUGE drops real clinical words such as "ziekenhuisopname".
- One empty note in a patient record crashes the loading of the whole export.

The plan fixes the bugs first. Next it turns both metric families into data plus
functions behind two small concrete types. Finally it replaces the untyped `Row` dict
with a typed `Generation`. Expected result: about 1,800 lines (−17 %) in 19 modules
(−9), with the public surface unchanged. Most of what remains is NumPy docstrings,
which `AGENTS.md` requires, and ~190 lines of prompt text, which stay verbatim. An
optional last phase moves all text processing to spaCy and removes `nltk` and
`rake-nltk`, including the download from the internet on first use.

## 1. What must not change

The public surface is what the CLI, the docs, the database and MLflow expose.

| Surface | Kept as is |
|---|---|
| CLI | `llm_monitoring_pipeline DOSSIER GENERATED -p PROJECT -m MODEL`, entry point `umcu_ai_apps.llm_monitoring.pipeline.cli:main` |
| Configuration | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `OPENAI_API_VERSION`, `MLFLOW_TRACKING_URI`, `MLFLOW_EXPERIMENT_NAME`, `DB_ENVIRONMENT` and the `DB_*` variables |
| Database | Tables `llm_monitoring.monitoring_run` and `llm_monitoring.metric_result` with their current columns; the planned dashboard reads them |
| MLflow | Run tags `project` and `model`, metrics `<result>_mean`, table `metric_results.json`, artifacts `judges/<name>/prompt_template.txt` and `judges/<name>/settings.json`, artifacts and traces stored next to the SQLite database |
| Results | Names `bleu`, `self_bleu`, `chrf_plus_plus`, `rouge_1`, `rouge_2`, `rouge_l`, `sari`, `coverage`, `density`, `compression`, `novel_1gram`, `novel_2gram`, `uniformity`, `readability`, `completeness`, `faithfulness`, `relevance` and `medical_device_check`. Values change only where Phase 1 fixes a listed bug, and in the optional Phase 6 |
| Python | `run_pipeline(export, session_factory, llm=None)`, `MAX_CONCURRENT_JUDGE_CALLS`, `load_export`, `load_generated_document_files`, `ExportInfo`, `GeneratedDocumentFiles`, `ExportData`, `REQUIRED_COLUMNS`, `OPTIONAL_COLUMNS`, `get_llm_client`, `AzureOpenAIClient`, `get_session_factory`, `set_experiment`, `write_to_mlflow`, `write_to_database`, `AzureOpenAISettings`, `MLflowSettings`, the ORM models, `SIMPLE_METRICS`, `JUDGE_METRICS`, and `MetricResult`, `GenerationSettings`, `LLMClient`, `SimpleMetric` and `JudgeMetric` in `pipeline/metrics/protocols.py` |

Treated as internal, because only the metric registry and the tests import them:

- the individual metric classes (`Bleu`, `Completeness`, …);
- the modules under `metrics/judge/` and `metrics/simple/`;
- `Row`, the `*_COLUMN` constants and `scoring.judge`.

`SimpleMetric` and `JudgeMetric` keep their names and import path but become concrete
classes instead of protocols. See decision D1.

## 2. Findings

### 2.1 Confirmed bugs

Each bug was reproduced with a script run outside the repository.

| # | Where | Problem | Impact |
|---|---|---|---|
| B1 | `settings.py:12`, `pipeline/llm_client.py:92-120`, `.env_example` | `.env_example` says "Leave empty to skip the judge metrics". Empty values do not count as missing, though: they fail validation (`url_parsing`), so `get_llm_client` raises. | Following the documented setup aborts the pipeline. |
| B2 | `pipeline/metrics/simple/text.py:24,128` | The anonymisation filter checks whether `persoon`, `leeftijd` or `ziekenhuis` is a *substring* of a lemma. `lemmatize("Na ziekenhuisopname werd persoonlijke verzorging geregeld door [PERSOON-1].")` returns `"verzorging regelen"`. | ROUGE silently ignores common clinical words: `ziekenhuisopname`, `persoonlijk` and every compound of `leeftijd`. |
| B3 | `simple/bleu.py:30`, `simple/translation.py:30`, `simple/rouge.py:33`, `simple/sari.py:152` | A generation without a reference makes bleu, chrf, rouge and sari raise. This happens whether pandas gives `nan` or the column is absent. The pipeline logs each failure with a full traceback (`pipeline.py:47-51`). The protocol promises that undefined values are left out (`protocols.py:102`). | Four tracebacks for every encounter without a discharge letter; real failures drown in them. |
| B4 | `pipeline/data.py:110-118` | A note with missing `content` or `description` makes the `"\n\n".join` raise `TypeError: sequence item 1: expected str instance, float found`. | The whole export fails to load. |
| B5 | `pipeline/pipeline.py:41,106` | A missing `department` reaches `MetricResult.department`, typed `str \| None`, as float `nan`. SQLite turns it into NULL; MS SQL (ACC/PROD) is untested and may reject it or store text. It also lands in `metric_results.json` as `NaN`. | Wrong type at the database boundary. Same root cause as B3. |

### 2.2 Potential bugs and risks

| # | Where | Problem |
|---|---|---|
| R1 | `database/connection.py:26` vs `settings.py:12` | `.env` is found in two ways. `load_dotenv()` walks up from the *module file*, while pydantic-settings reads `.env` in the *working directory*. Started from another folder, the database settings can come from a different file than the MLflow and Azure settings. With a non-editable install, the database settings are not found at all. |
| R2 | `pipeline/pipeline.py:114-126` | `write_to_database` runs after the MLflow run has closed. If the database write fails, MLflow shows a FINISHED run without a database record. Inside the `with` block, MLflow would mark the run FAILED. |
| R3 | `simple/text.py:27-34` | Offline (Posit Connect, hospital network), `nltk.download` returns `False` instead of raising. `ensure_nltk_data` is then cached as done, and self_bleu, readability, novel_ngrams and uniformity raise `LookupError` on every generation. |
| R4 | `simple/readability.py:33-42` | Words and sentences come from NLTK, syllables from spaCy tokens: one ratio mixes two tokenizers. Phase 6 fixes this. |
| R5 | `database/connection.py:27` | `cast(Literal["PROD", "ACC", "DEBUG"], os.getenv(...))` claims a type the value may not have (`None`, or a typo). `get_engine` reads and validates `DB_ENVIRONMENT` itself anyway. |

### 2.3 Complexity, duplication and dead code

| # | Where | Finding |
|---|---|---|
| C1 | `metrics/judge/` (469 lines, 6 files) | `Completeness`, `Faithfulness` and `Relevance` are identical apart from name and prompt. `MedicalDeviceCheck` differs only in parser and system prompt. All logic already lives in `scoring.judge`, so the four classes are data. |
| C2 | `metrics/protocols.py:80-154` | The protocols use read-only `@property` members so that frozen dataclasses match them. Once C1 and C3 are resolved, `JudgeMetric` has one implementation and `SimpleMetric` only wraps a function, so a concrete dataclass is enough for both. |
| C3 | `metrics/simple/` | Nine classes whose only field is `name`, plus `Uniformity.top_n`, which is never configured. They are functions. |
| C4 | `bleu.py:31,63`, `translation.py:33`, `rouge.py:13`, `sari.py:157`, `source.py:183`, `readability.py:44` | Result names are hard-coded beside `name` and often differ from it (`chrf` gives `chrf_plus_plus`, `fragments` gives `coverage`, …). Every metric builds its own `MetricResult(..., "simple", ...)`, which the pipeline then copies with `dataclasses.replace` (`pipeline.py:36-44`). |
| C5 | `metrics/simple/` | The modules do not follow the three groups of the developer guide: chrF sits in `translation.py` and `SelfBleu` next to `Bleu`. `bleu.py`, `rouge.py` and `readability.py` have no module docstring. |
| C6 | all metric modules | `Row = dict[str, Any]` and five `*_COLUMN` constants are imported into nearly every module. Nothing is type-checked, and missing values arrive as `nan` (B3, B5). |
| C7 | `judge/*.py` (4×) | The Azure deployment `"gpt-5-mini-hackathon"` is repeated in every judge. |
| C8 | `sari.py:27` vs `text.py:132`; `sari.py:50-55` | `_string_ngrams` duplicates `ngrams`. `sari_ngram` keeps the scaling for several references (`num_refs`), but it is always called with exactly one. |
| C9 | `source.py:149-168` | With its default settings, RAKE's ranking has no effect here. On all 17 mock responses, the top-20 "keywords" have exactly the counts of the 20 most frequent non-stopword tokens. `rake-nltk` is a dependency for a word count. |
| C10 | `text.py`, `source.py` | Text is split by NLTK (words and sentences), RAKE's `wordpunct_tokenize`, the spaCy tokenizer and the full spaCy pipeline. The large spaCy model is loaded anyway and can do all of it. |
| C11 | `pipeline.py:108-122`, `llm_client.py:118` | `llm is None` is checked twice, and without an LLM two warnings are logged. |
| C12 | `dashboard/__init__.py` | Empty package. The apps table in `README.md` describes a dashboard that does not exist yet. |
| C13 | `settings.py:10-11` | The comment explains `validation_alias` but sits above `_CONFIG`. |

## 3. Target design

```text
llm_monitoring/
├── settings.py                 env_ignore_empty=True
├── database/
│   ├── connection.py           no .env handling of its own
│   └── models.py               unchanged
└── pipeline/
    ├── cli.py                  loads .env once
    ├── data.py                 + Generation, to_generations()
    ├── llm_client.py
    ├── pipeline.py             builds every MetricResult
    ├── writers.py
    └── metrics/
        ├── __init__.py         registry: SIMPLE_METRICS, JUDGE_METRICS
        ├── protocols.py        MetricResult, GenerationSettings, LLMClient, SimpleMetric, JudgeMetric
        ├── judges.py           4 prompts (verbatim), answer parsers, 4 JudgeMetric instances
        ├── reference.py        bleu, chrf, rouge               (response vs reference)
        ├── source.py           fragments, novel_ngrams, uniformity  (response vs record)
        ├── sari.py             sari; Apache-2.0 port, kept apart for its attribution
        ├── response.py         self_bleu, readability          (response only)
        └── text.py             shared text helpers
```

The core types, docstrings omitted:

```python
# metrics/protocols.py
@dataclass(frozen=True)
class SimpleMetric:
    name: str  # used in logs
    # Returns the values by result name; {} if the metric is undefined.
    compute: Callable[[Generation], dict[str, float]]


@dataclass(frozen=True)
class JudgeMetric:
    name: str
    prompt_template: str
    settings: GenerationSettings
    parse: Callable[[str], float | None]

    async def compute(self, generation: Generation, llm: LLMClient) -> float:
        prompt = self.prompt_template.format(
            original_text=generation.context, generated_summary=generation.response
        )
        score = self.parse(await llm.complete(prompt, self.settings))
        if score is None:
            raise ValueError(f"Could not parse the {self.name} judgement.")
        return score


# metrics/reference.py
def bleu(generation: Generation) -> dict[str, float]:
    if not generation.reference:
        return {}
    score = _BLEU.corpus_score([generation.response], [[generation.reference]]).score
    return {"bleu": score}


# metrics/__init__.py
SIMPLE_METRICS = [SimpleMetric("bleu", bleu), SimpleMetric("chrf", chrf), ...]
JUDGE_METRICS = [COMPLETENESS, FAITHFULNESS, RELEVANCE, MEDICAL_DEVICE_CHECK]
```

`run_pipeline` turns every value into a `MetricResult`, with `metric_type`,
`generation_id` and `department`, in one helper. Metrics no longer know about
`MetricResult`.

## 4. Phases

Each phase leaves the package working and can be merged on its own. Every phase ends with:

```bash
uv run ruff check .
uv run ruff format .
uvx ty check
uv run pytest
```

Each phase also updates the docs (`README.md`, `docs/`) where behaviour changes, and
adds lines under `[Unreleased]` in `CHANGELOG.md`. Commit only when asked.

### Phase 0: Safety net

1. Baseline, taken 2026-12-17: 68 tests pass, and ruff and ty report nothing.
2. Write a throwaway snapshot script outside the repository. It is not committed,
   because `AGENTS.md` does not allow tests added after the fact for existing code. On
   the mock export in `data/processed/mock_data`, it writes to JSON:
   - every simple result per generation;
   - every judge prompt filled in for the first generation, with
     `asdict(metric.settings)`.
3. Run it again after every phase and diff the output. Values may differ only after
   Phase 1 (B2 changes ROUGE) and Phase 6.

### Phase 1: Fix the bugs (priority: high)

1. **B1.** Add `env_ignore_empty=True` to `_CONFIG`. This has been checked: all three
   errors then become `missing`, and `get_llm_client` returns `None`. Test: empty
   values give `None`.
2. **B3 and B5.** In `run_pipeline`, turn missing values into `None` before building
   the rows (`data.astype(object).where(data.notna(), None)`). bleu, chrf, rouge and
   sari return `[]` when `not row.get("reference")`. Loading already logs how many
   encounters have no reference, so the skip needs no log line of its own.
   - Tests: a generation without a reference gives no results for those four metrics
     and logs no exception; a `nan` department is stored as `None`.
   - Docs: `docs/developer-guide/llm-monitoring-metrics.md` currently says a missing
     reference makes a metric fail and get logged. Reword it: metrics that need
     `reference` skip generations without one.
3. **B4.** In `_read_dossiers`, drop notes without `content` and log how many were
   dropped; treat a missing `description` as `""`. Test with one empty note.
4. **B2.** Match placeholder tokens instead of substrings, for example
   `re.fullmatch(r"(PERSOON|LEEFTIJD|ZIEKENHUIS)(-\d+)?", token.text)`. spaCy splits
   `[PERSOON-1]` into `[`, `PERSOON-1` and `]`, and the brackets are already dropped as
   punctuation. Confirm the real placeholder formats first (D2).
   - Test: `ziekenhuisopname` is kept and `PERSOON-1` is dropped.
   - ROUGE values change, as intended; say so in `CHANGELOG.md`.
5. **R2.** Move `write_to_database` into the `with mlflow.start_run()` block.
6. **R3.** Call `ensure_nltk_data()` once in `cli.main`, before the run, and pass
   `raise_on_error=True` to `nltk.download`. An offline run then stops with one clear
   error. Skip this step if Phase 6 is approved.
7. Ask the user whether the new tests cover enough (`AGENTS.md`).

Size: about +40 lines of code and +50 lines of tests.

### Phase 2: Low-risk cleanups, no behaviour change

1. **R1 and R5.** Load `.env` once, in the entry point: `load_dotenv(".env")` at the
   start of `cli.main`. That is the same file pydantic-settings reads, and existing
   environment variables still take precedence. `get_session_factory` is left with
   `get_engine(schema_name=...)`, `create_all` and `sessionmaker`, without
   `load_dotenv`, `os.getenv` or the `cast`. The future dashboard loads `.env` in its
   own entry point.
2. **C11.** Keep one `if llm is None` branch in `run_pipeline`, and log the warning only
   there, since that also covers callers that pass `llm=None` themselves.
3. **C12.** Remove the empty `dashboard/` package, and mark the dashboard as planned in
   the apps table of `README.md`.
4. **C13** and `_read_generated` (filter and `assign` rather than building a new
   `DataFrame`): small fixes.

Size: about −30 lines and one package fewer.

### Phase 3: Judge metrics as data (largest gain for the risk)

1. In `protocols.py`, replace the `JudgeMetric` protocol with the frozen dataclass from
   section 3. Its `compute` takes over the body of `scoring.judge` and, for now, still
   returns `list[MetricResult]`.
2. Create `metrics/judges.py`. It holds:
   - `JUDGE_MODEL`, resolving C7;
   - the four prompts and the system prompt, **byte for byte** as they are now;
   - `_load_json`, `parse_judge_answer` and `count_statements`;
   - the instances `COMPLETENESS`, `FAITHFULNESS`, `RELEVANCE` and
     `MEDICAL_DEVICE_CHECK`.
3. Delete `metrics/judge/` (6 files), and let `JUDGE_METRICS` list the four instances.
4. Tests: parametrize the judge tests over the instances. In the pipeline tests, the
   classes `EchoJudge` and `FailingJudge` become `JudgeMetric` instances, with
   `parse=float` and with a parser that returns `None`.

Verify: the filled-in prompts and `settings.json` are byte-identical in the snapshot.
`pipeline.py` and `writers.py` do not change.

Size: about −210 lines and five files fewer.

### Phase 4: Simple metrics as functions, in one flat `metrics/` folder

1. Replace the `SimpleMetric` protocol with the frozen dataclass from section 3. For now
   its `compute` takes a `Row` and returns `dict[str, float]`.
2. `_run_metric` in `pipeline.py` builds the `MetricResult`s from that dict, resolving
   C4.
3. Rewrite the metrics as functions, grouped as in the developer guide:

   | Module | Functions |
   |---|---|
   | `reference.py` | `bleu`, `chrf`, `rouge` |
   | `source.py` | `fragments`, `novel_ngrams`, `uniformity`, `extractive_fragments` |
   | `sari.py` | `sari` |
   | `response.py` | `self_bleu`, `readability` |
   | `text.py` | shared helpers |

   All five modules move directly under `metrics/`, and `metrics/simple/` is deleted.
   `Uniformity.top_n` becomes a module constant.
4. **C8.** In SARI, use `text.ngrams`, and simplify `sari_ngram` to the single
   reference it is always called with. Keep the Apache-2.0 attribution.
5. Update the docstring of `metrics/__init__.py`: to add a metric, write a function and
   register it there. Update the imports in the tests. The fake metrics in the pipeline
   tests become one-liners such as `SimpleMetric("value", lambda row: {...})`.

Verify: the snapshot is identical, result names included.
`test_metric_names_are_unique` keeps guarding against duplicate names.

Size: about −170 lines, three files and one package fewer.

### Phase 5: A typed `Generation` instead of `Row`

1. Add the frozen dataclass `Generation(generation_id: str, context: str,
   response: str, reference: str | None = None, department: str | None = None)` to
   `data.py`. Add `to_generations(data)`, which converts `nan` to `None` and makes
   `generation_id` a string; this replaces the conversion added in Phase 1.
2. `SimpleMetric.compute` takes a `Generation`, and `JudgeMetric.compute(generation,
   llm)` returns a `float`. The pipeline builds every `MetricResult` in one helper, so
   `_for_generation` and `dataclasses.replace` go.
3. Remove `Row` and the five `*_COLUMN` constants. `data.py` keeps the column names as
   literals, plus `REQUIRED_COLUMNS` and `OPTIONAL_COLUMNS`.

Verify: the snapshot is identical, and ty now checks every field access in the metrics.

Size: about ±0 lines. This removes the untyped dict that caused B3 and B5.

### Phase 6 (optional, changes values): one NLP stack

Needs sign-off, see D3.

1. Use the spaCy pipeline that is already loaded for sentences (`doc.sents`), words
   (tokens that are not `is_punct` or `is_space`) and stopwords (`is_stop`) in
   self_bleu, readability, novel_ngrams and uniformity. This also fixes R4.
2. Compute the uniformity keywords with `Counter(...).most_common(UNIFORMITY_TOP_N)`
   over non-stopword tokens. Apart from ties, this gives the same keywords as RAKE
   (C9).
3. Remove `ensure_nltk_data`, `split_sentences` and `split_words`, and remove the
   dependencies `nltk` and `rake-nltk` with `uv remove`. Remove the notes on the NLTK
   download from `README.md` and the developer guide.

Verify: diff the snapshot, and explain the shift in values in `CHANGELOG.md` and the
developer guide.

Size: about −50 lines, two dependencies fewer, and no download on first use.

### Expected outcome

| | Now | After Phase 5 | After Phase 6 |
|---|---|---|---|
| Lines in the package | 2,184 | ≈ 1,800 | ≈ 1,750 |
| Modules (`.py`) | 28 | 19 | 19 |
| Packages | 7 | 4 | 4 |
| Bugs B1–B5 | open | fixed | fixed |

The tests shrink as well (about −80 lines), because protocol fakes become one-line
instances.

## 5. Decisions needed

- **D1. Where the public API ends.** This plan treats the individual metric classes,
  the module paths under `metrics/judge/` and `metrics/simple/`, `Row` and the
  `*_COLUMN` constants as internal: a search of the repository finds no imports of them
  outside the package and its tests. *Recommendation:* agree. Otherwise, Phases 3 and 4
  keep thin compatibility names, at a cost of about 40 lines.
- **D2. Placeholder format (B2).** The mock data only contains `[PERSOON-1]`. Which
  placeholders do real exports contain (for example `[LEEFTIJD-1]` or `[ZIEKENHUIS]`)?
  *Recommendation:* check the anonymisation spec of the real export before step 1.4.
- **D3. Phase 6 shifts four metrics once:** self_bleu, readability, novel_ngrams and
  uniformity. *Recommendation:* do it now, while the app is still in development and no
  history needs to stay comparable.

## 6. Deliberately left unchanged

- **Prompt texts** stay verbatim and whole per metric; they are not assembled from
  shared pieces. They define the metrics and are logged to MLflow as they are.
- **`ExportInfo` and `load_export`**, which accept files or a `DataFrame`, are public
  API. The in-memory path is meant for scoring a single generation.
- **`set_experiment`** keeps traces with patient data out of the repository.
- **The database schema** stays as is. That includes `reference_id`, which holds the
  `generation_id`, and the `_relation` and `index=True` conventions shared with
  `llm_evaluation`.
- **`GenerationSettings.max_tokens`** is not used by the current judges, but it is part
  of the documented settings.
- **Performance** is fine: on mock data the slowest metric, rouge, takes about 28 ms per
  generation. `extractive_fragments` grows with summary length times record length, so
  optimise it only if real records turn out to be slow.
