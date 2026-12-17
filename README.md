# umcu-ai-apps

[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

General repository for apps built by the UMC Utrecht AI team.

Email: datascience@umcutrecht.nl

## Apps

| App | Description | Entry point |
|---|---|---|
| **LLM Evaluatie Applicatie** | Dash app in which clinicians evaluate LLM-generated text against the context that was sent to the model: they annotate missing information, errors, trivial information and wording issues, and give a usability score (1–5). | `src/umcu_ai_apps/llm_evaluation/app.py` |
| **LLM Monitoring** (in development) | Pipeline that computes simple and LLM-as-a-judge metrics on an export (CLI, writes to MLflow and a database) or on generations posted to a FastAPI endpoint (writes only to the database), plus a monitoring dashboard that reports metrics and trends. | `src/umcu_ai_apps/llm_monitoring/pipeline/cli.py`, `src/umcu_ai_apps/llm_monitoring/pipeline/api.py` |

## Documentation

Full documentation (in Dutch) lives in [`docs/`](docs/) and is built with
[MkDocs](https://www.mkdocs.org/) + [Material](https://squidfunk.github.io/mkdocs-material/):

- [User guide](docs/user-guide/llm-evaluation.md): how to use the evaluation app
- [CLI tools](docs/developer-guide/cli.md): loading data, managing users, running locally

Preview the docs locally:

```bash
uvx --from "mkdocs<2" --with mkdocs-material mkdocs serve
```

Then open <http://localhost:8000>.

## Installation

Requires Python >= 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env_example .env
```

Set `DB_ENVIRONMENT` in `.env`:

- `DEBUG`: local SQLite database (`./sql_app.db`), no further configuration needed
- `ACC` / `PROD`: MS SQL Server, fill in the `DB_*` variables for that environment

The LLM monitoring app needs the optional `llm-monitoring` extra (MLflow, OpenAI, pandas
and the libraries and Dutch spaCy model used by the simple metrics).
A plain `uv sync` removes it again, so sync with the extra:

```bash
uv sync --extra llm-monitoring
```

and set `MLFLOW_TRACKING_URI` and `MLFLOW_EXPERIMENT_NAME` in `.env`. MLflow stores its
data in a SQLite file, e.g. `sqlite:////abs/path/mlflow.db`, and its artifacts and traces
in the folder `mlruns` next to that file. Keep the database outside the repository and
outside OneDrive: the traces contain patient data, and OneDrive makes SQLite read-only
while it syncs. An experiment keeps the artifact folder it was created with, so the
pipeline stops if the experiment exists with another folder; then choose a new
`MLFLOW_EXPERIMENT_NAME`. View the results with:

```bash
uv run mlflow ui --backend-store-uri sqlite:////abs/path/mlflow.db
```

See `docs/developer-guide/llm-monitoring-metrics.md` for the list of simple
metrics.

The LLM-as-a-judge metrics (`completeness`, `faithfulness` and `relevance`, each a
score from 0 to 1, and `medical_device_check`, the number of statements in which the
generated text gives clinical decision support) call Azure OpenAI: set `AZURE_OPENAI_ENDPOINT`,
`AZURE_OPENAI_API_KEY` and `OPENAI_API_VERSION` in `.env`. Without these the judge
metrics are skipped. Each judge metric sets its Azure deployment name in its
`GenerationSettings`. The judge calls run concurrently, at most
`MAX_CONCURRENT_JUDGE_CALLS` (in `pipeline.py`) at a time. The pipeline reads `.env`
from the directory it is started in, so run it from the repository root.

The pipeline can also run through a FastAPI app, which writes the results only to the
database (not to MLflow). `POST /runs` takes `project`, `model` and a list of
`generations` (`generation_id`, `context`, `response`, optional `reference` and
`department`) and returns the `monitoring_run_id`. Start it locally with:

```bash
uv run --extra llm-monitoring uvicorn umcu_ai_apps.llm_monitoring.pipeline.api:app
```

The interactive API docs are at http://localhost:8000/docs.

## Quick start (local)

```bash
# 1. Load the example evaluation data into the database (creates tables if needed)
uv run prep_llm_eval -p demo data/processed/llm_evaluation_data_example.csv

# 2. Give the local user access. Without Posit Connect the app sees the user as "No user"
uv run add_eval_user -p demo -d Cardiology -d Neurology "No user"

# 3. Start the app in debug mode on http://localhost:8017
uv run llm_eval_dash
```

To start over with an empty local database, delete `sql_app.db`.

## CLI tools

| Command | Purpose |
|---|---|
| `prep_llm_eval -p <project> <file.csv>` | Load evaluation data from a CSV. Existing `reference_id`s are skipped. |
| `add_eval_user -p <project> -d <department> [-d ...] <email>` | Grant a user access to a project and one or more departments. |
| `llm_eval_dash` | Run the Dash app locally (port 8017, debug mode). |

Users only see cases whose **project and department** both match one of their access
rules. Names are case-sensitive, and e-mail addresses must be entered in lower case.

The CSV needs the columns `reference_id`, `reference_description`, `department`,
`context_text`, `llm_response` and optionally `model`. See the
[CLI documentation](docs/developer-guide/cli.md) for details.

## Development

```bash
uv run ruff check .                                   # linting
uv run pytest tests/ --doctest-modules --cov=src      # tests
```

Both run in GitHub Actions on pull requests to `main`. Record changes in
[`CHANGELOG.md`](CHANGELOG.md).

## Deployment (Posit Connect)

The LLM evaluation app and the LLM monitoring API are deployed to Posit Connect
(`https://rsc.ds.umcutrecht.nl/`) with `rsconnect-python`, each as its own content
item with its own manifest:

| App | Manifest | `.env` variables |
|---|---|---|
| LLM evaluation (Dash) | `manifest_llm_eval.json` | `MANIFEST_FILE_LLM_EVAL`, `APP_ID_acc`, `APP_ID_prod`, `APP_NAME_acc`, `APP_NAME_prod` |
| LLM monitoring API (FastAPI) | `manifest_llm_monitoring_api.json` | `MANIFEST_FILE_LLM_MON_API`, `APP_ID_LLM_MON_API_acc`, `APP_ID_LLM_MON_API_prod`, `APP_NAME_LLM_MON_API_acc`, `APP_NAME_LLM_MON_API_prod` |

1. Fill in `PERSONAL_API_KEY` and the variables of the app in `.env`.
2. If dependencies or files changed, regenerate the manifest and choose the app
   (`LLM_EVAL` (1) or `LLM_MON_API` (2)):

    ```bash
    source write_manifest.sh
    ```

3. Load the variables into your shell and run the deploy script. It must be
   *sourced*, not executed:

    ```bash
    source .env
    source deploy.sh
    ```

    Choose the app (`LLM_EVAL` (1) or `LLM_MON_API` (2)), then `ACC` (1) or `PROD` (2).
    On a first deployment (empty `APP_ID_*`) a new app is created; store the returned
    app ID in `.env`.

`requirements.txt` is generated from `uv.lock` during deployment and is not kept in
version control; for the API it includes the `llm-monitoring` extra. On Posit Connect,
set `DB_ENVIRONMENT` and the `DB_*` variables as environment variables of the content
item, and for the API also `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` and
`OPENAI_API_VERSION` (without them the judge metrics are skipped).
