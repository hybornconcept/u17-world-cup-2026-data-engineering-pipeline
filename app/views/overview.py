"""Tournament overview page."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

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
)


def page_overview():
    """Render headline tournament totals and the main analytical summaries."""
    page_header("Tournament Overview")
    st.caption(
        f"{len(fm)} of {len(matches)} listed matches played · data through {fm['date'].max()} · source: ESPN match feeds + Wikipedia squads · refreshed daily"
    )
    goals = int(fm["home_score"].sum() + fm["away_score"].sum())

    # Headline metrics: summarize tournament progress at a glance.
    c = st.columns(5)
    c[0].metric(
        "Matches played",
        len(fm),
        f"{len(matches) - len(fm)} still to play",
        delta_color="off",
    )
    c[1].metric("Goals", goals)
    c[2].metric("Goals per match", f"{goals / len(fm):.2f}")
    c[3].metric("Penalty shootouts", int(fm["home_pens"].notna().sum()))
    c[4].metric(
        "Nations still alive",
        int(nations["status"].str.startswith(("Alive", "Champion")).sum()),
        "of 48",
        delta_color="off",
    )
    left, right = st.columns(2)

    # Golden Boot chart: reverse the rows so the leading players appear at the top.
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
        title="Golden Boot race (ties split by assists, then fewest minutes)",
        barmode="group",
        height=420,
        margin={"t": 50, "l": 10, "r": 10},
        legend={"orientation": "h", "y": -0.12},
    )
    left.plotly_chart(fig, width="stretch")

    # Goal timing chart: late goals are highlighted in red.
    fig = px.bar(
        timing,
        x="bin",
        y="goals",
        title="When goals are scored",
        color=timing["bin"].isin(["76-90", "90+"]),
        color_discrete_map={True: RED, False: GREEN},
    )
    fig.update_layout(
        showlegend=False,
        height=420,
        margin={"t": 50, "l": 10, "r": 10},
        xaxis_title="Minute (45+ and 90+ are stoppage time)",
        yaxis_title="Goals",
    )
    right.plotly_chart(fig, width="stretch")

    # Short insight cards are generated from the cleaned match and event tables.
    st.subheader("What the data says")
    ins = M.insights(matches, events, pms.assign(played=True), tms)
    for row in (ins[:3], ins[3:]):
        for col, (label, value, note) in zip(st.columns(3), row):
            col.metric(label, value, note, delta_color="off")
    left, right = st.columns(2)

    # Elo chart: show the strongest ten nations, ordered from lowest to highest
    # so that a horizontal bar chart reads naturally from bottom to top.
    e = nations.sort_values("elo", ascending=False).head(10).iloc[::-1]
    fig = px.bar(
        e,
        x="elo",
        y="team_name",
        orientation="h",
        title="Tournament Elo, top 10",
        color_discrete_sequence=[GREEN],
        text=e["elo"].round(0),
    )
    fig.update_layout(
        height=380,
        margin={"t": 50, "l": 10, "r": 10},
        xaxis={"range": [1450, e["elo"].max() + 30]},
        yaxis_title=None,
        xaxis_title="Elo (all teams start at 1500)",
    )
    left.plotly_chart(fig, width="stretch")
    nxt = matches[~matches["is_final"]].assign(
        Fixture=lambda d: d["home_team"] + " v " + d["away_team"],
        Kickoff=lambda d: d["kickoff"].str.replace("T", " ").str[:16] + " UTC",
    )
    right.subheader("Up next")
    right.dataframe(
        nxt[["Kickoff", "stage", "Fixture", "venue"]].rename(
            columns={"stage": "Stage", "venue": "Venue"}
        ),
        hide_index=True,
        width="stretch",
    )
