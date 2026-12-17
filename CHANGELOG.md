# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Added AGENTS.md with coding guidelines for AI coding agents
- Added scaffold for the llm_monitoring app: metric protocols, metric registry and pipeline (implementation follows during the hackathon)
- Added MLflow setup for the llm_monitoring pipeline with OpenAI autologging of traces, as optional `llm-monitoring` extra
- Added mock monitoring data (`monitoring_run.csv`, `metric_result.csv`) and its generator script for testing the monitoring dashboard, with daily runs from October to December 2026 and a switch from gpt-4o to gpt-4.1-mini on 1 December
- Added Streamlit monitoring dashboard with an overview of deviations per project and a page per project with the latest values, a trend chart and run metadata
- Added UMCU dark blue sidebar to the monitoring dashboard theme (`.streamlit/config.toml`)
- Added the ACC environment to the monitoring dashboard, which reads the `llm_monitoring` tables from the ACC database; `get_session_factory()` takes an optional database environment
- Added green, yellow and red background bands to the monitoring trend chart, showing the deviation (within 5%, 5-10%, more than 10%) from the average of the selected period
- The y-axis of the monitoring trend chart zooms in on the data of the selected period instead of always showing 0-1 or 0-100
- Added the spread over patients (mean ± one standard deviation) as a light band around the line in the monitoring trend chart
- Added a Dutch explanation of each metric to the hover help of the metric tiles in the monitoring dashboard
- Added a Dutch introduction to the monitoring overview page for the developer on support duty, and a warning per project with the number of deviating metrics and the date of the latest run
- Added `reference_id` (the patient a value was computed for) to the `metric_result` table and the mock data; the mock data now has 10 patients per monitoring run, each scored on all metrics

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
