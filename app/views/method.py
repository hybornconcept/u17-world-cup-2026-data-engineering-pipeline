"""Methodology and data-quality explanation page."""

import numpy as np
import pandas as pd
import streamlit as st

from .shared import AUTHOR, REPO, dq, page_header, section_header


def _render_methodology():
    """Explain the data pipeline, metric definitions, limits, and quality checks."""
    with st.container(border=True):
        section_header("Methodology", "account_tree")
        st.markdown("""
**Pipeline** `ESPN scoreboard + 96 match summaries + Wikipedia squads` → `parse.py` (raw JSON to tidy tables) → `metrics.py` (FBref-style stats, Elo, goal timing) → `quality.py` (reconciliation checks) → Parquet + DuckDB (+ BigQuery) → this app.
A GitHub Action refreshes it daily and fails the build if a critical check fails.""")

    q = dq.assign(
        Result=np.where(
            dq["passed"], "Pass", np.where(dq["severity"] == "warn", "Warning", "Fail")
        )
    )
    q["Result"] = q["Result"].map(lambda result: [result])
    with st.container(border=True):
        section_header("Reconciliation checks", "fact_check")
        st.dataframe(
            q[["Result", "check", "detail"]].rename(
                columns={"check": "Check", "detail": "Detail"}
            ),
            hide_index=True,
            width="stretch",
            column_config={
                "Result": st.column_config.MultiselectColumn(
                    "Result",
                    options=["Pass", "Warning", "Fail"],
                    color=["green", "yellow", "red"],
                    width="small",
                ),
                "Check": st.column_config.TextColumn("Check", width="medium"),
                "Detail": st.column_config.TextColumn("Detail", width="large"),
            },
        )
        st.caption(
            "Critical checks stop the pipeline. The warning above is a real upstream error: ESPN labelled one group match with the wrong group, and the pipeline corrected it from the teams' other matches."
        )
    with st.container(border=True):
        section_header("Definitions", "menu_book")
        st.markdown(
            """
- **Per 90** = stat ÷ (minutes ÷ 90). Minutes are estimated: starters play to full time unless substituted or sent off; substitutes play from the minute they come on. First-half stoppage time is not recorded, so totals are slightly low.
- **G-PK** = goals minus penalties scored. **SoT%** = shots on target ÷ shots. **G/Sh** = goals ÷ shots.
- **SoTA** (keepers) = saves + goals conceded; ESPN's own shots-faced field is zero for keepers, so it is derived. **CS** = clean sheet while playing 60+ minutes.
- **Pass%, tackle%** are recomputed from counts; ESPN rounds its own percentages to one decimal place.
- **Elo** starts everyone at 1500, K=30, goal-difference multiplier, neutral venues, shootouts count as draws. With 3-6 matches per team it is a summary of results, not a forecast.
- **Percentiles** compare a player with others in the same position group above the minutes filter, or a team with all 48 nations."""
        )
    with st.container(border=True):
        section_header("Limits", "info")
        st.markdown(
            "This is event-count data. There is no xG, no pass locations, no progressive carries or pressures, so nothing here measures chance quality or off-the-ball work. Sample sizes are 3-6 matches per team: treat per-90 rates for low-minute players with care. ESPN is an unofficial source and its field names can change."
        )
    st.markdown(f"Built by {AUTHOR} · [Source code]({REPO})")


