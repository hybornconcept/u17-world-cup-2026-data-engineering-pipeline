"""Shared dashboard configuration, data loading, and reusable chart helpers."""

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account
from streamlit.errors import StreamlitSecretNotFoundError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src import metrics as M  # noqa: E402

CLEAN = ROOT / "data" / "clean"
TABLES = {
    "matches",
    "nations",
    "players",
    "events",
    "team_match_stats",
    "player_match_stats",
    "goal_timing",
    "elo_history",
    "data_quality",
}

AUTHOR, REPO = (
    "HYBORN",
    "https://github.com/hybornconcept/u17-world-cup-2026-data-engineering-pipeline",
)

GREEN, RED, GREY, GOLD = "#1F7A4D", "#C8553D", "#8A948E", "#E0A82E"

PAGE_ICONS = {
    "Tournament Overview": "space_dashboard",
    "Team Analysis": "groups",
    "Player Scouting": "person_search",
    "Match Analysis": "sports_soccer",
    "Data and Methodology": "menu_book",
}


def _bigquery_settings():
    try:
        configured = "bigquery" in st.secrets
    except StreamlitSecretNotFoundError:
        return None
    if not configured:
        return None
    settings = st.secrets["bigquery"]
    return (
        settings["project_id"],
        settings["dataset"],
        dict(settings["credentials"]),
    )


@st.cache_data(ttl=900)
def load(name):
    """Load a cleaned table from BigQuery, falling back to committed Parquet."""
    if name not in TABLES:
        raise ValueError(f"Unknown dashboard table: {name}")

    settings = _bigquery_settings()
    if settings:
        project_id, dataset, credentials_info = settings
        credentials = service_account.Credentials.from_service_account_info(
            credentials_info
        )
        client = bigquery.Client(project=project_id, credentials=credentials)
        table = client.get_table(f"{project_id}.{dataset}.{name}")
        return client.list_rows(table).to_dataframe()

    p = CLEAN / f"{name}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


def refresh():
    """Refresh the shared table references after each scheduled app rerun."""
    global matches, nations, players, events, tms, pms, timing, elo_hist, dq, fm
    matches, nations, players, events = (
        load("matches"),
        load("nations"),
        load("players"),
        load("events"),
    )
    tms, pms, timing, elo_hist, dq = (
        load("team_match_stats"),
        load("player_match_stats"),
        load("goal_timing"),
        load("elo_history"),
        load("data_quality"),
    )
    fm = matches[matches["is_final"]] if not matches.empty else matches


BIGQUERY_ENABLED = _bigquery_settings() is not None
refresh()

COL = {
    "team_name": ("Nation", None),
    "player_name": ("Player", None),
    "nation": ("Nation", None),
    "position_group": ("Pos", None),
    "club": ("Club", None),
    "status": ("Status", None),
    "group_letter": ("Grp", None),
    "group_rank": ("Rk", "%d"),
    "age": ("Age", "%.1f"),
    "mp": ("MP", "%d"),
    "starts": ("Starts", "%d"),
    "minutes": ("Min", "%d"),
    "w": ("W", "%d"),
    "d": ("D", "%d"),
    "l": ("L", "%d"),
    "pen_wins": ("Pens W", "%d"),
    "gf": ("GF", "%d"),
    "ga": ("GA", "%d"),
    "gd": ("GD", "%+d"),
    "cs": ("CS", "%d"),
    "group_pts": ("Grp Pts", "%d"),
    "elo": ("Elo", "%.0f"),
    "goals": ("Gls", "%d"),
    "assists": ("Ast", "%d"),
    "g_a": ("G+A", "%d"),
    "npg": ("G-PK", "%d"),
    "pk": ("PK", "%d"),
    "pk_att": ("PKatt", "%d"),
    "yellow": ("CrdY", "%d"),
    "red": ("CrdR", "%d"),
    "goals_90": ("Gls/90", "%.2f"),
    "assists_90": ("Ast/90", "%.2f"),
    "g_a_90": ("G+A/90", "%.2f"),
    "npg_90": ("G-PK/90", "%.2f"),
    "shots": ("Sh", "%d"),
    "sot": ("SoT", "%d"),
    "sot_pct": ("SoT%", "%.0f"),
    "shots_90": ("Sh/90", "%.2f"),
    "sot_90": ("SoT/90", "%.2f"),
    "goals_per_shot": ("G/Sh", "%.2f"),
    "goals_per_sot": ("G/SoT", "%.2f"),
    "fouls": ("Fls", "%d"),
    "fouled": ("Fld", "%d"),
    "offsides": ("Off", "%d"),
    "own_goals": ("OG", "%d"),
    "fouls_90": ("Fls/90", "%.2f"),
    "fouled_90": ("Fld/90", "%.2f"),
    "sota": ("SoTA", "%d"),
    "saves": ("Saves", "%d"),
    "save_pct": ("Save%", "%.0f"),
    "ga_90": ("GA/90", "%.2f"),
    "cs_pct": ("CS%", "%.0f"),
    "possession_pct": ("Poss%", "%.1f"),
    "shots_pm": ("Sh", "%.1f"),
    "shots_on_target_pm": ("SoT", "%.1f"),
    "passes_pm": ("Passes", "%.0f"),
    "pass_pct": ("Pass%", "%.0f"),
    "corners_pm": ("Corners", "%.1f"),
    "tackles_pm": ("Tkl", "%.1f"),
    "tackle_pct": ("Tkl%", "%.0f"),
    "clearances_pm": ("Clr", "%.1f"),
    "blocks_pm": ("Blk", "%.1f"),
    "fouls_pm": ("Fls", "%.1f"),
    "yellow_pm": ("CrdY", "%.2f"),
    "saves_pm": ("Saves", "%.1f"),
    "shots_against_pm": ("Sh", "%.1f"),
    "shots_on_target_against_pm": ("SoT", "%.1f"),
    "passes_against_pm": ("Passes", "%.0f"),
    "pass_pct_against": ("Pass%", "%.0f"),
    "corners_against_pm": ("Corners", "%.1f"),
    "tackles_against_pm": ("Tkl", "%.1f"),
    "clearances_against_pm": ("Clr", "%.1f"),
    "blocks_against_pm": ("Blk", "%.1f"),
    "fouls_against_pm": ("Fls", "%.1f"),
    "yellow_against_pm": ("CrdY", "%.2f"),
    "saves_against_pm": ("Saves", "%.1f"),
}

