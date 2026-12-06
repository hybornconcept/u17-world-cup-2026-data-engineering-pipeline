import json
import re
import unicodedata
from io import StringIO
import duckdb
import pandas as pd
from lxml import html
from .config import CLEAN_DIR, DB_PATH, TOURNAMENT_START, RAW_ESPN_DIR, RAW_WIKI_DIR

RAW = RAW_ESPN_DIR
WIKI_FILE = RAW_WIKI_DIR / "squads.html"

def _norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s.lower().strip()).strip("_")

ALIASES = [
    ("cote_d_ivoire", "ivory_coast"),
    ("republic_of_ireland", "ireland"),
    ("usa", "united_states"),
    ("south_korea", "korea_republic"),
    ("united_states_of_america", "united_states"),
]

def _save(con, df, name):
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    con.register(f"_t_{name}", df)
    con.execute(f"COPY (SELECT * FROM _t_{name}) TO '{(CLEAN_DIR / (name + '.parquet')).as_posix()}' (FORMAT PARQUET)")
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _t_{name}")
    return len(df)

def _team_name(comp):
    if not comp:
        return ""
    t = comp.get("team", {}) or {}
    return t.get("fullName") or t.get("displayName") or t.get("shortDisplayName") or ""

def _team_code(comp):
    if not comp:
        return ""
    t = comp.get("team", {}) or {}
    return t.get("abbreviation") or t.get("shortDisplayName") or ""

def _team_score(comp, status):
    if not comp:
        return None
    if status != "STATUS_FULL_TIME":
        return None
    v = comp.get("score")
    if v is None or v == "":
        return None
    try:
        return int(float(v))
    except Exception:
        return None

