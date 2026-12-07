"""Player rankings, scouting reports, and prospect visualisations."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from .shared import (
    GOLD,
    GREEN,
    GREY,
    RED,
    M,
    page_header,
    players,
    pms,
    radar,
    table,
)

PLAYER_TABS = {
    "Standard": [
        "player_name",
        "nation",
        "position_group",
        "age",
        "club",
        "mp",
        "starts",
        "minutes",
        "goals",
        "assists",
        "g_a",
        "npg",
        "pk",
        "pk_att",
        "yellow",
        "red",
        "goals_90",
        "assists_90",
        "g_a_90",
        "npg_90",
    ],
    "Shooting": [
        "player_name",
        "nation",
        "position_group",
        "minutes",
        "goals",
        "shots",
        "sot",
        "sot_pct",
        "shots_90",
        "sot_90",
        "goals_per_shot",
        "goals_per_sot",
        "pk",
        "pk_att",
    ],
    "Goalkeeping": [
        "player_name",
        "nation",
        "mp",
        "starts",
        "minutes",
        "ga",
        "ga_90",
        "sota",
        "saves",
        "save_pct",
        "cs",
        "cs_pct",
    ],
    "Misc": [
        "player_name",
        "nation",
        "position_group",
        "minutes",
        "yellow",
        "red",
        "fouls",
        "fouled",
        "offsides",
        "own_goals",
        "fouls_90",
        "fouled_90",
    ],
}

# Radar labels are presentation names; values are the matching data columns.
OUT_RADAR = {
    "Goals": "goals_90",
    "Assists": "assists_90",
    "Shots": "shots_90",
    "Shots on target": "sot_90",
    "Shot accuracy": "sot_pct",
    "Fouls drawn": "fouled_90",
    "Fouls committed (inverted)": "fouls_90",
}

GK_RADAR = {
    "Save %": "save_pct",
    "Saves": "saves_90",
    "Goals against (inverted)": "ga_90",
    "Clean sheets %": "cs_pct",
}

OUTFIELD_BUTTERFLY_METRICS = (
    ("Starts / appearances", "start_pct", "{:.0f}%", False),
    ("Starter minutes share", "starter_minutes_pct", "{:.0f}%", False),
    ("Non-penalty goals / 90", "npg_90", "{:.2f}", False),
    ("Assists / 90", "assists_90", "{:.2f}", False),
    ("Fouls drawn / 90", "fouled_90", "{:.2f}", False),
    ("Fouls committed / 90", "fouls_90", "{:.2f}", True),
)

GK_BUTTERFLY_METRICS = (
    ("Starts / appearances", "start_pct", "{:.0f}%", False),
    ("Starter minutes share", "starter_minutes_pct", "{:.0f}%", False),
    ("Save percentage", "save_pct", "{:.0f}%", False),
    ("Saves / 90", "saves_90", "{:.2f}", False),
    ("Goals conceded / 90", "ga_90", "{:.2f}", True),
    ("Clean-sheet percentage", "cs_pct", "{:.0f}%", False),
)


def butterfly_chart(primary, comparison, percentiles, metric_definitions):
    """Build a mirrored bar chart with actual values and position percentiles."""
    fig = go.Figure()
    labels = [label for label, _, _, _ in metric_definitions]

    for player_id, row, name, colour, direction in (primary, comparison):
        actual_values = []
        percentile_values = []
        for _, column, value_format, _ in metric_definitions:
            value = row[column]
            actual_values.append(
                value_format.format(float(value)) if pd.notna(value) else "N/A"
            )
            rank = percentiles.loc[player_id, f"pct_{column}"]
            percentile_values.append(
                float(rank) if pd.notna(rank) else 0.0
            )
        customdata = [
            [f"{rank:.0f}" if rank else "N/A", value]
            for rank, value in zip(percentile_values, actual_values)
        ]
        fig.add_trace(
            go.Bar(
                x=[direction * rank for rank in percentile_values],
                y=labels,
                name=name,
                orientation="h",
                marker_color=colour,
                text=actual_values,
                textposition="outside",
                cliponaxis=False,
                customdata=customdata,
                hovertemplate=(
                    "%{y}<br>Value: %{customdata[1]}"
                    "<br>Position percentile: %{customdata[0]}"
                    "<extra>%{fullData.name}</extra>"
                ),
            )
        )
    fig.update_layout(
        height=460,
        margin={"t": 20, "b": 60, "l": 5, "r": 5},
        legend={"orientation": "h", "y": -0.2},
        barmode="overlay",
        bargap=0.22,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(
        range=[-125, 125],
        tickvals=[-100, -50, 0, 50, 100],
        ticktext=["100", "50", "0", "50", "100"],
        title_text="Position percentile",
        zeroline=True,
        zerolinewidth=2,
    )
    fig.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=labels)
    return fig


def _render_player_analysis(p, q, mins):
    """Render scouting comparisons, prospect chart, and player detail tables."""
    st.subheader("Head-to-head scouting profile")
    q = q.sort_values(["g_a", "minutes"], ascending=[False, True])
    lab = {
        row.player_id: (f"{row.player_name} ({row.nation}, {row.position_group})")
        for row in q.itertuples()
    }

    c1, c2 = st.columns(2)
    pid = c1.selectbox("Player", list(lab), format_func=lab.get)
    me = q[q["player_id"] == pid].iloc[0]
    compare_ids = q.loc[
        (q["position_group"] == me["position_group"])
        & (q["player_id"] != pid),
        "player_id",
    ].tolist()
    other = c2.selectbox(
        "Compare with",
        [None, *compare_ids],
        format_func=lambda player_id: (
            "(none)" if player_id is None else lab[player_id]
        ),
    )

    metrics_map = GK_RADAR if me["position_group"] == "GK" else OUT_RADAR
    peers = p[
        (p["position_group"] == me["position_group"])
        & ((p["minutes"] >= mins) | p["player_id"].isin([pid, other]))
    ]
    pc = M.percentiles(
        peers,
        list(metrics_map.values()),
        invert=("fouls_90", "ga_90"),
    ).set_index("player_id")
    cols = [f"pct_{c}" for c in metrics_map.values()]
    traces = [
        (
            pc.loc[player_id, cols].astype(float).fillna(0).tolist(),
            lab[player_id].split(" (")[0],
            colour,
        )
        for player_id, colour in ((pid, GREEN), (other, RED))
        if player_id is not None
    ]

    r, d = st.columns(2)
    r.plotly_chart(radar(traces, list(metrics_map)), width="stretch")
    r.caption(
        f"Percentile vs {len(peers)} {me['position_group']} players "
        "with enough minutes; 100 is best."
    )
    metric_definitions = (
        GK_BUTTERFLY_METRICS
        if me["position_group"] == "GK"
        else OUTFIELD_BUTTERFLY_METRICS
    )
    if other is None:
        d.info("Select a player in “Compare with” to see the butterfly comparison.")
    else:
        metric_columns = [column for _, column, _, _ in metric_definitions]
        lower_is_better = [
            column
            for _, column, _, invert in metric_definitions
            if invert
        ]
        profile_percentiles = M.percentiles(
            peers,
            metric_columns,
            invert=lower_is_better,
        ).set_index("player_id")
        compared = q[q["player_id"] == other].iloc[0]
        d.plotly_chart(
            butterfly_chart(
                (pid, me, lab[pid], GREEN, -1),
                (other, compared, lab[other], RED, 1),
                profile_percentiles,
                metric_definitions,
            ),
            width="stretch",
        )
        caption = (
            "Bars show position-group percentiles; labels show raw tournament "
            "values. Starts and starter minutes describe role, not quality."
        )
        if me["position_group"] == "GK":
            caption += " Lower goals conceded scores higher."
        else:
            caption += " Lower fouls committed scores higher."
        d.caption(caption)
        if pms.empty:
            d.warning("Starter-minute splits are unavailable in the loaded data.")

    rep = pd.DataFrame(
        {
            "Metric": list(metrics_map),
            "Value": [me[column] for column in metrics_map.values()],
            "Percentile": pc.loc[pid, cols].astype(float).fillna(0).to_numpy(),
        }
    )
    sim = M.similar(peers, pid, list(metrics_map.values()), k=5)
    age_text = "" if pd.isna(me["age"]) else f"{me.age:.1f} yrs · "
    st.markdown(
        f"**{me['player_name']}** · {me['nation']} · "
        f"{me['position_group']} · {age_text}{me['club'] or 'club unknown'}"
    )
    st.caption(
        f"{int(me['mp'])} matches · {int(me['minutes'])} min · "
        f"{int(me['goals'])} goals · {int(me['assists'])} assists"
    )
    st.subheader("Scouting detail")
    details, similar_players = st.columns(2)
    details.dataframe(
        rep,
        hide_index=True,
        width="stretch",
        column_config={
            "Value": st.column_config.NumberColumn(format="%.2f"),
            "Percentile": st.column_config.ProgressColumn(
                min_value=0, max_value=100, format="%.0f"
            ),
        },
    )
    similar_players.markdown(
        "**Most similar players** (cosine similarity on the same metrics)"
    )
    similar_players.dataframe(
        sim.assign(Similarity=sim["similarity"].round(2))[
            ["player_name", "nation", "age", "minutes", "Similarity"]
        ].rename(
            columns={
                "player_name": "Player",
                "nation": "Nation",
                "age": "Age",
                "minutes": "Min",
            }
        ),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Prospect map")
    yl = {
        "Goals + assists per 90": "g_a_90",
        "Shots per 90": "shots_90",
        "Shots on target per 90": "sot_90",
        "Fouls drawn per 90": "fouled_90",
    }
    y = yl[st.selectbox("Y axis", list(yl))]
    y_label = next(label for label, column in yl.items() if column == y)
    fig = px.scatter(
        q[q["age"].notna()],
        x="age",
        y=y,
        size="minutes",
        color="position_group",
        hover_name="player_name",
        hover_data=["nation", "club", "minutes"],
        size_max=22,
        labels={
            "age": "Age at tournament start",
            y: y_label,
        },
        color_discrete_map={
            "FW": RED,
            "MF": GREEN,
            "DF": GOLD,
            "GK": GREY,
        },
    )
    fig.update_layout(height=480, legend_title=None)
    st.plotly_chart(fig, width="stretch")

def _render_player_tables(p, q, maximum_minutes):
    """Render the player filters and stat tables at the bottom of the page."""
    st.subheader("Player statistics and filters")
    a, b, c, d = st.columns([2, 2, 2, 2])
    a.multiselect(
        "Position",
        ["GK", "DF", "MF", "FW"],
        placeholder="All positions",
        key="players_position_filter",
    )
    b.multiselect(
        "Nation",
        sorted(p["nation"].unique()),
        placeholder="All nations",
        key="players_nation_filter",
    )
    c.slider(
        "Minimum minutes",
        0,
        maximum_minutes,
        step=30,
        key="players_min_minutes",
    )
    d.slider(
        "Age",
        14.0,
        18.0,
        step=0.1,
        key="players_age_filter",
    )
    st.caption(
        f"{len(q)} players match. Ages are at the start of the tournament; "
        "players without a Wikipedia match have no age or club. "
        "Minutes are estimated from substitution and red-card times."
    )

    for tab, (name, cols) in zip(st.tabs(list(PLAYER_TABS)), PLAYER_TABS.items()):
        with tab:
            if name == "Goalkeeping":
                rows = q[q["position_group"] == "GK"]
                sort_column = "save_pct"
            elif name == "Standard":
                rows = q
                sort_column = "g_a_90"
            else:
                rows = q
                sort_column = "goals"

            table(
                rows.sort_values(sort_column, ascending=False, na_position="last"),
                cols,
                height=480,
            )


def page_players():
    """Render scouting analytics first, followed by filters and player tables."""
    page_header("Player Scouting")

    # Filter only players who appeared in at least one match.
    p = players[players["mp"] > 0].copy()
    p["start_pct"] = p["starts"].div(p["mp"].where(p["mp"] > 0)) * 100
    if pms.empty:
        p["starter_minutes_pct"] = float("nan")
    else:
        starter_minutes = (
            pms.loc[pms["is_starter"].eq(True)]
            .groupby("player_id")["minutes"]
            .sum()
        )
        p["starter_minutes_pct"] = (
            p["player_id"].map(starter_minutes)
            .fillna(0)
            .div(p["minutes"].where(p["minutes"] > 0))
            * 100
        )

    maximum_minutes = int(p["minutes"].max()) if not p.empty else 0
    if "players_position_filter" not in st.session_state:
        st.session_state["players_position_filter"] = []
    if "players_nation_filter" not in st.session_state:
        st.session_state["players_nation_filter"] = []
    if "players_min_minutes" not in st.session_state:
        st.session_state["players_min_minutes"] = min(180, maximum_minutes)
    else:
        st.session_state["players_min_minutes"] = min(
            int(st.session_state["players_min_minutes"]), maximum_minutes
        )
    if "players_age_filter" not in st.session_state:
        st.session_state["players_age_filter"] = (14.0, 18.0)

    pos = st.session_state["players_position_filter"]
    nat = st.session_state["players_nation_filter"]
    mins = st.session_state["players_min_minutes"]
    lo, hi = st.session_state["players_age_filter"]
    q = p[
        (p["minutes"] >= mins)
        & (p["age"].between(lo, hi) | p["age"].isna())
    ]
    if pos:
        q = q[q["position_group"].isin(pos)]
    if nat:
        q = q[q["nation"].isin(nat)]

    if q.empty:
        st.info("No players match the current filters.")
    else:
        _render_player_analysis(p, q, mins)

    _render_player_tables(p, q, maximum_minutes)


