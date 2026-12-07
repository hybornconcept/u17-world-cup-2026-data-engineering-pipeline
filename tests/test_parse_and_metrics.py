import pandas as pd
import pytest
from src import metrics, parse


def _event(eid, status, slug, home, away, hs, as_, group=None, pens=None, winner=None, attendance=0, clock="90'+3'"):
    comp = {"attendance": attendance, "venue": {"fullName": "Pitch 1"}, "competitors": [
        {"homeAway": "home", "winner": winner == home, "score": str(hs), "team": {"id": f"id{home}", "abbreviation": home, "displayName": f"{home} U17"}, **({"shootoutScore": pens[0]} if pens else {})},
        {"homeAway": "away", "winner": winner == away, "score": str(as_), "team": {"id": f"id{away}", "abbreviation": away, "displayName": f"{away} U17"}, **({"shootoutScore": pens[1]} if pens else {})}]}
    if group:
        comp["group"] = {"name": f"Group {group}"}
    return {"id": eid, "date": "2026-11-20T10:00Z", "season": {"slug": slug}, "status": {"displayClock": clock, "type": {"name": status}}, "competitions": [comp]}


def test_minute_parsing():
    assert parse.minute("45'+2'") == (45, 2) and parse.minute("7'") == (7, 0) and parse.minute(None) == (None, 0)
    assert parse.clock_total("90'+4'") == 94


@pytest.mark.parametrize("slug,name,order", [("group-stage", "Group stage", 1), ("round-of-32", "Round of 32", 2), ("round-of-16", "Round of 16", 3), ("quarterfinals", "Quarter-finals", 4),
                                              ("semifinals", "Semi-finals", 5), ("third-place", "Third place", 6), ("final", "Final", 7)])
def test_stage_mapping(slug, name, order):
    assert parse.stage_of(slug) == (name, order)


def test_parse_matches_shootout_and_missing_attendance():
    m = parse.parse_matches([_event("1", "STATUS_FINAL_PEN", "round-of-16", "ARG", "ESP", 2, 2, pens=(6, 5), winner="ARG"),
                             _event("2", "STATUS_SCHEDULED", "quarterfinals", "FRA", "JPN", 0, 0, clock=None)]).set_index("match_id")
    a, b = m.loc["1"], m.loc["2"]
    assert a.is_final and a.home_score == 2 and a.home_pens == 6 and a.winner_code == "ARG" and a.stage == "Round of 16"
    assert pd.isna(a.attendance), "ESPN sends 0 when attendance is unknown"
    assert not b.is_final and pd.isna(b.home_score), "unplayed scores must be NULL, not 0"
    assert a.home_team == "ARG" and a.end_minute == 93


def _summary(keys, rosters):
    return {"keyEvents": keys, "boxscore": {"teams": []}, "rosters": rosters}


def _key(i, typ, minute, team, *athletes, shootout=False):
    return {"id": i, "type": {"text": typ}, "clock": {"displayValue": minute}, "period": {"number": 1}, "team": {"id": team}, "shootout": shootout,
            "participants": [{"athlete": {"id": a, "displayName": a.upper()}} for a in athletes]}


def _rp(pid, starter, appearances=1, **stats):
    s = {"appearances": appearances, **stats}
    return {"athlete": {"id": pid, "displayName": pid.upper()}, "starter": starter, "jersey": "9", "position": {"abbreviation": "F" if starter else "SUB"},
            "stats": [{"name": k, "value": v} for k, v in s.items()]}


def test_parse_summary_scorer_substitution_minutes_and_own_goal():
    m = parse.parse_matches([_event("1", "STATUS_FULL_TIME", "group-stage", "AAA", "BBB", 2, 0, group="A", clock="90'+0'")]).iloc[0].to_dict()
    keys = [_key("k1", "Goal", "10'", "idAAA", "scorer"), _key("k2", "Substitution", "60'", "idAAA", "on", "off"), _key("k3", "Red Card", "80'", "idBBB", "sent"),
            _key("k4", "Own Goal", "85'", "idAAA", "owngoaler"), _key("k5", "Penalty - Scored", "90'", "idBBB", "shootoutkick", shootout=True)]
    rosters = [{"team": {"id": "idAAA"}, "roster": [_rp("scorer", True, totalGoals=1), _rp("off", True), _rp("on", False)]},
               {"team": {"id": "idBBB"}, "roster": [_rp("sent", True, redCards=1), _rp("owngoaler", True, ownGoals=1)]}]
    ev, _, ro = parse.parse_summary(m, _summary(keys, rosters))
    ev, ro = pd.DataFrame(ev), pd.DataFrame(ro).set_index("player_id")
    assert "shootoutkick" not in set(ev.player_id), "shootout kicks are not match events"
    assert ev[ev.type == "Goal"].player_id.iloc[0] == "scorer"
    og = ev[ev.type == "Own goal"].iloc[0]
    assert og.team_code == "AAA", "an own goal is credited to the beneficiary"
    assert ro.loc["off", "minutes"] == 60 and ro.loc["on", "minutes"] == 30 and ro.loc["sent", "minutes"] == 80 and ro.loc["scorer", "minutes"] == 90
    assert ro.loc["off", "sub_off"] == 60 and ro.loc["on", "sub_on"] == 60, "substitution participants are (ON, OFF)"


def test_unused_substitute_has_zero_minutes():
    m = parse.parse_matches([_event("1", "STATUS_FULL_TIME", "group-stage", "AAA", "BBB", 0, 0, group="A")]).iloc[0].to_dict()
    _, _, ro = parse.parse_summary(m, _summary([], [{"team": {"id": "idAAA"}, "roster": [_rp("bench", False, appearances=0)]}]))
    assert ro[0]["minutes"] == 0 and not ro[0]["played"]


