"""Team comparison and tournament-profile page."""

import plotly.express as px
import streamlit as st

from .shared import GREEN, GREY, RED, elo_hist, nations, page_header, radar, table, M

TEAM_TABS = {
    "Record": [
        "team_name",
        "group_letter",
        "group_rank",
        "mp",
        "w",
        "d",
        "l",
        "pen_wins",
        "gf",
        "ga",
        "gd",
        "cs",
        "group_pts",
        "elo",
        "status",
    ],
    "For (per match)": [
        "team_name",
        "mp",
        "possession_pct",
        "shots_pm",
        "shots_on_target_pm",
        "passes_pm",
        "pass_pct",
        "corners_pm",
        "tackles_pm",
        "tackle_pct",
        "clearances_pm",
        "blocks_pm",
        "fouls_pm",
        "yellow_pm",
    ],
    "Against (per match)": [
        "team_name",
        "mp",
        "shots_against_pm",
        "shots_on_target_against_pm",
        "passes_against_pm",
        "pass_pct_against",
        "corners_against_pm",
        "tackles_against_pm",
        "clearances_against_pm",
        "blocks_against_pm",
        "fouls_against_pm",
        "saves_pm",
    ],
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

    # Metric explorer: dotted median lines provide an easy reference for both axes.
    st.subheader("Metric explorer")
    a, b, c = st.columns(3)
    xl, yl = a.selectbox("X axis", list(TEAM_METRICS), index=2), b.selectbox(
        "Y axis", list(TEAM_METRICS), index=0
    )
    colour = c.selectbox("Colour by", ["status", "group_letter"])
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
    st.plotly_chart(fig, width="stretch")
    st.caption("Dotted lines are the median of all 48 nations.")

    # Team profile: compare percentile profiles and then trace Elo over matches.
    st.subheader("Team profile")
    c1, c2 = st.columns(2)
    names = sorted(nations["team_name"])
    t1 = c1.selectbox(
        "Team",
        names,
        index=names.index(nations.sort_values("elo").iloc[-1]["team_name"]),
    )
    t2 = c2.selectbox("Compare with", ["(none)"] + names)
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
        if t != "(none)"
    ]
    r, e = st.columns(2)
    r.plotly_chart(radar(traces, list(TEAM_RADAR)), width="stretch")
    r.caption(
        "Percentile among the 48 nations; 100 is best. Defensive metrics are inverted."
    )
    h = elo_hist[
        elo_hist["team_code"].isin(
            nations.loc[nations["team_name"].isin([t1, t2]), "nation_code"]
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
        title="Elo after each match",
        labels={"match_no": "Match number", "elo_after": "Elo"},
    )
    fig.add_hline(y=1500, line_dash="dot", line_color=GREY)
    fig.update_layout(height=420, legend_title=None)
    e.plotly_chart(fig, width="stretch")

    st.subheader("Team tables and filters")
    n = nations.copy()
    a, b = st.columns(2)
    groups = a.multiselect(
        "Groups",
        sorted(n["group_letter"].dropna().unique()),
        placeholder="All groups",
        key="team_group_filter",
    )
    status = b.multiselect(
        "Status",
        sorted(n["status"].unique()),
        placeholder="All",
        key="team_status_filter",
    )
    if groups:
        n = n[n["group_letter"].isin(groups)]
    if status:
        n = n[n["status"].isin(status)]

    for tab, (name, cols) in zip(st.tabs(list(TEAM_TABS)), TEAM_TABS.items()):
        with tab:
            table(
                (
                    n.sort_values(["group_letter", "group_rank"])
                    if name == "Record"
                    else n.sort_values("team_name")
                ),
                cols,
                height=520,
            )
    st.caption(
        "Group rank follows FIFA's order: points, head-to-head among tied teams, "
        "goal difference, goals scored. It matches ESPN's table for all 48 teams. "
        "Per-match stats cover finished matches only."
    )
