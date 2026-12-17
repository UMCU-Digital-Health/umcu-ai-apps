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
    BAND_COLORS,
    BAND_ZONES,
    BASELINE_WINDOW,
    DEVIATION_THRESHOLD,
    ENVIRONMENTS,
    PROJECTS,
    compare_latest_run,
    deviation_bands,
    filter_results,
    find_deviations,
    get_metric_config,
    load_results,
    metric_help,
    y_axis_domain,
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
        help=metric_help(row["metric_name"]),
    )


def overview_introduction() -> None:
    """Explain the overview page to the developer on support duty."""
    threshold = f"{DEVIATION_THRESHOLD:g}%"
    weeks = BASELINE_WINDOW.days // 7
    st.markdown(
        "In één oogopslag zie je hier hoe alle LLM-tools presteren. Per tool "
        f"vergelijken we de **laatste monitoring run** met het **gemiddelde van de "
        f"{weeks} weken daarvoor**. Wijkt een metric meer dan **{threshold}** af, dan "
        "verschijnt die hieronder als waarschuwing."
    )
    with st.expander("Hoe lees ik dit overzicht?"):
        st.markdown(
            f"""
- :green[**Geen afwijkingen**]: alle metrics liggen binnen {threshold} van het
  gemiddelde. Er is niets te doen.
- :orange[**Afwijking**]: de metric staat erbij met de nieuwe waarde en de
  verandering in procenten. :green[Groen] is een verbetering, :red[rood] een
  verslechtering. Een verbetering kan ook wijzen op een verandering, zoals een
  nieuw model; kijk dus ook naar de groene afwijkingen.
- **Nog geen data**: voor deze tool zijn nog geen monitoring runs opgeslagen.

Beweeg met de muis over het vraagteken bij een metric voor uitleg over de metric.
Wil je weten wat er aan de hand is, open dan de pagina van de tool in de zijbalk:
daar zie je per afdeling het verloop over de tijd en de metadata van de laatste
run, zoals het model.

De waarden in dit overzicht zijn het gemiddelde over alle patiënten in de run.
"""
        )


def overview_page() -> None:
    """Show per project the metrics of the latest run that deviate more than 5%."""
    st.title("Overzicht")
    overview_introduction()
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
            latest = runs["created_at"].max().date()
            if deviations.empty:
                st.success(f"Geen afwijkingen in de laatste run ({latest}).")
                continue
            count = len(deviations)
            st.warning(
                f"{count} {'metric wijkt' if count == 1 else 'metrics wijken'} meer "
                f"dan {DEVIATION_THRESHOLD:g}% af in de laatste run ({latest}).",
                icon="⚠️",
            )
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
    in_range = in_range.assign(
        low=in_range["value"] - in_range["std"],
        high=in_range["value"] + in_range["std"],
    )
    average = in_range["value"].mean()
    y_min, y_max = y_axis_domain(
        pd.concat([in_range["value"], in_range["low"], in_range["high"]]),
        average,
        get_metric_config(metric).max_value,
    )
    # nice=False keeps the zoomed range; Altair would otherwise round it outwards,
    # often back to 0.
    y_scale = alt.Scale(domain=[y_min, y_max], zero=False, nice=False)
    base = alt.Chart(in_range).encode(
        x=alt.X("created_at:T", title="Datum monitoring run")
    )
    # clip=True: the spread can reach past the possible range of the metric.
    spread = base.mark_area(opacity=0.2, clip=True).encode(
        y=alt.Y("low:Q", scale=y_scale), y2="high:Q"
    )
    line = base.mark_line(point=True).encode(
        y=alt.Y("value:Q", title=metric, scale=y_scale),
        tooltip=[
            alt.Tooltip("created_at:T", title="Datum"),
            alt.Tooltip("value:Q", title="Gemiddelde", format=".3f"),
            alt.Tooltip("std:Q", title="Standaarddeviatie", format=".3f"),
        ],
    )
    chart = alt.LayerChart(layer=[spread, line])
    # st.altair_chart(add_deviation_bands(chart, average, y_min, y_max), width="stretch")
    # TODO add deviation bands back once the feature is ready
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


def add_deviation_bands(
    chart: alt.LayerChart, average: float, y_min: float, y_max: float
) -> alt.LayerChart:
    """Colour the background of a chart by the deviation from the period average.

    Within 5% of the average is green, 5-10% yellow and more than 10% red.

    Parameters
    ----------
    chart : alt.LayerChart
        Chart with the values on the y-axis.
    average : float
        Average value of the points in the selected period.
    y_min, y_max : float
        Limits of the y-axis of ``chart``.

    Returns
    -------
    alt.LayerChart
        The chart on top of the coloured bands, or the chart itself when there are
        no bands (no points, or an average of 0).
    """
    bands = deviation_bands(average, y_min, y_max)
    if bands.empty:
        return chart
    # Without an x encoding the rectangles span the full width of the chart.
    background = alt.Chart(bands, mark=alt.MarkDef(type="rect", opacity=0.15)).encode(
        y="y_start:Q",
        y2="y_end:Q",
        color=alt.Color(
            "zone:N",
            title=f"Afwijking van gemiddelde ({average:.3f})",
            scale=alt.Scale(domain=BAND_ZONES, range=BAND_COLORS),
        ),
    )
    return alt.LayerChart(layer=[background, chart])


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
