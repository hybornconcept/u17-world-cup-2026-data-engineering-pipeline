"""Data-quality checks. Every headline number is reconciled against a second, independent source in the same payload."""
import json
import pandas as pd
from .metrics import GOAL_TYPES


def _check(name, severity, passed, detail):
    return {"check": name, "severity": severity, "passed": bool(passed), "detail": detail}


def run_checks(matches, events, roster, tms, players, group_fixes):
    fm = matches[matches["is_final"]]
    pm = roster[roster["played"]]
    out = [_check("Finished matches all have a score", "critical", fm[["home_score", "away_score"]].notna().all().all(), f"{len(fm)} finished matches")]
    grp = matches[matches["stage"] == "Group stage"]
    out.append(_check("Every group match has a group letter", "critical", grp["group_letter"].notna().all(), f"{grp['group_letter'].nunique()} groups, {len(grp)} group matches"))
    sizes = pd.concat([grp["home_code"], grp["away_code"]]).groupby(pd.concat([grp["group_letter"], grp["group_letter"]])).nunique()
    out.append(_check("12 groups of 4 nations", "critical", len(sizes) == 12 and (sizes == 4).all(), f"group sizes after correction: {sorted(sizes.unique().tolist())}"))
    fx = "; ".join(f"{r.home_team} v {r.away_team} ({r.date}): ESPN says Group {r.group_letter}, teams are in Group {r.corrected_to}" for r in group_fixes.itertuples())
    out.append(_check("ESPN group labels agree with team membership", "warn", len(group_fixes) == 0, f"{len(group_fixes)} upstream label(s) corrected. {fx}" if len(group_fixes) else "no corrections needed"))
    out.append(_check("Every finished match has lineups and team stats", "critical", set(fm["match_id"]) == set(roster["match_id"]) == set(tms["match_id"]), f"{roster['match_id'].nunique()} lineups, {tms['match_id'].nunique()} team-stat sets for {len(fm)} matches"))

    og_against = pm.groupby(["match_id", "opponent_code"])["own_goals"].sum().rename("og").reset_index().rename(columns={"opponent_code": "team_code"})
    g = pm.groupby(["match_id", "team_code"])["goals"].sum().reset_index().merge(og_against, on=["match_id", "team_code"], how="left").fillna({"og": 0})
    g["calc"] = g["goals"] + g["og"]
    sc = pd.concat([fm[["match_id", "home_code", "home_score"]].set_axis(["match_id", "team_code", "score"], axis=1), fm[["match_id", "away_code", "away_score"]].set_axis(["match_id", "team_code", "score"], axis=1)])
    j = sc.merge(g, on=["match_id", "team_code"], how="left")
    bad = j[j["calc"] != j["score"]]["match_id"].nunique()
    out.append(_check("Player goals + own goals equal the scoreboard score", "critical", bad == 0, f"{fm['match_id'].nunique() - bad} of {fm['match_id'].nunique()} matches reconcile"))

    ge = events[events["type"].isin(GOAL_TYPES)]
    by_team = ge.groupby(["match_id", "team_code"]).size().rename("n").reset_index()
    j2 = sc.merge(by_team, on=["match_id", "team_code"], how="left").fillna({"n": 0})
    bad2 = j2[j2["n"] != j2["score"]]["match_id"].nunique()
    out.append(_check("Goal events (with own-goal beneficiary) rebuild the final score", "critical", bad2 == 0, f"{fm['match_id'].nunique() - bad2} of {fm['match_id'].nunique()} match timelines reconcile"))
    out.append(_check("Every goal event names a player", "critical", ge["player_id"].notna().all(), f"{len(ge)} goal events"))

    nored = pm.groupby(["match_id", "team_code"]).agg(mins=("minutes", "sum"), reds=("red", "sum")).reset_index().merge(fm[["match_id", "end_minute"]], on="match_id")
    nored = nored[nored["reds"] == 0]
    bad3 = nored[nored["mins"] != 11 * nored["end_minute"]]
    out.append(_check("Minutes model: 11 players x match length for sides without a red card", "warn", len(bad3) == 0, f"{len(nored) - len(bad3)} of {len(nored)} team-matches exact"))
    dup = pm.duplicated(["match_id", "player_id"]).sum() + tms.duplicated(["match_id", "team_code"]).sum() + events.duplicated(["match_id", "event_id"]).sum()
    out.append(_check("No duplicate keys", "critical", dup == 0, f"{dup} duplicates across player, team and event tables"))
    out.append(_check("48 nations", "critical", pd.concat([matches["home_code"], matches["away_code"]]).nunique() == 48, "nations seen in fixtures"))
    cov = players["dob"].notna().mean() * 100
    out.append(_check("Attendance is populated", "warn", matches["attendance"].notna().any(), "ESPN reports 0 for every match, so attendance is treated as missing and not shown" if not matches["attendance"].notna().any() else f"{int(matches['attendance'].notna().sum())} matches"))
    out.append(_check("Wikipedia squad enrichment covers 90%+ of players", "warn", cov >= 90, f"{cov:.0f}% have date of birth and club ({int((players['match_method'] == 'none').sum())} unmatched)"))
    return pd.DataFrame(out)


def compare_standings(nations, standings_file):
    """(points_agree, rank_agree, total) against ESPN's own standings file."""
    data = json.loads(standings_file.read_text(encoding="utf-8"))
    espn = {e["team"]["abbreviation"]: {s["name"]: s.get("value") for s in e["stats"]} for c in data["children"] for e in c["standings"]["entries"]}
    n = nations[nations["nation_code"].isin(espn)]
    pts = sum(espn[r.nation_code].get("points") == r.group_pts for r in n.itertuples())
    rank = sum(espn[r.nation_code].get("rank") == r.group_rank for r in n.itertuples())
    return pts, rank, len(n)
