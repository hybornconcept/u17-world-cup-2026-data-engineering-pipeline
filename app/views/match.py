"""Detailed match-centre page."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .shared import (
    GOLD,
    GREEN,
    GREY,
    RED,
    events,
    fm,
    page_header,
    pms,
    section_header,
    tms,
)

MATCH_STATS = [
    ("Possession %", "possession_pct"),
    ("Shots", "shots"),
    ("On target", "shots_on_target"),
    ("Passes", "passes"),
    ("Corners", "corners"),
    ("Fouls", "fouls"),
    ("Tackles", "tackles"),
    ("Clearances", "clearances"),
    ("Saves", "saves"),
]


def page_match():
    """Render match selection, event timeline, team comparison, and lineups."""
    page_header("Match Analysis")

    # Show the most recent match first in the selector.
    fm_sorted = fm.sort_values("kickoff", ascending=False)

    def label(r):
        # Include penalty-shootout information only when the match had one.
        pens = (
            f" (pens {int(r.home_pens)}-{int(r.away_pens)})"
            if pd.notna(r.home_pens)
            else ""
        )
        return f"{r.date} · {r.stage}{' ' + r.group_letter if pd.notna(r.group_letter) else ''} · {r.home_team} {int(r.home_score)}-{int(r.away_score)} {r.away_team}{pens}"

    labels = {r.match_id: label(r) for r in fm_sorted.itertuples()}
    with st.container(border=True):
        section_header("Select a match", "event")
        mid = st.selectbox("Match", list(labels), format_func=labels.get)
    m = fm[fm["match_id"] == mid].iloc[0]
    pens = (
        f" · {m['winner_code']} won {int(max(m['home_pens'], m['away_pens']))}-{int(min(m['home_pens'], m['away_pens']))} on penalties"
        if pd.notna(m["home_pens"])
        else ""
    )
    with st.container(border=True):
        a, b, c = st.columns([2, 1, 2], vertical_alignment="center")
        a.metric(
            "Home",
            m["home_team"],
            f"{int(m['home_score'])} goals",
            delta_color="off",
            border=True,
        )
        b.metric(
            "Final score",
            f"{int(m['home_score'])} – {int(m['away_score'])}",
            delta_color="off",
            border=True,
        )
        c.metric(
            "Away",
            m["away_team"],
            f"{int(m['away_score'])} goals",
            delta_color="off",
            border=True,
        )
        st.caption(
            f"{m['stage']} · {m['venue']}{f' · attendance {int(m.attendance):,}' if pd.notna(m['attendance']) else ''}{pens}"
        )

    # Event timeline: keep only match events that are useful in the visual.
    ev = events[
        (events["match_id"] == mid)
        & events["type"].isin(
            [
                "Goal",
                "Penalty goal",
                "Own goal",
                "Yellow card",
                "Red card",
                "Penalty missed",
                "Penalty saved",
            ]
        )
    ].copy()
    ev["x"] = ev["minute"] + ev["extra"].fillna(0) * 0.35

    # Home events appear above the midpoint and away events below it.
    ev["y"] = np.where(ev["team_code"] == m["home_code"], 1, -1)
    sym = {
        "Goal": ("circle", GREEN, 16),
        "Penalty goal": ("circle", GREEN, 16),
        "Own goal": ("circle", RED, 16),
        "Yellow card": ("square", GOLD, 11),
        "Red card": ("square", RED, 11),
        "Penalty missed": ("x", GREY, 12),
        "Penalty saved": ("x", GREY, 12),
    }
    fig = go.Figure()
    for t, (s, col, size) in sym.items():
        d = ev[ev["type"] == t]
        if len(d):
            fig.add_trace(
                go.Scatter(
                    x=d["x"],
                    y=d["y"],
                    mode="markers+text",
                    name=t,
                    marker={"symbol": s, "color": col, "size": size},
                    text=d["player_name"].fillna("").str.split().str[-1].fillna(""),
                    textposition="top center",
                    customdata=d["minute_label"],
                    hovertemplate="%{customdata} %{text}<extra>" + t + "</extra>",
                )
            )
    fig.add_vline(x=45.5, line_dash="dot", line_color=GREY)
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=300,
        yaxis={
            "tickvals": [1, -1],
            "ticktext": [m["home_code"], m["away_code"]],
            "range": [-2, 2],
            "zeroline": True,
        },
        xaxis={
            "title": "Minute",
            "range": [0, max(95, ev["x"].max() + 3 if len(ev) else 95)],
        },
        legend={"orientation": "h", "y": -0.3},
        margin={"t": 10},
    )
    with st.container(border=True):
        section_header("Match timeline", "timeline")
        st.caption("Home-team events appear above the line; away-team events below.")
        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
        )

    # Team comparison: calculate a 100% stacked share for each metric.
    t = tms[tms["match_id"] == mid].set_index("team_code")
    if {m["home_code"], m["away_code"]} <= set(t.index):
        h, w = t.loc[m["home_code"]], t.loc[m["away_code"]]
        rows = [(n, h[c], w[c]) for n, c in MATCH_STATS] + [
            (
                "Pass accuracy %",
                100 * h["passes_completed"] / h["passes"],
                100 * w["passes_completed"] / w["passes"],
            )
        ]
        fig = go.Figure()
        for side, idx, col in ((m["home_team"], 1, GREEN), (m["away_team"], 2, RED)):
            share = [r[idx] / max(r[1] + r[2], 1e-9) * 100 for r in rows]
            fig.add_trace(
                go.Bar(
                    y=[r[0] for r in rows],
                    x=share,
                    name=side,
                    orientation="h",
                    marker_color=col,
                    text=[f"{r[idx]:.0f}" for r in rows],
                    textposition="inside",
                )
            )
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            barmode="stack",
            height=420,
            yaxis={"autorange": "reversed"},
            xaxis={"visible": False},
            legend={"orientation": "h", "y": -0.05},
            margin={"t": 10},
        )
        with st.container(border=True):
            section_header("Team statistics comparison", "bar_chart")
            st.caption(
                "Bar lengths show each team's share of the combined metric; labels show raw values."
            )
            st.plotly_chart(
                fig,
                width="stretch",
                config={"displayModeBar": False},
            )

    # Lineups: starters are sorted before substitutes within each team table.
    section_header("Lineups and player stats", "groups")
    lp = pms[pms["match_id"] == mid].sort_values(
        ["is_starter", "minutes"], ascending=False
    )
    for col, code, name in zip(
        st.columns(2),
        (m["home_code"], m["away_code"]),
        (m["home_team"], m["away_team"]),
    ):
        lineup = lp[lp["team_code"] == code][
            [
                "player_name",
                "is_starter",
                "minutes",
                "goals",
                "assists",
                "shots",
                "yellow",
                "red",
            ]
        ].rename(
            columns={
                "player_name": "Player",
                "is_starter": "Start",
                "minutes": "Min",
                "goals": "G",
                "assists": "A",
                "shots": "Sh",
                "yellow": "Y",
                "red": "R",
            }
        )
        lineup["Start"] = lineup["Start"].map(
            lambda starter: ["Starter"] if starter else ["Sub"]
        )
        with col.container(border=True):
            st.subheader(name, icon=":material/flag:", anchor=False)
            st.dataframe(
                lineup,
                hide_index=True,
                width="stretch",
                column_config={
                    "Player": st.column_config.TextColumn(
                        "Player", pinned=True, width="medium"
                    ),
                    "Start": st.column_config.MultiselectColumn(
                        "Role",
                        options=["Starter", "Sub"],
                        color=["green", "gray"],
                        width="small",
                    ),
                    "Min": st.column_config.ProgressColumn(
                        "Minutes",
                        min_value=0,
                        max_value=max(90, int(m["end_minute"])),
                        format="%.0f",
                        width="small",
                    ),
                    "G": st.column_config.NumberColumn("G", width="small"),
                    "A": st.column_config.NumberColumn("A", width="small"),
                    "Sh": st.column_config.NumberColumn("Sh", width="small"),
                    "Y": st.column_config.NumberColumn("Y", width="small"),
                    "R": st.column_config.NumberColumn("R", width="small"),
                },
            )
