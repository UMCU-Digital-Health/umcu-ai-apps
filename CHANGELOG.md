# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Added AGENTS.md with coding guidelines for AI coding agents
- Added scaffold for the llm_monitoring app: metric protocols, metric registry and pipeline (implementation follows during the hackathon)
- Added MLflow setup for the llm_monitoring pipeline with OpenAI autologging of traces, as optional `llm-monitoring` extra
- Added Azure OpenAI client for the llm_monitoring judge metrics, configured via `AZURE_OPENAI_*` variables in `.env`
- Added pydantic-settings for the llm_monitoring configuration (Azure OpenAI and MLflow), so missing or invalid variables are reported at startup
- Added loading of the llm_monitoring export (patient records and generated letters from the eval pipeline) into one row per generation, with required columns `generation_id`, `context` and `response` and optional column `reference`; pandas added to the `llm-monitoring` extra. An export can come from files (batch) or from a DataFrame in memory (e.g. a single generation), and is checked for missing or empty required values and duplicate `generation_id`s
- Added a selection of the simple (lexical) metrics of the automatic_evaluation_clinical_summary notebook to the llm_monitoring pipeline: BLEU, Self-BLEU, chrF++, ROUGE-1/2/L, SARI, coverage/density/compression, novel n-grams, uniformity and readability, computed per generation without aggregation. Novel n-grams ignore punctuation and readability uses the Dutch Flesch-Douma formula; redundant or unsuitable notebook metrics (METEOR, NIST, JS divergence, abstractivity, redundancy, MTLD, distinct-n) are left out, see the developer guide
- `department` of a llm_monitoring metric result is now optional, and a result can be linked to a single generation via `generation_id`, stored as `reference_id` in the `metric_result` table
- The llm_monitoring export keeps `department` as optional column, so simple metric results are stored with the department of their generation
- Added sacrebleu, rouge-metric, spacy, spacy-syllables and the `nl_core_news_sm` model to the `llm-monitoring` extra. The simple metrics do all text processing with spaCy instead of NLTK and RAKE, so nothing is downloaded at runtime, and use the small spaCy model instead of `nl_core_news_lg` (~550 MB) because no metric uses word vectors
- Simple and judge metrics score one generation (`score`) and `run_pipeline` loops over the generations of the export and the metrics, instead of each metric looping in its own `compute`; the completeness judge metric follows this too
- Implemented `write_to_database` for the llm_monitoring pipeline: a monitoring run and its metric results are stored in one transaction; the MLflow run id is optional
- Added the completeness, faithfulness and relevance judge metrics for llm_monitoring: the judge scores a generated summary against its source text from 0 to 1 and gives a brief justification, one score per generation
- The llm_monitoring judge metrics run asynchronously: `LLMClient.complete` and `JudgeMetric.compute` are coroutines, and `run_pipeline` runs the judge calls concurrently, at most `MAX_CONCURRENT_JUDGE_CALLS` (10) at a time
- Added the `medical_device_check` judge metric for llm_monitoring: the judge lists the statements in which a generated text gives clinical decision support (suggesting a diagnosis, treatment or other clinical action, or judging prognosis or care) beyond what the patient record documents; the result is the number of such statements, 0 meaning the text only documents
- Added the simple metrics `response_length` (words in the generated document), `placeholders` (anonymisation placeholders such as `[PERSOON-1]` in the generated document) and `novel_numbers` (percentage of distinct numbers and dates in the generated document that are not in the patient record) to llm_monitoring
- Implemented `write_to_mlflow` for the llm_monitoring pipeline: per metric the mean over all generations is logged as `<metric>_mean`, all values as the table `metric_results.json`, and the prompt template and settings of each judge metric under `judges/<metric>/`
- Added a FastAPI app for the llm_monitoring pipeline (`POST /runs` in `llm_monitoring/pipeline/api.py`) that computes the metrics on posted generations and writes them only to the database, not to MLflow; `run_pipeline` got a `log_to_mlflow` option and returns the id of the stored monitoring run
- The llm_monitoring MLflow artifacts and traces are stored in the folder `mlruns` next to the SQLite tracking database instead of `./mlruns` in the working directory (the repository); the pipeline stops if the experiment already exists with another artifact folder, and the MLflow writer test no longer writes to `./mlruns`
- `deploy.sh` and `write_manifest.sh` can deploy the LLM monitoring API (FastAPI) to Posit Connect as a separate content item, with its own manifest `manifest_llm_monitoring_api.json` and `.env` variables

## [1.1.6] - 2026-10-29

### Fixed
- JavaScript callbacks were not loaded correctly because Dash still looked in the old dash folder.

## [1.1.5] - 2026-10-21

### Changed
- Renamed folder dash/ to dashboard/ to prevent package errors regarding the dash package


## [1.1.4] - 2026-10-14

### Added
- Added a workflow for publishing the docs to GitHub Pages

## [1.1.3] - 2026-10-13

### Added
- Added documentation as mkdocs to help users with the dashboard
- Added developer documentation for the CLI tools (docs/developer-guide/cli.md)

### Changed
- Updated README with quick start, CLI overview, development and deployment instructions

### Removed
- Removed datasetcard and modelcard since this is not applicable to this repo
## [1.1.2] - 2026-10-09

### Changed
- Changed the size of the model name from 10 to 50
- Increased the max size of the csv ready to be loaded into the database via cli. 
- Fixed the new line showing in the llm_evaluation app
- Made the height of the textboxes adjustable by the user.
- Created a production environment

## [1.1.1] - 2026-10-07

### Changed
- Updated files needed for deployment (write_manifest, deploy, manifest files etc.)
- requirements.txt is no longer kept in version control, but created and removed during deployment based on uv.lock
- Updated logging for posit connect

### Added
- Added dependency for MS SQL server now that we have a working service account
- Updated other dependencies

## [1.1.0] - 2026-09-16

### Added
- Added authorization for users based on project and department combination(s)
- Added a new command (add_eval_user) to add new users to the DB

### Changed
- Only read (and create) the user when the dashboard initially loads, subsequent functions read it from the state

## [1.0.0] - 2026-08-28

### Added
- Added the MVP of the llm evaluation app


## [0.1.0] - 2026-08-26

### Added
- Created project and repository