PILL_COLUMNS = {"position_group", "status", "group_letter"}
PERCENT_COLUMNS = {
    "cs_pct",
    "pass_pct",
    "pass_pct_against",
    "possession_pct",
    "save_pct",
    "sot_pct",
    "tackle_pct",
}
PILL_PALETTE = ("blue", "violet", "orange", "green", "red", "gray")


def _pill_color(column, value, index):
    if column == "position_group":
        return {
            "GK": "blue",
            "DF": "green",
            "MF": "violet",
            "FW": "orange",
        }.get(value, "gray")
    if column == "status":
        if value.startswith("Alive") or value == "Champion":
            return "green"
        return "gray"
    return PILL_PALETTE[index % len(PILL_PALETTE)]


def table(df, cols, height=None, **extra):
    """Render a consistently formatted table with chips and progress bars."""
    display = df[cols].copy()
    cfg = {}
    for column in cols:
        if column in PILL_COLUMNS:
            options = sorted(display[column].dropna().astype(str).unique())
            display[column] = display[column].map(
                lambda value: [str(value)] if pd.notna(value) else []
            )
            cfg[column] = st.column_config.MultiselectColumn(
                COL[column][0],
                options=options,
                width="small",
                color=[
                    _pill_color(column, value, index)
                    for index, value in enumerate(options)
                ],
            )
        elif column in PERCENT_COLUMNS:
            cfg[column] = st.column_config.ProgressColumn(
                COL[column][0],
                min_value=0,
                max_value=100,
                format="%.0f%%",
                width="small",
            )
        elif column in COL:
            cfg[column] = (
                st.column_config.NumberColumn(
                    COL[column][0],
                    format=COL[column][1],
                    width="small",
                )
                if COL[column][1]
                else st.column_config.TextColumn(
                    COL[column][0],
                    width=(
                        "medium"
                        if column in {"player_name", "team_name", "club"}
                        else "small"
                    ),
                )
            )

    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        column_config={**cfg, **extra},
        height=height,
    )


def page_header(title):
    """Render a consistent title with the tournament mark on its left."""
    logo, heading = st.columns([1, 8], vertical_alignment="center")
    logo.image(str(ROOT / "images" / "u17.png"), width=110)
    icon = PAGE_ICONS.get(title, "analytics")
    heading.title(title, icon=f":material/{icon}:")


def section_header(title, icon):
    """Render a section heading with a consistent Material icon."""
    st.subheader(title, icon=f":material/{icon}:", anchor=False)


def radar(traces, labels):
    """Create a percentile radar chart and close each trace around the polygon."""
    fig = go.Figure()
    for vals, name, color in traces:
        fig.add_trace(
            go.Scatterpolar(
                r=[*vals, vals[0]],
                theta=[*labels, labels[0]],
                name=name,
                fill="toself",
                line_color=color,
                opacity=0.6,
            )
        )
    fig.update_layout(
        polar={
            "bgcolor": "#F5F7F6",
            "angularaxis": {
                "gridcolor": "#C4CDC7",
                "tickfont": {"color": "#E7EDF5"},
            },
            "radialaxis": {
                "range": [0, 100],
                "tickvals": [25, 50, 75, 100],
                "gridcolor": "#C4CDC7",
                "tickfont": {"color": "#26332B"},
            },
        },
        hoverlabel={
            "bgcolor": "#FFFFFF",
            "bordercolor": "#48594E",
            "font": {"color": "#1D2922"},
        },
        font={"color": "#E7EDF5"},
        height=420,
        margin={"t": 30, "b": 30, "l": 60, "r": 60},
        legend={
            "orientation": "h",
            "y": -0.1,
            "font": {"color": "#E7EDF5"},
        },
    )
    return fig
