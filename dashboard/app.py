"""Professional Streamlit dashboard for aggregate visitor analytics."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(
    os.environ.get("VISITOR_ANALYTICS_ROOT", Path(__file__).resolve().parents[1])
).resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data import (  # noqa: E402
    DashboardDataError,
    RunArtifacts,
    aggregate_traffic,
    demographic_template_csv,
    discover_runs,
    filter_events,
    format_elapsed,
    load_demographics,
    load_events,
    peak_periods,
    synthetic_nationality_data,
)
from dashboard.video import ensure_browser_video  # noqa: E402

GOLD = "#D6B36A"
NAVY = "#071829"
TEAL = "#25B7A5"
BLUE = "#4F8CFF"
CORAL = "#FF8066"
GRID = "rgba(150, 170, 190, 0.15)"


def _configure_page() -> None:
    st.set_page_config(
        page_title="Sun Group Visitor Intelligence",
        page_icon="◉",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        :root { color-scheme: dark; }
        [data-testid="stAppViewContainer"] {
            background: radial-gradient(circle at 88% 2%, #163b50 0, #071829 32%, #05111e 76%);
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0b2135 0%, #071829 100%);
            border-right: 1px solid rgba(214, 179, 106, .22);
        }
        .block-container { max-width: 1480px; padding-top: 1.4rem; padding-bottom: 3rem; }
        h1, h2, h3 { letter-spacing: -0.02em; }
        [data-testid="stMetric"] {
            background: linear-gradient(145deg, rgba(19, 49, 70, .94), rgba(8, 28, 44, .96));
            border: 1px solid rgba(124, 157, 181, .22);
            border-radius: 14px;
            padding: 1rem 1.05rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, .16);
        }
        [data-testid="stMetricLabel"] { color: #b7c8d6; }
        [data-testid="stMetricValue"] { color: #f6f8fa; }
        .hero {
            padding: 1.25rem 1.35rem;
            border-radius: 18px;
            background: linear-gradient(105deg, rgba(16, 55, 76, .98), rgba(8, 29, 45, .92));
            border: 1px solid rgba(214, 179, 106, .28);
            margin-bottom: 1.1rem;
        }
        .hero-kicker { color: #D6B36A; font-weight: 700; letter-spacing: .14em; font-size: .82rem; }
        .hero-title { color: #ffffff; font-weight: 720; font-size: 2rem; margin: .2rem 0 .25rem; }
        .hero-copy { color: #bdccd7; font-size: 1rem; }
        .status-row { display: flex; flex-wrap: wrap; gap: .55rem; margin: .4rem 0 1rem; }
        .status-chip { border-radius: 999px; padding: .28rem .68rem; font-size: .78rem; font-weight: 650; }
        .measured { background: rgba(37,183,165,.14); color: #62ddcc; border: 1px solid rgba(37,183,165,.32); }
        .estimated { background: rgba(79,140,255,.14); color: #8eb4ff; border: 1px solid rgba(79,140,255,.30); }
        .unavailable { background: rgba(150,164,176,.12); color: #b5c0c9; border: 1px solid rgba(150,164,176,.24); }
        .synthetic { background: rgba(214,179,106,.13); color: #e5c98c; border: 1px solid rgba(214,179,106,.30); }
        .data-note { color: #9fb1bf; font-size: .82rem; margin-top: -.5rem; }
        [data-testid="stDataFrame"] { border: 1px solid rgba(124,157,181,.18); border-radius: 12px; }
        .stTabs [data-baseweb="tab-list"] { gap: .35rem; }
        .stTabs [data-baseweb="tab"] { border-radius: 9px 9px 0 0; padding: .55rem .9rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _plot_layout(figure: go.Figure, height: int = 380) -> go.Figure:
    figure.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=55, b=25),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#C7D3DC", size=13),
        title_font=dict(color="#F4F7F9", size=18),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
        hoverlabel=dict(bgcolor="#102c42", font_color="#ffffff"),
    )
    return figure


def _run_label(run: RunArtifacts) -> str:
    processed = int(run.performance.get("processed_frames", 0))
    return f"{run.source_id} · {processed:,} frames"


def _status_legend() -> None:
    st.markdown(
        """
        <div class="status-row">
          <span class="status-chip measured">Measured</span>
          <span class="status-chip estimated">Estimated</span>
          <span class="status-chip unavailable">Unavailable</span>
          <span class="status-chip synthetic">Synthetic demo</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _header(run: RunArtifacts) -> None:
    st.markdown(
        f"""
        <div class="hero">
          <div class="hero-kicker">SUN GROUP · IT DEPARTMENT</div>
          <div class="hero-title">Visitor Intelligence Dashboard</div>
          <div class="hero-copy">Camera / source: {run.source_id} · privacy-conscious aggregate analytics</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _status_legend()


def _sidebar(runs: list[RunArtifacts]) -> tuple[RunArtifacts, int, tuple[float, float], bool, object | None, bool]:
    st.sidebar.markdown("### Analytics controls")
    source_ids = sorted({run.source_id for run in runs})
    selected_source = st.sidebar.selectbox(
        "Camera / source",
        options=source_ids,
    )
    source_runs = [run for run in runs if run.source_id == selected_source]
    selected_index = st.sidebar.selectbox(
        "Video / processing run",
        options=range(len(source_runs)),
        format_func=lambda index: _run_label(source_runs[index]),
    )
    run = source_runs[int(selected_index)]
    interval = st.sidebar.selectbox(
        "Aggregation interval",
        options=(1, 5, 15, 60),
        format_func=lambda value: f"{value} minute" + ("" if value == 1 else "s"),
    )
    duration = max(0.1, run.processed_duration_seconds)
    step = 0.1 if duration < 60 else 1.0
    selected_range = st.sidebar.slider(
        "Source time range",
        min_value=0.0,
        max_value=float(duration),
        value=(0.0, float(duration)),
        step=step,
        format="%.1f s",
    )
    st.sidebar.caption(
        f"Processed window: {format_elapsed(duration)} · interval uses source timestamps"
    )
    st.sidebar.markdown("---")
    st.sidebar.markdown("### Demographic data")
    uploaded = st.sidebar.file_uploader(
        "Authorized aggregate CSV",
        type=("csv",),
        help="No facial images, biometric templates, or track-linked nationality data.",
    )
    authorized = st.sidebar.checkbox(
        "I confirm the uploaded aggregate data is authorized",
        value=False,
        disabled=uploaded is None,
    )
    show_synthetic = st.sidebar.toggle(
        "Show synthetic nationality demo",
        value=False,
        help="Dashboard-only data; never associated with people in the video.",
    )
    st.sidebar.download_button(
        "Download demographic CSV template",
        data=demographic_template_csv(),
        file_name="demographic_aggregate_template.csv",
        mime="text/csv",
        width="stretch",
    )
    return run, int(interval), selected_range, show_synthetic, uploaded, authorized


def _quality_notice(run: RunArtifacts) -> None:
    ratio = run.completion_ratio
    if ratio is not None and ratio < 0.999:
        processed = int(run.performance.get("processed_frames", 0))
        total = int(run.metadata.get("frame_count", 0))
        st.warning(
            f"Partial processing run: {processed:,} of {total:,} frames "
            f"({ratio:.1%}). Metrics describe only the processed window."
        )
    if "provisional" in run.run_id.lower() or "youtube" in run.source_id.lower():
        st.info(
            "Counting geometry is provisional. Entry/exit values demonstrate the prototype "
            "and must not be treated as validated business KPIs until the line and ROI are calibrated."
        )


def _metric_section(run: RunArtifacts, filtered_events: pd.DataFrame) -> None:
    traffic = run.traffic
    entries = int((filtered_events["direction"] == "entry").sum())
    exits = int((filtered_events["direction"] == "exit").sum())
    current_visible = int(traffic.get("current_visible_people", 0))
    peak_visible = int(traffic.get("peak_visible_people", 0))
    estimated = traffic.get("estimated_occupancy")
    columns = st.columns(5)
    columns[0].metric("Entries", f"{entries:,}", help="Measured directed line-crossing events")
    columns[1].metric("Exits", f"{exits:,}", help="Measured directed line-crossing events")
    columns[2].metric(
        "Current visible",
        f"{current_visible:,}",
        help="Measured tracked people in the primary ROI at the final processed frame",
    )
    columns[3].metric(
        "Peak visible",
        f"{peak_visible:,}",
        help="Maximum measured tracked people in the primary ROI",
    )
    columns[4].metric(
        "Estimated occupancy",
        "Unavailable" if estimated is None else f"{int(estimated):,}",
        help="Requires configured initial occupancy plus complete entry/exit coverage",
    )
    st.markdown(
        '<div class="data-note">Entries, exits and visible occupancy are measured model outputs. '
        "Estimated occupancy remains unavailable when initial occupancy is not configured.</div>",
        unsafe_allow_html=True,
    )


def _overview(
    run: RunArtifacts,
    events: pd.DataFrame,
    aggregated: pd.DataFrame,
    interval_minutes: int,
) -> None:
    left, right = st.columns((1.7, 1), gap="large")
    with left:
        traffic_figure = px.bar(
            aggregated,
            x="interval_label",
            y=["entry_count", "exit_count"],
            barmode="group",
            color_discrete_map={"entry_count": TEAL, "exit_count": CORAL},
            labels={
                "interval_label": "Source time",
                "value": "Crossing events",
                "variable": "Direction",
            },
            title=f"Visitor traffic over time · {interval_minutes}-minute intervals",
        )
        traffic_figure.for_each_trace(
            lambda trace: trace.update(
                name="Entries" if trace.name == "entry_count" else "Exits"
            )
        )
        st.plotly_chart(_plot_layout(traffic_figure), width="stretch")
    with right:
        traffic = run.traffic
        current = int(traffic.get("current_visible_people", 0))
        peak = max(1, int(traffic.get("peak_visible_people", 0)))
        gauge = go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=current,
                title={"text": "Current visible occupancy", "font": {"size": 17}},
                number={"font": {"color": "#F5F8FA", "size": 38}},
                gauge={
                    "axis": {"range": [0, peak], "tickcolor": "#9DB1C0"},
                    "bar": {"color": TEAL},
                    "bgcolor": "rgba(255,255,255,.04)",
                    "bordercolor": "rgba(214,179,106,.25)",
                    "steps": [
                        {"range": [0, peak * 0.7], "color": "rgba(79,140,255,.12)"},
                        {"range": [peak * 0.7, peak], "color": "rgba(255,128,102,.16)"},
                    ],
                    "threshold": {
                        "line": {"color": GOLD, "width": 3},
                        "thickness": 0.8,
                        "value": peak,
                    },
                },
            )
        )
        gauge.update_layout(
            height=380,
            margin=dict(l=25, r=25, t=70, b=20),
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#C7D3DC"),
        )
        st.plotly_chart(gauge, width="stretch")

    trends, peaks = st.columns((1.45, 1), gap="large")
    with trends:
        trend_figure = go.Figure()
        trend_figure.add_trace(
            go.Scatter(
                x=aggregated["interval_label"],
                y=aggregated["entry_count"],
                name="Entry trend",
                mode="lines+markers",
                line=dict(color=TEAL, width=3),
            )
        )
        trend_figure.add_trace(
            go.Scatter(
                x=aggregated["interval_label"],
                y=aggregated["exit_count"],
                name="Exit trend",
                mode="lines+markers",
                line=dict(color=CORAL, width=3),
            )
        )
        trend_figure.update_layout(title="Entry and exit trends")
        trend_figure.update_xaxes(title="Source time")
        trend_figure.update_yaxes(title="Crossing events", rangemode="tozero")
        st.plotly_chart(_plot_layout(trend_figure, 340), width="stretch")
    with peaks:
        st.markdown("### Peak traffic periods")
        peak_frame = peak_periods(aggregated)
        if peak_frame.empty:
            st.info("No crossing events in the selected time range.")
        else:
            display = peak_frame.rename(
                columns={
                    "interval_label": "Start",
                    "entry_count": "Entry",
                    "exit_count": "Exit",
                    "total_traffic": "Total",
                    "flow_rate_per_minute": "Flow/min",
                }
            )
            st.dataframe(
                display,
                hide_index=True,
                width="stretch",
                column_config={"Flow/min": st.column_config.NumberColumn(format="%.2f")},
            )
        summary_peak = run.traffic.get("peak_interval")
        if summary_peak:
            st.caption(
                "Run-level peak: "
                f"{format_elapsed(float(summary_peak['start_seconds']))}–"
                f"{format_elapsed(float(summary_peak['end_seconds']))} · "
                f"{int(summary_peak['crossing_events'])} crossing events"
            )

    st.caption(
        f"Measured events in selected range: {len(events):,}. "
        "Counts are crossing events and do not establish globally unique visitors."
    )


def _demographic_chart(frame: pd.DataFrame, dimension: str, title: str) -> None:
    subset = frame.loc[frame["dimension"] == dimension].copy()
    if subset.empty:
        st.info(f"{title}: unavailable — no authorized aggregate data supplied.")
        return
    status = ", ".join(sorted(set(subset["status"])))
    source = ", ".join(sorted(set(subset["source"])))
    if dimension == "nationality":
        figure = px.pie(
            subset,
            names="category",
            values="count",
            hole=0.55,
            title=title,
            color_discrete_sequence=[GOLD, TEAL, BLUE, CORAL, "#8A7BEF", "#7E93A5"],
        )
    else:
        figure = px.bar(
            subset,
            x="category",
            y="count",
            title=title,
            color="category",
            color_discrete_sequence=[BLUE, TEAL, GOLD, CORAL, "#8A7BEF", "#7E93A5"],
        )
        figure.update_layout(showlegend=False)
    st.plotly_chart(_plot_layout(figure, 360), width="stretch")
    st.caption(f"Status: {status.upper()} · Source: {source}")


def _demographics(uploaded: object | None, authorized: bool, show_synthetic: bool) -> None:
    st.markdown("### Demographic research")
    st.caption(
        "Only authorized aggregate sources are accepted. Nationality is never inferred from CCTV appearance."
    )
    external = pd.DataFrame(
        columns=["dimension", "category", "count", "status", "source"]
    )
    if uploaded is not None and authorized:
        try:
            external = load_demographics(uploaded)  # type: ignore[arg-type]
            st.success("Authorized aggregate demographic file loaded.")
        except DashboardDataError as exc:
            st.error(str(exc))
    elif uploaded is not None:
        st.warning("Confirm authorization in the sidebar before demographic data is used.")

    age_column, nationality_column = st.columns(2, gap="large")
    with age_column:
        _demographic_chart(external, "age_group", "Age-group distribution")
        if external.loc[external["dimension"] == "age_group"].empty:
            st.markdown(
                '<span class="status-chip unavailable">Unavailable</span>',
                unsafe_allow_html=True,
            )
    with nationality_column:
        nationality = external.loc[external["dimension"] == "nationality"]
        if not nationality.empty:
            _demographic_chart(external, "nationality", "Nationality distribution")
        elif show_synthetic:
            synthetic = synthetic_nationality_data()
            _demographic_chart(synthetic, "nationality", "Nationality distribution · synthetic demo")
            st.warning(
                "Synthetic dashboard demonstration only. These values are not measured and are not linked to video subjects."
            )
        else:
            _demographic_chart(external, "nationality", "Nationality distribution")
            st.markdown(
                '<span class="status-chip unavailable">Unavailable</span>',
                unsafe_allow_html=True,
            )


def _video_and_export(
    run: RunArtifacts, filtered_events: pd.DataFrame, aggregated: pd.DataFrame
) -> None:
    video_column, export_column = st.columns((1.65, 1), gap="large")
    with video_column:
        st.markdown("### Annotated video")
        if run.video_path is None:
            st.info("Annotated video is unavailable for this run.")
        else:
            with st.spinner("Preparing browser-compatible video…"):
                browser_video = ensure_browser_video(
                    run.video_path, PROJECT_ROOT / "outputs/.dashboard_cache"
                )
            if browser_video.error:
                st.warning(
                    "H.264 conversion was unavailable; attempting the original MP4. "
                    f"Details: {browser_video.error}"
                )
            st.video(str(browser_video.path), format="video/mp4")
            st.caption(
                f"{browser_video.path.name} · temporary track IDs · provisional counting geometry"
            )
    with export_column:
        st.markdown("### CSV export")
        st.download_button(
            "Download filtered crossing events",
            data=filtered_events.to_csv(index=False).encode("utf-8"),
            file_name=f"{run.run_id}_filtered_crossing_events.csv",
            mime="text/csv",
            width="stretch",
        )
        st.download_button(
            "Download aggregated traffic",
            data=aggregated.to_csv(index=False).encode("utf-8"),
            file_name=f"{run.run_id}_traffic_intervals.csv",
            mime="text/csv",
            width="stretch",
        )
        st.markdown("### Data availability")
        availability = pd.DataFrame(
            [
                ("Crossing events", "Measured", run.events_path is not None),
                ("Visible occupancy", "Measured", True),
                (
                    "Estimated occupancy",
                    "Estimated",
                    run.traffic.get("estimated_occupancy") is not None,
                ),
                ("Age groups", "Authorized external / estimated", False),
                ("Nationality", "Authorized external or synthetic", False),
                ("Annotated video", "Measured visualization", run.video_path is not None),
            ],
            columns=["Dataset", "Classification", "Available"],
        )
        st.dataframe(availability, hide_index=True, width="stretch")


def _run_details(run: RunArtifacts) -> None:
    metadata, performance = st.columns(2, gap="large")
    with metadata:
        st.markdown("### Source metadata")
        st.json(run.metadata)
    with performance:
        st.markdown("### Processing performance")
        st.json(run.performance)
    st.markdown("### Metric semantics")
    st.json(run.summary.get("semantics", {}))
    st.caption(
        "No detection, tracking, counting, or demographic accuracy is claimed without appropriate ground truth."
    )


def main() -> None:
    _configure_page()
    runs = discover_runs(PROJECT_ROOT / "outputs")
    if not runs:
        st.markdown(
            "<div class='hero'><div class='hero-kicker'>SUN GROUP · IT DEPARTMENT</div>"
            "<div class='hero-title'>Visitor Intelligence Dashboard</div></div>",
            unsafe_allow_html=True,
        )
        st.warning("No analytics summaries were found in the outputs directory.")
        st.code(
            "python -m visitor_analytics.cli process "
            "--config configs/youtube_airport.yaml --max-frames 300"
        )
        return

    run, interval, selected_range, show_synthetic, uploaded, authorized = _sidebar(runs)
    _header(run)
    _quality_notice(run)
    try:
        events = load_events(run.events_path)
        filtered = filter_events(events, *selected_range)
        aggregated = aggregate_traffic(events, interval, *selected_range)
    except DashboardDataError as exc:
        st.error(f"Analytics artifact error: {exc}")
        return

    _metric_section(run, filtered)
    overview, demographics, video_export, details = st.tabs(
        ("Overview", "Demographics", "Video & export", "Run details")
    )
    with overview:
        _overview(run, filtered, aggregated, interval)
    with demographics:
        _demographics(uploaded, authorized, show_synthetic)
    with video_export:
        _video_and_export(run, filtered, aggregated)
    with details:
        _run_details(run)


if __name__ == "__main__":
    main()