def transform():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("INSTALL icu; LOAD icu;")
    except Exception:
        pass
    con.register("alias", pd.DataFrame(ALIASES, columns=["wiki_norm", "espn_norm"]))
    match_rows = []
    for sf in sorted(RAW.glob("scoreboard_*.json")):
        data = json.loads(sf.read_text(encoding="utf-8"))
        for ev in data.get("events", []) or []:
            comps = ev.get("competitions", []) or []
            if not comps:
                continue
            comp = comps[0] or {}
            venue_obj = comp.get("venue", {}) or {}
            venue = venue_obj.get("displayName") or venue_obj.get("fullName") or ""
            notes = comp.get("notes", []) or []
            stage = ""
            if notes and isinstance(notes[0], dict):
                stage = notes[0].get("headline", "") or ""
            status = (ev.get("status", {}) or {}).get("type", {}).get("name", "") if isinstance(ev.get("status", {}), dict) else ""
            competitors = comp.get("competitors", []) or []
            home = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away = next((c for c in competitors if c.get("homeAway") == "away"), None)
            att = comp.get("attendance")
            try:
                att_int = int(float(att)) if att is not None and att != "" else None
            except Exception:
                att_int = None
            date_raw = str(ev.get("date", "") or "")
            match_rows.append({
                "match_id": str(ev.get("id", "")),
                "date": date_raw[:10],
                "status": status,
                "stage": stage,
                "venue": venue,
                "attendance": att_int,
                "home_team": _team_name(home),
                "away_team": _team_name(away),
                "home_code": _team_code(home),
                "away_code": _team_code(away),
                "home_score_ft": _team_score(home, status),
                "away_score_ft": _team_score(away, status),
            })
    matches = pd.DataFrame(match_rows)
    if len(matches) == 0:
        raise ValueError("matches is empty, aborting")
    con.register("matches_df", matches)
    con.execute("CREATE OR REPLACE TABLE matches AS SELECT * FROM matches_df")
    nations = con.execute("""
        WITH teams AS (SELECT home_code AS code, home_team AS team_name FROM matches UNION SELECT away_code, away_team FROM matches),
        sides AS (
            SELECT home_code AS code, stage, home_score_ft AS gf, away_score_ft AS ga FROM matches WHERE status='STATUS_FULL_TIME'
            UNION ALL SELECT away_code, stage, away_score_ft, home_score_ft FROM matches WHERE status='STATUS_FULL_TIME'),
        tbl AS (SELECT code AS nation_code, replace(any_value(stage),'Group ','') AS group_letter,
            count(*) AS p_played, count(*) FILTER (gf>ga) AS w_wins, count(*) FILTER (gf=ga) AS d_draws,
            count(*) FILTER (gf<ga) AS l_losses, sum(gf) AS gf_goals_for, sum(ga) AS ga_goals_against,
            sum(gf-ga) AS gd_goal_difference, 3*count(*) FILTER (gf>ga)+count(*) FILTER (gf=ga) AS pts_points
            FROM sides WHERE stage LIKE 'Group %' GROUP BY code)
        SELECT t.code AS nation_code, t.team_name, COALESCE(tbl.group_letter,'') AS group_letter,
            COALESCE(tbl.p_played,0) AS p_played, COALESCE(tbl.w_wins,0) AS w_wins, COALESCE(tbl.d_draws,0) AS d_draws,
            COALESCE(tbl.l_losses,0) AS l_losses, COALESCE(tbl.gf_goals_for,0) AS gf_goals_for,
            COALESCE(tbl.ga_goals_against,0) AS ga_goals_against, COALESCE(tbl.gd_goal_difference,0) AS gd_goal_difference,
            COALESCE(tbl.pts_points,0) AS pts_points,
            rank() OVER (PARTITION BY tbl.group_letter ORDER BY tbl.pts_points DESC, tbl.gd_goal_difference DESC, tbl.gf_goals_for DESC) AS rank_in_group
        FROM teams t LEFT JOIN tbl ON tbl.nation_code=t.code
    """).df()
    ev_rows, team_rows, player_rows = [], [], []
    for f in sorted(RAW.glob("summary_*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        eid = f.stem.replace("summary_", "")
        for ke in s.get("keyEvents", []) or []:
            parts = ke.get("participants", []) or []
            scorer = next((p.get("athlete", {}).get("displayName", "") or p.get("athlete", {}).get("fullName", "") for p in parts if p.get("type", "") in ("scorer", "goal")), "")
            assister = next((p.get("athlete", {}).get("displayName", "") or p.get("athlete", {}).get("fullName", "") for p in parts if p.get("type", "") in ("assist", "assister")), "")
            ev_rows.append({"match_id": eid, "minute": ke.get("clock", {}).get("displayValue") if isinstance(ke.get("clock"), dict) else ke.get("clock"),
                "type": ke.get("type", {}).get("text", "") if isinstance(ke.get("type"), dict) else str(ke.get("type", "")),
                "detail": ke.get("text", "") or ke.get("shortText", ""), "scorer": scorer, "assister": assister, "source": "【entity-ESPN¦canonical_name=ESPN】"})
        for team in s.get("boxscore", {}).get("teams", []) or []:
            st = {x.get("name", ""): x.get("displayValue") for x in team.get("statistics", [])}
            if st:
                team_rows.append({"match_id": eid, "nation_code": team.get("team", {}).get("abbreviation", ""), "attempts": st.get("totalShots"),
                    "shots_on_target": st.get("shotsOnTarget"), "possession_pct": st.get("possessionPct"), "corners": st.get("wonCorners"),
                    "fouls": st.get("fouls"), "offsides": st.get("offsides"), "yellow_cards": st.get("yellowCards"),
                    "red_cards": st.get("redCards"), "saves": st.get("saves"), "source": "【entity-ESPN¦canonical_name=ESPN】"})
        for roster in s.get("rosters", []) or []:
            for it in roster.get("roster", []) or []:
                player_rows.append({"match_id": eid, "player_name": it.get("athlete", {}).get("displayName", "") or it.get("athlete", {}).get("fullName", ""),
                    "nation_code": roster.get("team", {}).get("abbreviation", ""), "is_starter": 1 if it.get("starter") else 0,
                    "formation_place": it.get("formationPlace", ""), "jersey_number_match": it.get("jersey", ""), "source": "【entity-ESPN¦canonical_name=ESPN】"})
    events = pd.DataFrame(ev_rows)
    team_stats = pd.DataFrame(team_rows)
    player_stats = pd.DataFrame(player_rows)
    con.register("events_raw", events if len(events) else pd.DataFrame(columns=["match_id", "minute", "type", "detail", "scorer", "assister", "source"]))
    con.register("team_raw", team_stats if len(team_stats) else pd.DataFrame(columns=["match_id", "nation_code", "attempts", "shots_on_target", "possession_pct", "corners", "fouls", "offsides", "yellow_cards", "red_cards", "saves", "source"]))
    con.register("player_raw", player_stats if len(player_stats) else pd.DataFrame(columns=["match_id", "player_name", "nation_code", "is_starter", "formation_place", "jersey_number_match", "source"]))
    events = con.execute("SELECT match_id, TRY_CAST(minute AS VARCHAR) AS minute, type, detail, scorer, assister, source FROM events_raw").df()
    team_stats = con.execute("""SELECT match_id, nation_code, TRY_CAST(attempts AS INTEGER) AS attempts,
        TRY_CAST(shots_on_target AS INTEGER) AS shots_on_target, TRY_CAST(possession_pct AS DOUBLE) AS possession_pct,
        TRY_CAST(corners AS INTEGER) AS corners, TRY_CAST(fouls AS INTEGER) AS fouls, TRY_CAST(offsides AS INTEGER) AS offsides,
        TRY_CAST(yellow_cards AS INTEGER) AS yellow_cards, TRY_CAST(red_cards AS INTEGER) AS red_cards,
        TRY_CAST(saves AS INTEGER) AS saves, source FROM team_raw""").df()
    player_stats = con.execute("SELECT * FROM player_raw").df()
    con.register("team_stats_t", team_stats)
    con.register("nations_t", nations)
    nations = con.execute("""
        SELECT n.*, COALESCE(t.matches_total,0) AS matches_total, t.attempts_total, t.shots_on_target_total, NULL AS xg_team_total
        FROM nations_t n LEFT JOIN (SELECT nation_code, count(*) AS matches_total, sum(attempts) AS attempts_total, sum(shots_on_target) AS shots_on_target_total FROM team_stats_t GROUP BY nation_code) t ON t.nation_code=n.nation_code
    """).df()
    doc = html.fromstring(WIKI_FILE.read_text(encoding="utf-8"))
    parts = []
    for t in doc.xpath("//table[.//th[contains(., 'Date of birth')]]"):
        nation = t.xpath("preceding::h3[1]")[0].text_content().strip()
        df = pd.read_html(StringIO(html.tostring(t, encoding="unicode")))[0].assign(nation=nation)
        parts.append(df)
    wiki = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    wiki.columns = [str(c).strip() for c in wiki.columns]
    colmap = {}
    for c in wiki.columns:
        lc = c.lower()
        if "no." in lc or "number" in lc: colmap[c] = "squad_number"
        elif "pos" in lc: colmap[c] = "position_code"
        elif "player" in lc: colmap[c] = "full_name"
        elif "date of birth" in lc: colmap[c] = "dob_raw"
        elif "club" in lc: colmap[c] = "club"
    wiki = wiki.rename(columns=colmap)
    wiki["dob"] = wiki["dob_raw"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    wiki["club"] = wiki["club"].astype(str).str.replace(r"\[.*?\]", "", regex=True).str.strip()
    wiki["name_normalised"] = wiki["full_name"].astype(str).map(_norm)
    wiki["nation_norm"] = wiki["nation"].astype(str).map(_norm)
    con.register("wiki", wiki)
    con.register("nations_for_players", nations)
    con.register("events_for_players", events)
    con.register("player_raw_for_players", player_stats)
    players = con.execute(f"""
        SELECT concat_ws('-', n.nation_code, CAST(TRY_CAST(w.squad_number AS INTEGER) AS VARCHAR), w.name_normalised) AS player_id,
            w.nation, COALESCE(n.nation_code,'') AS nation_code, COALESCE(n.group_letter,'') AS group_letter,
            TRY_CAST(w.squad_number AS INTEGER) AS squad_number, w.full_name, w.name_normalised, w.position_code,
            w.dob AS date_of_birth,
            date_diff('year', CAST(w.dob AS DATE), DATE '{TOURNAMENT_START}') - CASE WHEN strftime(CAST(w.dob AS DATE), '%m-%d') > '11-19' THEN 1 ELSE 0 END AS age_at_19_nov_2026,
            w.club,
            COALESCE(g.goals_total,0) AS goals_total, COALESCE(a.assists_total,0) AS assists_total,
            COALESCE(p.appearances,0) AS appearances, NULL AS minutes_total, NULL AS passes_total, 'WIKI+ESPN' AS source
        FROM wiki w
        LEFT JOIN nations_for_players n ON strip_accents(lower(n.team_name)) = COALESCE((SELECT espn_norm FROM alias WHERE wiki_norm = w.nation_norm), strip_accents(lower(w.nation)))
        LEFT JOIN (SELECT strip_accents(lower(scorer)) AS k, count(*) AS goals_total FROM events_for_players WHERE lower(type) LIKE '%goal%' GROUP BY 1) g ON g.k = strip_accents(lower(w.full_name))
        LEFT JOIN (SELECT strip_accents(lower(assister)) AS k, count(*) AS assists_total FROM events_for_players WHERE assister <> '' GROUP BY 1) a ON a.k = strip_accents(lower(w.full_name))
        LEFT JOIN (SELECT strip_accents(lower(player_name)) AS k, count(*) AS appearances FROM player_raw_for_players GROUP BY 1) p ON p.k = strip_accents(lower(w.full_name))
    """).df()
    counts = {}
    counts["matches"] = _save(con, matches, "matches")
    counts["nations"] = _save(con, nations, "nations")
    counts["events"] = _save(con, events, "events")
    counts["team_match_stats"] = _save(con, team_stats, "team_match_stats")
    counts["player_match_stats"] = _save(con, player_stats, "player_match_stats")
    counts["players"] = _save(con, players, "players")
    con.close()
    return counts