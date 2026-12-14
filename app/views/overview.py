"""Tournament overview page."""

from datetime import datetime, timezone

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import TOURNAMENT_END

from .helpers import alive_nation_count, tournament_has_ended
from .shared import (
    GREEN,
    GREY,
    RED,
    events,
    fm,
    matches,
    nations,
    players,
    pms,
    timing,
    tms,
    M,
    page_header,
    section_header,
)

KPI_HEIGHT = 112
CHART_HEIGHT = 350
STAGE_COLORS = {
    "Group stage": "blue",
    "Round of 32": "violet",
    "Round of 16": "orange",
    "Quarter-finals": "red",
    "Semi-finals": "red",
    "Third-place play-off": "gray",
    "Final": "green",
}


def page_overview():
    """Render headline tournament totals and the main analytical summaries."""
    page_header("Tournament Overview")
    tournament_finished = tournament_has_ended(
        TOURNAMENT_END, datetime.now(timezone.utc).date()
    )
    unconfirmed_matches = int((~matches["is_final"]).sum())
    st.caption(
        f"{len(fm)} of {len(matches)} listed matches played · data through {fm['date'].max()} · source: ESPN match feeds + Wikipedia squads · refreshed daily"
    )
    goals = int(fm["home_score"].sum() + fm["away_score"].sum())

    metrics = [
        (
            "Matches played",
            len(fm),
            (
                f"{unconfirmed_matches} results unconfirmed"
                if tournament_finished
                else f"{len(matches) - len(fm)} still to play"
            ),
            ":material/sports_soccer:",
        ),
        ("Goals", goals, None, ":material/sports_score:"),
        ("Goals per match", f"{goals / len(fm):.2f}", None, ":material/leaderboard:"),
        (
            "Penalty shootouts",
            int(fm["home_pens"].notna().sum()),
            None,
            ":material/sports:",
        ),
        (
            "Nations still alive",
            alive_nation_count(nations["status"], tournament_finished),
            "of 48",
            ":material/flag:",
        ),
    ]
    for col, (label, value, delta, icon) in zip(st.columns(5), metrics):
        col.metric(
            label,
            value,
            delta,
            delta_color="off",
            icon=icon,
            border=True,
            height=KPI_HEIGHT,
        )

    if tournament_finished and unconfirmed_matches:
        st.warning(
            f"The tournament ended on {TOURNAMENT_END}, but the data source still "
            f"marks {unconfirmed_matches} matches as unconfirmed. Their results "
            "are not reflected in the dashboard yet."
        )

    left, right = st.columns(2)

    top = (
        players.sort_values(
            ["goals", "assists", "minutes"], ascending=[False, False, True]
        )
        .head(10)
        .iloc[::-1]
    )
    lbl = top["player_name"] + " (" + top["team_code"] + ")"
    fig = go.Figure(
        [
            go.Bar(
                y=lbl, x=top["goals"], name="Goals", orientation="h", marker_color=GREEN
            ),
            go.Bar(
                y=lbl,
                x=top["assists"],
                name="Assists",
                orientation="h",
                marker_color=GREY,
            ),
        ]
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        barmode="group",
        height=CHART_HEIGHT,
        margin={"t": 12, "l": 10, "r": 10, "b": 12},
        legend={"orientation": "h", "y": 1.08, "x": 0},
    )
    with left.container(border=True):
        section_header("Golden Boot race", "emoji_events")
        st.caption("Ties are split by assists, then fewest minutes.")
        st.plotly_chart(
            fig,
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
        )

    fig = px.bar(
        timing,
        x="bin",
        y="goals",
        color=timing["bin"].isin(["76-90", "90+"]),
        color_discrete_map={True: RED, False: GREEN},
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        height=CHART_HEIGHT,
        margin={"t": 12, "l": 10, "r": 10, "b": 12},
        xaxis_title="Minute (45+ and 90+ are stoppage time)",
        yaxis_title="Goals",
    )
    with right.container(border=True):
        section_header("When goals are scored", "schedule")
        st.caption("Late goals (76th minute onward) are highlighted.")
        st.plotly_chart(
            fig,
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
        )

    section_header("Tournament insights", "insights")
    ins = M.insights(matches, events, pms.assign(played=True), tms)
    for start in range(0, len(ins), 3):
        row = ins[start : start + 3]
        for col, (label, value, note) in zip(st.columns(3), row):
            with col.container(border=True):
                st.metric(label, value, delta_color="off")
                st.caption(note)

    left, right = st.columns(2)

    e = nations.sort_values("elo", ascending=False).head(10).iloc[::-1]
    fig = px.bar(
        e,
        x="elo",
        y="team_name",
        orientation="h",
        color_discrete_sequence=[GREEN],
        text=e["elo"].round(0),
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=CHART_HEIGHT,
        margin={"t": 12, "l": 10, "r": 10, "b": 12},
        xaxis={"range": [1450, e["elo"].max() + 30]},
        yaxis_title=None,
        xaxis_title="Elo (all teams start at 1500)",
    )
    with left.container(border=True):
        section_header("Tournament Elo", "query_stats")
        st.caption("Top 10 nations, ordered from lowest to highest rating.")
        st.plotly_chart(
            fig,
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
        )

    nxt = matches[~matches["is_final"]].assign(
        Fixture=lambda d: d["home_team"] + " v " + d["away_team"],
        Kickoff=lambda d: d["kickoff"].str.replace("T", " ").str[:16] + " UTC",
        Stage=lambda d: d["stage"].map(lambda stage: [stage] if stage else []),
        Venue=lambda d: d["venue"],
    )
    if tournament_finished:
        nxt = nxt.iloc[0:0]
    stage_options = sorted({stage[0] for stage in nxt["Stage"] if stage})
    with right.container(border=True):
        title, count = st.columns([4, 1], vertical_alignment="center")
        title.subheader(
            "Upcoming fixtures",
            icon=":material/calendar_month:",
            anchor=False,
        )
        count.badge(f"{len(nxt)} fixtures", color="gray")
        st.caption("Kickoff times are shown in UTC.")
        st.dataframe(
            nxt[["Kickoff", "Stage", "Fixture", "Venue"]],
            hide_index=True,
            width="stretch",
            column_config={
                "Kickoff": st.column_config.TextColumn(
                    "Kickoff", width="small"
                ),
                "Stage": st.column_config.MultiselectColumn(
                    "Stage",
                    options=stage_options,
                    color=[STAGE_COLORS.get(stage, "gray") for stage in stage_options],
                    width="small",
                ),
                "Fixture": st.column_config.TextColumn(
                    "Fixture", pinned=True, width="medium"
                ),
                "Venue": st.column_config.TextColumn("Venue", width="small"),
            },
        )
