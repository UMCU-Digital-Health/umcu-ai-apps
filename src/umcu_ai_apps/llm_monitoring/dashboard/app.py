"""Streamlit monitoring dashboard: an overview page plus one page per project.

Run with ``uv run streamlit run src/umcu_ai_apps/llm_monitoring/dashboard/app.py``.
"""

import logging
from collections.abc import Callable

import altair as alt
import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from umcu_ai_apps.config import configure_logging
from umcu_ai_apps.llm_monitoring.dashboard.data import (
    ALL_DEPARTMENTS,
    ENVIRONMENTS,
    PROJECTS,
    compare_latest_run,
    filter_results,
    find_deviations,
    get_metric_config,
    load_results,
)

logger = logging.getLogger(__name__)
configure_logging()


# The database gets new runs over time, so the cache expires instead of living for
# the whole session.
# @st.cache_data(ttl="1h")
def cached_results(environment: str) -> pd.DataFrame:
    """Load the results once per environment, see ``load_results``."""
    logger.info("Loading results from environment %s", environment)
    return load_results(environment)


def select_results(environment: str) -> pd.DataFrame | None:
    """Load the results, or show a warning when the environment is unavailable.

    Parameters
    ----------
    environment : str
        Selected environment.

    Returns
    -------
    pd.DataFrame | None
        The results, or None when the environment is not available.
    """
    try:
        return cached_results(environment)
    except NotImplementedError as error:
        st.warning(str(error))
        return None
    except SQLAlchemyError as error:
        # Only the log gets the details, because they can contain the host name.
        logger.exception(error)
        st.error(f"Kan de data van {environment} niet ophalen uit de database.")
        return None


def show_metric(row: pd.Series) -> None:
    """Show one metric value with its change against the baseline.

    Parameters
    ----------
    row : pd.Series
        Row of ``compare_latest_run``.
    """
    config = get_metric_config(row["metric_name"])
    st.metric(
        label=row["metric_name"],
        value=f"{row['value']:.2f}",
        delta=None if pd.isna(row["pct_change"]) else f"{row['pct_change']:+.1f}%",
        delta_color="normal" if config.higher_is_better else "inverse",
        help="Verandering ten opzichte van het gemiddelde van de twee weken ervoor.",
    )


def overview_page() -> None:
    """Show per project the metrics of the latest run that deviate more than 5%."""
    st.title("Overzicht")
    environment = st.selectbox("Omgeving", ENVIRONMENTS, key="overview_environment")
    logger.info("Selected environment: %s", environment)
    results = select_results(environment)
    if results is None:
        return
    columns = st.columns(2)
    for i, project in enumerate(PROJECTS):
        with columns[i % 2].container(border=True):
            st.subheader(project.capitalize())
            runs = filter_results(results, project)
            if runs.empty:
                st.caption("Nog geen data.")
                continue
            deviations = find_deviations(runs)
            if deviations.empty:
                st.success("Geen afwijkingen!")
            for _, row in deviations.iterrows():
                show_metric(row)


def project_page(project: str) -> None:
    """Show the latest values, a trend chart and run metadata for one project.

    Parameters
    ----------
    project : str
        Project to show.
    """
    st.title(project.capitalize())
    # The filters below also apply to the tiles (except for the date), so the tiles
    # are filled afterwards.
    st.divider()
    tiles = st.container()
    st.divider()
    env_col, dept_col, metric_col, date_col = st.columns(4)
    environment = env_col.selectbox("Omgeving", ENVIRONMENTS, key=f"{project}_env")
    results = select_results(environment)
    if results is None:
        return
    in_project = results[results["project"] == project]
    department = dept_col.selectbox(
        "Afdeling",
        [ALL_DEPARTMENTS, *sorted(in_project["department"].unique())],
        key=f"{project}_department",
    )
    runs = filter_results(results, project, department)
    if runs.empty:
        st.info("Nog geen data voor dit project.")
        return

    with tiles:
        st.caption(f"Metrics from the latest run ({runs['created_at'].max().date()}):")
        comparison = compare_latest_run(runs)
        for column, (_, row) in zip(
            st.columns(len(comparison)), comparison.iterrows(), strict=True
        ):
            with column:
                show_metric(row)

    metric = metric_col.selectbox(
        "Metric", sorted(runs["metric_name"].unique()), key=f"{project}_metric"
    )
    assert metric is not None
    first, last = runs["created_at"].min().date(), runs["created_at"].max().date()
    dates = date_col.date_input(
        "Periode",
        value=(first, last),
        min_value=first,
        max_value=last,
        key=f"{project}_dates",
    )
    # While the user is picking a range only the start date is set; keep the full
    # period until the range is complete.
    start, end = dates if len(dates) == 2 else (first, last)
    in_range = runs[
        (runs["metric_name"] == metric)
        & (runs["created_at"].dt.date >= start)
        & (runs["created_at"].dt.date <= end)
    ]
    chart = alt.Chart(in_range, mark=alt.MarkDef(type="line", point=True)).encode(
        x=alt.X("created_at:T", title="Datum monitoring run"),
        y=alt.Y(
            "value:Q",
            title=metric,
            scale=alt.Scale(domain=[0, get_metric_config(metric).max_value]),
        ),
        tooltip=["created_at:T", alt.Tooltip("value:Q", format=".3f")],
    )
    st.altair_chart(chart, width="stretch")

    st.subheader("Metadata laatste run")
    latest = runs.loc[runs["created_at"].idxmax()]
    st.table(
        pd.DataFrame(
            {
                "Model": [latest["model"]],
                "Monitoring run": [latest["monitoring_run_id"]],
                "MLflow run": [latest["mlflow_run_id"]],
                "Datum": [latest["created_at"]],
            }
        )
    )


def make_project_page(project: str) -> Callable[[], None]:
    """Bind a project to ``project_page``, because ``st.Page`` takes no arguments.

    Parameters
    ----------
    project : str
        Project the page shows.

    Returns
    -------
    Callable[[], None]
        Page function for ``st.Page``.
    """

    def page() -> None:
        project_page(project)

    return page


def main() -> None:
    """Build the navigation and run the selected page."""
    logging.basicConfig(level=logging.INFO)
    st.set_page_config(page_title="LLM Monitoring", layout="wide")
    pages = [st.Page(overview_page, title="Overzicht", default=True)] + [
        st.Page(make_project_page(p), title=p.capitalize(), url_path=p)
        for p in PROJECTS
    ]
    navigation = st.navigation(pages, position="hidden")
    st.sidebar.title("LLM Monitoring Dashboard")
    st.sidebar.divider()
    for page in pages:
        st.sidebar.page_link(page)
    navigation.run()


main()
