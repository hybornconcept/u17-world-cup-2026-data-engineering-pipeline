"""Team comparison and tournament-profile page."""

import plotly.express as px
import streamlit as st

from .helpers import team_comparison_candidates
from .shared import (
    GREEN,
    GREY,
    RED,
    elo_hist,
    nations,
    page_header,
    radar,
    section_header,
    table,
    M,
)

TEAM_TABS = {
    "Record": {
        "Standings": [
            "team_name",
            "group_letter",
            "group_rank",
            "group_pts",
            "status",
            "elo",
        ],
        "W-D-L": ["team_name", "mp", "w", "d", "l", "pen_wins"],
        "Scoring": ["team_name", "gf", "ga", "gd", "cs"],
    },
    "For (per match)": {
        "Attacking volume": [
            "team_name",
            "mp",
            "possession_pct",
            "shots_pm",
            "shots_on_target_pm",
            "passes_pm",
            "corners_pm",
        ],
        "Passing & tackling": [
            "team_name",
            "pass_pct",
            "tackles_pm",
            "tackle_pct",
            "fouls_pm",
        ],
        "Defensive work": [
            "team_name",
            "clearances_pm",
            "blocks_pm",
            "yellow_pm",
        ],
    },
    "Against (per match)": {
        "Conceded volume": [
            "team_name",
            "mp",
            "shots_against_pm",
            "shots_on_target_against_pm",
            "passes_against_pm",
            "corners_against_pm",
            "saves_pm",
        ],
        "Passing & tackling": [
            "team_name",
            "pass_pct_against",
            "tackles_against_pm",
            "fouls_against_pm",
            "yellow_against_pm",
        ],
        "Defensive work": [
            "team_name",
            "clearances_against_pm",
            "blocks_against_pm",
        ],
    },
}

TEAM_METRICS = {
    "Goals per match": "gf_pm",
    "Goals against per match": "ga_pm",
    "Shots per match": "shots_pm",
    "Shots on target per match": "shots_on_target_pm",
    "Shots against per match": "shots_against_pm",
    "Shots on target against per match": "shots_on_target_against_pm",
    "Possession %": "possession_pct",
    "Pass accuracy %": "pass_pct",
    "Passes per match": "passes_pm",
    "Tackles per match": "tackles_pm",
    "Clearances per match": "clearances_pm",
    "Fouls per match": "fouls_pm",
    "Goals per shot": "goals_per_shot",
    "Shot share %": "shot_share",
    "Elo": "elo",
}

TEAM_RADAR = {
    "Goals": "gf_pm",
    "Shots": "shots_pm",
    "On target": "shots_on_target_pm",
    "Possession": "possession_pct",
    "Pass accuracy": "pass_pct",
    "Tackles": "tackles_pm",
    "Goals against (inverted)": "ga_pm",
    "Shots against (inverted)": "shots_against_pm",
}