def test_fix_groups_corrects_one_mislabelled_match():
    evs = [_event(str(i), "STATUS_FULL_TIME", "group-stage", h, a, 1, 0, group=g) for i, (h, a, g) in enumerate(
        [("A1", "A2", "A"), ("A3", "A4", "A"), ("A1", "A3", "A"), ("A2", "A4", "A"), ("A1", "A4", "B"), ("A2", "A3", "A")])]  # one match mislabelled B
    fixed, changed = parse.fix_groups(parse.parse_matches(evs))
    assert set(fixed.group_letter) == {"A"} and len(changed) == 1 and changed.iloc[0].corrected_to == "A"


def _grp(results):
    rows = [{"match_id": str(i), "kickoff": f"2026-11-{20 + i}", "stage": "Group stage", "group_letter": "A", "is_final": True, "home_code": h, "away_code": a, "home_score": hs, "away_score": as_, "winner_code": None}
            for i, (h, a, hs, as_) in enumerate(results)]
    return pd.DataFrame(rows)


def test_head_to_head_beats_goal_difference():
    # X and Y both finish on 6 points. X beat Y 1-0, but Y has the better goal difference. W has 4 points, Z has 1.
    m = _grp([("X", "Y", 1, 0), ("X", "Z", 2, 0), ("Y", "Z", 3, 0), ("X", "W", 0, 3), ("Y", "W", 2, 0), ("Z", "W", 0, 0)])
    n = pd.DataFrame({"nation_code": list("XYZW"), "group_letter": "A", "group_pts": [6, 6, 1, 4], "group_gd": [-0.0, 2.0, -5.0, 3.0], "group_gf": [3.0, 5.0, 0.0, 3.0]})
    r = metrics.rank_groups(n, m).set_index("nation_code")["group_rank"]
    assert r["X"] < r["Y"], "X won the head-to-head, so X ranks above Y despite the worse goal difference"
    assert r["W"] == 3 and r["Z"] == 4


def test_elo_is_zero_sum_and_rewards_winner():
    m = _grp([("X", "Y", 3, 0), ("Y", "Z", 1, 1)])
    hist, now = metrics.elo(m)
    assert abs(now.elo.sum() - 3 * 1500) < 1e-9
    assert now.set_index("nation_code").elo["X"] > 1500 > now.set_index("nation_code").elo["Y"] - 1
    assert len(hist) == 4


def test_goal_timing_bins_stoppage_separately():
    ev = pd.DataFrame({"type": ["Goal"] * 5 + ["Yellow card"], "minute": [3, 45, 45, 90, 80, 10], "extra": [0, 0, 2, 4, 0, 0]})
    t = metrics.goal_timing(ev).set_index("bin")["goals"]
    assert t["1-15"] == 1 and t["31-45"] == 1 and t["45+"] == 1 and t["90+"] == 1 and t["76-90"] == 1 and t.sum() == 5


def test_percentiles_invert_lower_is_better():
    df = pd.DataFrame({"conceded": [1.0, 2.0, 3.0, 4.0], "scored": [1.0, 2.0, 3.0, 4.0]})
    p = metrics.percentiles(df, ["conceded", "scored"], invert=("conceded",))
    assert p.loc[0, "pct_conceded"] == 100 and p.loc[3, "pct_conceded"] == 25 and p.loc[3, "pct_scored"] == 100


def test_similar_players_excludes_target_and_ranks_twin_first():
    df = pd.DataFrame({"player_id": list("abcdef"), "x": [4.0, 4.2, -4.0, 4.0, -4.0, 0.0], "y": [4.0, 3.9, -4.0, -4.0, 4.0, 0.5]})
    s = metrics.similar(df, "a", ["x", "y"], k=2)
    assert list(s.player_id)[0] == "b" and "a" not in set(s.player_id)


def test_same_person_gate_rejects_wrong_shirt_number_match():
    assert parse.same_person(parse.norm("Zhang Junhao"), parse.norm("Junhao Zhang"))
    assert parse.same_person(parse.norm("Pape Amadou Mansour Guèye"), parse.norm("Papa Gueye"))
    assert not parse.same_person(parse.norm("Yoël-Henry Attawa"), parse.norm("Joel Anuana"))


def test_player_age_and_position_from_wikipedia():
    roster = pd.DataFrame({"player_id": ["1", "2"], "player_name": ["Ada Obi", "Ben Eze"], "team_code": ["NGA", "NGA"], "jersey": ["9", "1"], "slot": ["F", "G"],
                           "is_starter": [True, True], "is_gk_row": [False, True]})
    matches = pd.DataFrame({"home_code": ["NGA"], "home_team": ["Nigeria"], "away_code": ["BRA"], "away_team": ["Brazil"]})
    wiki = pd.DataFrame({"nation_key": ["nigeria"] * 2, "num": ["9", "1"], "name_key": ["ada obi", "ben eze"], "wiki_name": ["Ada Obi", "Ben Eze"], "wiki_pos": ["FW", "GK"],
                         "club": ["Club A", "Club B"], "dob": pd.to_datetime(["2009-11-18", "2010-01-01"])})
    p = parse.build_players(roster, wiki, matches, "2026-11-19").set_index("player_id")
    assert p.loc["1", "position_group"] == "FW" and p.loc["2", "position_group"] == "GK"
    assert p.loc["1", "age"] == 17.0 and p.loc["1", "club"] == "Club A" and p.loc["1", "match_method"] == "nation+number"