# Each row is an indicator, its meaning, and the dashboard page(s) that use it.
INDICATORS = [
    ("age", "Player age at the start of the tournament.", "Players"),
    (
        "assists",
        "Goals directly set up by the player.",
        "Overview, Players, Match centre",
    ),
    ("assists_90", "Assists per 90 minutes played.", "Players"),
    ("blocks_pm", "Shots blocked per team match.", "Teams"),
    ("blocks_against_pm", "Opponent shots blocked per team match.", "Teams"),
    ("club", "Player's listed club; blank when no squad match was found.", "Players"),
    ("corners_pm", "Corners won per team match.", "Teams"),
    ("corners_against_pm", "Opponent corners conceded per team match.", "Teams"),
    ("corners", "Corners won by a team in a match.", "Match centre"),
    (
        "cs",
        "Clean sheets: team conceded no goals; for a goalkeeper, this counts only when they played at least 60 minutes.",
        "Players, Method and glossary",
    ),
    (
        "cs_pct",
        "Goalkeeper clean sheets divided by appearances, as a percentage.",
        "Players",
    ),
    ("clearances_pm", "Clearances made per team match.", "Teams"),
    ("clearances_against_pm", "Opponent clearances made per team match.", "Teams"),
    ("clearances", "Clearances made by a team in a match.", "Match centre"),
    ("d", "Matches drawn.", "Teams"),
    (
        "elo",
        "Tournament rating initialized at 1500; results update it using K=30 and a goal-difference multiplier. Shootouts count as draws.",
        "Overview, Teams, Method and glossary",
    ),
    ("elo_after", "A team's Elo rating after the selected match.", "Teams"),
    (
        "Goals from the 76th minute on",
        "Share of all tournament goals scored in minute 76 or later, including stoppage time.",
        "Overview",
    ),
    (
        "Goals scored by substitutes",
        "Share of non-own goals scored by a player who entered as a substitute.",
        "Overview",
    ),
    (
        "Penalty conversion",
        "Share of recorded in-play penalty attempts that resulted in a penalty goal.",
        "Overview",
    ),
    (
        "Both teams scored",
        "Share of finished matches in which both teams scored at least one goal.",
        "Overview",
    ),
    (
        "More possession won",
        "Share of decisive matches in which the winning team had more possession.",
        "Overview",
    ),
    (
        "goals per match",
        "Total goals scored by both teams divided by completed matches.",
        "Overview",
    ),
    (
        "goals by minute",
        "Goals grouped into 15-minute periods; stoppage-time goals are shown separately.",
        "Overview",
    ),
    ("matches played", "Number of completed tournament matches.", "Overview"),
    (
        "penalty shootouts",
        "Completed matches decided by a penalty shootout.",
        "Overview",
    ),
    (
        "nations",
        "Number of teams still alive in the tournament, out of 48.",
        "Overview",
    ),
    (
        "assists (Golden Boot)",
        "Assists used to break ties in the goals leaderboard.",
        "Overview",
    ),
    ("fouled", "Times the player was fouled.", "Players, Match centre"),
    ("fouled_90", "Times fouled per 90 minutes played.", "Players"),
    ("fouls", "Fouls committed by the player.", "Players, Match centre"),
    ("fouls_90", "Fouls committed per 90 minutes played.", "Players"),
    ("fouls_pm", "Fouls committed per team match.", "Teams"),
    ("fouls_against_pm", "Opponent fouls committed per team match.", "Teams"),
    (
        "fouls (match)",
        "Fouls committed by a team in the selected match.",
        "Match centre",
    ),
    (
        "ga",
        "Goals conceded by the team; for a goalkeeper, goals conceded while playing.",
        "Teams, Players",
    ),
    ("ga_90", "Goals conceded by a goalkeeper per 90 minutes played.", "Players"),
    ("g_a", "Player's goals plus assists.", "Players"),
    ("g_a_90", "Player's goals plus assists per 90 minutes played.", "Players"),
    ("gd", "Goal difference: goals for minus goals against.", "Teams"),
    ("gf", "Goals scored by the team.", "Teams"),
    ("gf_pm", "Team goals scored per match.", "Teams"),
    ("ga_pm", "Team goals conceded per match.", "Teams"),
    (
        "goals",
        "Goals scored by the player; match and tournament totals are shown where relevant.",
        "Overview, Players, Match centre",
    ),
    ("goals_90", "Goals scored per 90 minutes played.", "Players"),
    (
        "goals_per_shot",
        "Goals divided by shots; team value uses total goals and shots.",
        "Players, Teams, Method and glossary",
    ),
    ("goals_per_sot", "Player goals divided by shots on target.", "Players"),
    ("group_letter", "The team's tournament group.", "Teams"),
    ("group_pts", "Group-stage points: three for a win and one for a draw.", "Teams"),
    (
        "group_rank",
        "Group position by points, head-to-head points/goal difference/goals, then overall goal difference and goals scored.",
        "Teams",
    ),
    (
        "minutes",
        "Estimated minutes played, based on starts, substitutions, and dismissals.",
        "Players, Match centre",
    ),
    (
        "mp",
        "Matches played; a player appearance or a team's completed matches.",
        "Players, Teams",
    ),
    ("nation", "Player's nation.", "Players"),
    (
        "nations still alive",
        "Teams not yet eliminated, including the eventual champion.",
        "Overview",
    ),
    (
        "npg",
        "Non-penalty goals: goals minus penalties scored.",
        "Players, Method and glossary",
    ),
    ("npg_90", "Non-penalty goals per 90 minutes played.", "Players"),
    ("offsides", "Offside offences by the player.", "Players"),
    ("own_goals", "Own goals scored by the player.", "Players"),
    (
        "pass_pct",
        "Team pass accuracy: completed passes divided by attempted passes.",
        "Teams, Method and glossary",
    ),
    (
        "pass_pct_against",
        "Opponent pass accuracy in matches against the team.",
        "Teams",
    ),
    ("passes", "Passes attempted by a team in a match.", "Match centre"),
    ("passes_pm", "Passes attempted per team match.", "Teams"),
    ("passes_against_pm", "Opponent passes attempted per team match.", "Teams"),
    ("pen_wins", "Matches won in a penalty shootout after a tied score.", "Teams"),
    ("pk", "Penalty kicks scored by the player.", "Players"),
    (
        "pk_att",
        "Penalty attempts recorded in the event data, scored or missed.",
        "Players",
    ),
    (
        "player_name",
        "Player's name as provided by the source data.",
        "Players, Match centre",
    ),
    (
        "position_group",
        "Player position group: goalkeeper, defender, midfielder, or forward.",
        "Players",
    ),
    (
        "possession_pct",
        "Share of match possession, expressed as a percentage.",
        "Teams, Match centre",
    ),
    ("red", "Red cards received by the player.", "Players, Match centre"),
    (
        "save_pct",
        "Goalkeeper saves divided by shots on target faced, as a percentage.",
        "Players",
    ),
    ("saves", "Shots saved by the goalkeeper.", "Players, Match centre"),
    ("saves_90", "Goalkeeper saves per 90 minutes played.", "Players"),
    ("saves_pm", "Opponent goalkeeper saves per team match.", "Teams"),
    (
        "shot_share",
        "Team shots divided by both teams' combined shots, as a percentage.",
        "Teams",
    ),
    (
        "shots",
        "Shots attempted by a player or team, depending on the page.",
        "Overview, Players, Teams, Match centre",
    ),
    ("shots_90", "Player shots per 90 minutes played.", "Players"),
    ("shots_pm", "Shots attempted per team match.", "Teams"),
    ("shots_against_pm", "Opponent shots attempted per team match.", "Teams"),
    ("shots_on_target", "Shots on target by a team in a match.", "Match centre"),
    ("shots_on_target_pm", "Shots on target per team match.", "Teams"),
    ("shots_on_target_against_pm", "Opponent shots on target per team match.", "Teams"),
    ("sot", "Player shots on target.", "Players"),
    ("sot_90", "Player shots on target per 90 minutes played.", "Players"),
    (
        "sot_pct",
        "Player shots on target divided by shots, as a percentage.",
        "Players, Method and glossary",
    ),
    (
        "sota",
        "Goalkeeper shots on target faced, estimated as saves plus goals conceded.",
        "Players, Method and glossary",
    ),
    ("starts", "Matches in which the player started.", "Players"),
    (
        "stage",
        "Tournament round, such as group stage or knockout round.",
        "Overview, Teams, Match centre",
    ),
    (
        "status",
        "Tournament progress, such as alive, champion, or eliminated stage.",
        "Teams",
    ),
    (
        "tackle_pct",
        "Team tackles won divided by tackles attempted, as a percentage.",
        "Teams, Method and glossary",
    ),
    ("tackles_pm", "Tackles attempted per team match.", "Teams"),
    ("tackles_against_pm", "Opponent tackles attempted per team match.", "Teams"),
    ("tackles", "Tackles attempted by a team in a match.", "Match centre"),
    (
        "possession percentile",
        "Team's percentile rank for possession compared with all 48 nations.",
        "Teams",
    ),
    ("team_name", "Nation's full team name.", "Overview, Teams, Match centre"),
    ("yellow", "Yellow cards received by the player.", "Players, Match centre"),
    ("yellow_pm", "Yellow cards per team match.", "Teams"),
    ("yellow_against_pm", "Opponent yellow cards per team match.", "Teams"),
    (
        "yellow cards",
        "Yellow cards received by a team in the selected match.",
        "Match centre",
    ),
    (
        "red cards",
        "Red cards received by a player in the selected match.",
        "Match centre",
    ),
    (
        "attendance",
        "Reported attendance at the selected match, when available.",
        "Match centre",
    ),
    (
        "pass accuracy",
        "Completed passes divided by attempted passes, as a percentage.",
        "Match centre",
    ),
    ("on target", "Number of shots on target in the selected match.", "Match centre"),
    (
        "team percentile",
        "Team metric rank from 0 to 100 among all 48 nations.",
        "Teams",
    ),
    (
        "prospect map",
        "Player age compared with a selected per-90 attacking indicator; marker size represents minutes.",
        "Players",
    ),
    (
        "rankings",
        "Player tables group standard, shooting, goalkeeper, and miscellaneous statistics.",
        "Players",
    ),
    (
        "fixture",
        "Upcoming match, with scheduled kickoff time shown in UTC.",
        "Overview",
    ),
    (
        "w / d / l",
        "Team wins, draws, and losses based on the match score; shootouts are recorded separately.",
        "Teams",
    ),
    (
        "Per 90",
        "A player's rate normalized to 90 minutes: statistic divided by (minutes played / 90).",
        "Method and glossary, Players",
    ),
    (
        "Percentile",
        "Relative rank from 0 to 100 among the selected comparison group; higher is better.",
        "Players, Teams",
    ),
    (
        "Similarity",
        "Cosine similarity between players using standardized values for the displayed scouting metrics.",
        "Players",
    ),
    (
        "G-PK",
        "Display label for non-penalty goals: goals minus penalties scored.",
        "Players, Method and glossary",
    ),
    (
        "SoT%",
        "Display label for shots on target divided by shots.",
        "Players, Method and glossary",
    ),
    (
        "G/Sh",
        "Display label for goals divided by shots.",
        "Players, Teams, Method and glossary",
    ),
    (
        "SoTA",
        "Display label for goalkeeper shots on target faced, estimated as saves plus goals conceded.",
        "Players, Method and glossary",
    ),
    (
        "CS",
        "Display label for clean sheets: team conceded no goals; a goalkeeper must play at least 60 minutes to earn one.",
        "Players, Teams, Method and glossary",
    ),
    (
        "w",
        "Number of matches won by the team based on the score before any shootout.",
        "Teams",
    ),
    (
        "l",
        "Number of matches lost by the team based on the score before any shootout.",
        "Teams",
    ),
    (
        "Goal",
        "A regular goal recorded in the match event timeline.",
        "Match centre",
    ),
    (
        "Penalty goal",
        "A goal scored from a penalty, shown separately in the match timeline.",
        "Match centre",
    ),
    (
        "Own goal",
        "A goal credited against the player who put the ball into their own net.",
        "Match centre",
    ),
    (
        "Yellow card",
        "A yellow-card event shown on the match timeline.",
        "Match centre",
    ),
    (
        "Red card",
        "A red-card event shown on the match timeline.",
        "Match centre",
    ),
    (
        "Penalty missed",
        "An in-play penalty attempt that did not result in a goal.",
        "Match centre",
    ),
    (
        "Penalty saved",
        "A penalty attempt saved by the goalkeeper.",
        "Match centre",
    ),
]