def page_teams():
    """Render team records, filters, metric comparisons, and Elo history."""
    page_header("Team Analysis")

    section_header("Team profile", "groups")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        names = sorted(nations["team_name"])
        default_team = nations.sort_values(
            "elo", ascending=False, na_position="last"
        ).iloc[0]["team_name"]
        t1 = c1.selectbox(
            "Team",
            names,
            index=names.index(default_team),
        )
        compare_names = team_comparison_candidates(nations, t1)
        if compare_names:
            t2 = c2.selectbox("Compare with", compare_names, index=0)
        else:
            t2 = None
            c2.info("No other teams are available to compare.")

    pc = M.percentiles(
        nations, list(TEAM_RADAR.values()), invert=("ga_pm", "shots_against_pm")
    )
    traces = [
        (
            pc.loc[pc["team_name"] == t, [f"pct_{c}" for c in TEAM_RADAR.values()]]
            .iloc[0]
            .fillna(0)
            .tolist(),
            t,
            col,
        )
        for t, col in ((t1, GREEN), (t2, RED))
        if t is not None
    ]
    r, e = st.columns(2)
    with r.container(border=True):
        section_header("Performance profile", "radar")
        st.plotly_chart(
            radar(traces, list(TEAM_RADAR)),
            width="stretch",
            config={"displayModeBar": False},
        )
        st.caption(
            "Percentile among the 48 nations; 100 is best. Defensive metrics are inverted."
        )

    h = elo_hist[
        elo_hist["team_code"].isin(
            nations.loc[
                nations["team_name"].isin(
                    [team for team in (t1, t2) if team is not None]
                ),
                "nation_code",
            ]
        )
    ].merge(
        nations[["nation_code", "team_name"]],
        left_on="team_code",
        right_on="nation_code",
    )
    h = h.sort_values("kickoff").assign(
        match_no=lambda d: d.groupby("team_name").cumcount() + 1
    )
    fig = px.line(
        h,
        x="match_no",
        y="elo_after",
        color="team_name",
        markers=True,
        hover_data=["stage", "opponent_code"],
        labels={"match_no": "Match number", "elo_after": "Elo"},
    )
    fig.add_hline(y=1500, line_dash="dot", line_color=GREY)
    fig.update_layout(height=420, legend_title=None)
    with e.container(border=True):
        section_header("Elo after each match", "query_stats")
        st.caption("The dotted line marks the tournament starting rating of 1,500.")
        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
        )

    with st.container(border=True):
        section_header("Metric explorer", "scatter_plot")
        st.caption("Dotted lines mark the median across all 48 nations.")
        a, b, c = st.columns(3)
        xl = a.selectbox("X axis", list(TEAM_METRICS), index=2)
        yl = b.selectbox("Y axis", list(TEAM_METRICS), index=0)
        colour = c.pills(
            "Colour by",
            ["status", "group_letter"],
            default="status",
            key="team_metric_colour",
            width="stretch",
        )
        x, y = TEAM_METRICS[xl], TEAM_METRICS[yl]
        fig = px.scatter(
            nations,
            x=x,
            y=y,
            color=colour,
            text="nation_code",
            hover_name="team_name",
            size="mp",
            size_max=18,
            labels={x: xl, y: yl},
        )
        fig.add_hline(y=nations[y].median(), line_dash="dot", line_color=GREY)
        fig.add_vline(x=nations[x].median(), line_dash="dot", line_color=GREY)
        fig.update_traces(textposition="top center")
        fig.update_layout(height=520, legend_title=None)
        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
        )

    n = nations.copy()
    with st.container(border=True):
        section_header("Team tables and filters", "table_view")
        a, b = st.columns(2)
        groups = a.multiselect(
            "Groups",
            sorted(n["group_letter"].dropna().unique()),
            placeholder="All groups",
            key="team_group_filter",
        )
        status = b.pills(
            "Status",
            sorted(n["status"].unique()),
            selection_mode="multi",
            format_func=lambda value: {
                "Alive - Quarter-finals": "Alive",
                "Out - Group stage": "Group exit",
                "Out - Round of 16": "R16 exit",
                "Out - Round of 32": "R32 exit",
            }.get(value, value),
            key="team_status_filter",
            width="stretch",
        )
        if groups:
            n = n[n["group_letter"].isin(groups)]
        if status:
            n = n[n["status"].isin(status)]

        for tab, (name, views) in zip(st.tabs(list(TEAM_TABS)), TEAM_TABS.items()):
            with tab:
                options = list(views)
                selected_view = st.pills(
                    "Table view",
                    options,
                    default=options[0],
                    key=f"team_table_view_{name}",
                    label_visibility="collapsed",
                    width="stretch",
                )
                rows = (
                    n.sort_values(["group_letter", "group_rank"])
                    if name == "Record" and selected_view == "Standings"
                    else n.sort_values("team_name")
                )
                table(
                    rows,
                    views[selected_view],
                    height=520,
                )
        st.caption(
            "Group rank follows FIFA's order: points, head-to-head among tied teams, "
            "goal difference, goals scored. It matches ESPN's table for all 48 teams. "
            "Per-match stats cover finished matches only."
        )
