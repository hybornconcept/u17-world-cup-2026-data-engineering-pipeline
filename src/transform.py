import json
import duckdb
import pandas as pd
from . import metrics, parse, quality
from .config import CLEAN_DIR, DB_PATH, FINAL_STATUSES, RAW_ESPN_DIR, RAW_WIKI_DIR, TOURNAMENT_START


def load_raw():
    events = [e for f in sorted(RAW_ESPN_DIR.glob("scoreboard_*.json")) for e in json.loads(f.read_text(encoding="utf-8")).get("events", [])]
    wiki = parse.parse_wiki((RAW_WIKI_DIR / "squads.html").read_text(encoding="utf-8"))
    return events, wiki


def build():
    """Raw files -> every analytical table, as DataFrames. No writes."""
    events, wiki = load_raw()
    matches = parse.parse_matches(events)
    if matches.empty:
        raise ValueError("matches is empty, aborting")
    matches, group_fixes = parse.fix_groups(matches)
    ev, tm, ro = [], [], []
    for r in matches[matches["is_final"]].to_dict("records"):
        f = RAW_ESPN_DIR / f"summary_{r['match_id']}.json"
        if not f.exists():
            continue  # reported by the data-quality check below
        e, t, p = parse.parse_summary(r, json.loads(f.read_text(encoding="utf-8")))
        ev, tm, ro = ev + e, tm + t, ro + p
    events, tms, roster = pd.DataFrame(ev), pd.DataFrame(tm), pd.DataFrame(ro)
    players_dim = parse.build_players(roster, wiki, matches, TOURNAMENT_START)
    elo_hist, elo_now = metrics.elo(matches)
    nations = metrics.team_table(matches, tms, elo_now)
    players = metrics.player_table(roster, events, players_dim, matches)
    checks = quality.run_checks(matches, events, roster, tms, players_dim, group_fixes)
    standings = RAW_ESPN_DIR / "standings.json"
    if standings.exists():
        pts, rank, n = quality.compare_standings(nations, standings)
        checks.loc[len(checks)] = {"check": "Group points / ranks match ESPN's published standings", "severity": "warn", "passed": pts == n and rank == n,
                                    "detail": f"points agree for {pts} of {n} teams, group rank for {rank} of {n}"}
    pms = roster[roster["played"]].drop(columns=["played", "is_gk_row"])
    tables = {"matches": matches, "nations": nations, "players": players, "events": events, "team_match_stats": tms, "player_match_stats": pms,
              "goal_timing": metrics.goal_timing(events), "elo_history": elo_hist, "data_quality": checks}
    return tables


def _save(con, df, name):
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    con.register(f"_t_{name}", df)
    con.execute(f"COPY (SELECT * FROM _t_{name}) TO '{(CLEAN_DIR / (name + '.parquet')).as_posix()}' (FORMAT PARQUET)")
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _t_{name}")
    return len(df)


def transform():
    tables = build()
    q = tables["data_quality"]
    failed = q[(q["severity"] == "critical") & ~q["passed"]]
    if len(failed):
        raise ValueError("critical data-quality checks failed:\n" + failed.to_string(index=False))
    with duckdb.connect(str(DB_PATH)) as con:
        return {name: _save(con, df, name) for name, df in tables.items()}
