"""Streamlit entry point for the U-17 analytics dashboard."""

# Run with: streamlit run app/streamlit_app.py
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
st.set_page_config(
    page_title="U-17 World Cup 2026 | Performance Analytics",
    page_icon="⚽",
    layout="wide",
)
st.markdown(
    """
    <style>
    [data-testid=stMetricValue]{font-size:1.9rem}
    .block-container{padding-top:2rem}
    [data-testid="stHeading"]:not(:has(h1)){
        border-bottom:1px solid rgba(128,128,128,.35);
        padding-bottom:.3rem;
        margin-bottom:.75rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

from app.views import (
    match,
    method,
    overview,
    players,
    shared,
    teams,
)  # noqa: E402

if shared.matches.empty:
    st.error("No data yet. Run `python -m src.pipeline` first.")
    st.stop()

PAGES = {
    "Tournament Overview": overview.page_overview,
    "Team Analysis": teams.page_teams,
    "Player Scouting": players.page_players,
    "Match Analysis": match.page_match,
    "Data and Methodology": method.page_method,
}
st.sidebar.title("U-17 World Cup 2026")
PAGES[st.sidebar.radio("Navigate", list(PAGES), label_visibility="collapsed")]()
st.sidebar.caption(f"Data through {shared.fm['date'].max()}")
