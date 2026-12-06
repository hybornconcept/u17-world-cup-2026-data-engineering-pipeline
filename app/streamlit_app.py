# Run with: streamlit run app/streamlit_app.py
from pathlib import Path
import pandas as pd
import streamlit as st

CLEAN = Path("data/clean")

st.set_page_config(page_title="U-17 World Cup Qatar 2026", layout="wide")
st.title("U-17 World Cup Qatar 2026")

@st.cache_data(ttl=900)
def load_table(name: str) -> pd.DataFrame:
    p = CLEAN / f"{name}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()

tab1, tab2, tab3 = st.tabs(["Nations", "Players", "Matches"])
with tab1:
    nations = load_table("nations")
    group = st.selectbox("Group", ["All"] + sorted(nations["group_letter"].dropna().unique().tolist()) if len(nations) else ["All"])
    if group != "All":
        nations = nations[nations["group_letter"] == group]
    st.dataframe(nations.sort_values("pts_points", ascending=False) if "pts_points" in nations else nations, width="stretch")
    st.caption(f"{len(nations)} nations")
with tab2:
    players = load_table("players")
    nation = st.selectbox("Nation", ["All"] + sorted(players["nation"].dropna().unique().tolist()) if len(players) else ["All"])
    if nation != "All":
        players = players[players["nation"] == nation]
    st.dataframe(players.sort_values("goals_total", ascending=False) if "goals_total" in players else players, width="stretch")
    st.caption(f"{len(players)} players")
with tab3:
    matches = load_table("matches")
    st.dataframe(matches, width="stretch")
    st.caption(f"{len(matches)} matches")