PAGES = {
    "Tournament Overview": "Overview",
    "Team Analysis": "Teams",
    "Player Scouting": "Players",
    "Match Analysis": "Match centre",
    "Data and Methodology": "Method and glossary",
}


def _render_glossary():
    """Show indicator definitions, optionally filtered to one dashboard page."""
    glossary = pd.DataFrame(INDICATORS, columns=("Indicator", "Explanation", "Pages"))
    with st.container(border=True):
        section_header("Indicator glossary", "dictionary")
        selected_page = st.selectbox(
            "Show indicators used on", ("All pages", *PAGES)
        )
        if selected_page != "All pages":
            glossary = glossary[
                glossary["Pages"].str.contains(PAGES[selected_page], regex=False)
            ]
        glossary["Pages"] = glossary["Pages"].str.split(", ")
        page_options = sorted(
            {page for pages in glossary["Pages"] for page in pages}
        )
        page_colors = {
            "Overview": "blue",
            "Teams": "green",
            "Players": "violet",
            "Match centre": "orange",
            "Method and glossary": "gray",
        }

        st.dataframe(
            glossary[["Indicator", "Explanation", "Pages"]],
            hide_index=True,
            width="stretch",
            height=700,
            column_config={
                "Indicator": st.column_config.TextColumn(
                    "Indicator", width="medium"
                ),
                "Explanation": st.column_config.TextColumn(
                    "Explanation", width="large"
                ),
                "Pages": st.column_config.MultiselectColumn(
                    "Pages",
                    options=page_options,
                    color=[page_colors.get(page, "gray") for page in page_options],
                    width="small",
                )
            },
        )


def page_method():
    """Render methodology and indicator definitions as one navigable page."""
    page_header("Data and Methodology")
    glossary_tab, method_tab = st.tabs(("Glossary", "Methodology"))
    with glossary_tab:
        _render_glossary()
    with method_tab:
        _render_methodology()
