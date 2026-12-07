"""Raw ESPN / Wikipedia payloads -> tidy DataFrames. Pure functions, no network, no disk writes."""
import re
import unicodedata
from difflib import SequenceMatcher
from io import StringIO
import pandas as pd
from lxml import html
from .config import FINAL_STATUSES

STAGES = (("group", "Group stage", 1), ("32", "Round of 32", 2), ("16", "Round of 16", 3), ("quarter", "Quarter-finals", 4),
          ("semi", "Semi-finals", 5), ("third", "Third place", 6), ("3rd", "Third place", 6), ("final", "Final", 7))
EVENT_TYPES = {"Goal": "Goal", "Penalty - Scored": "Penalty goal", "Own Goal": "Own goal", "Yellow Card": "Yellow card",
               "Red Card": "Red card", "Substitution": "Substitution", "Penalty - Missed": "Penalty missed", "Penalty - Saved": "Penalty saved"}
TEAM_STATS = {"totalShots": "shots", "shotsOnTarget": "shots_on_target", "possessionPct": "possession_pct", "accuratePasses": "passes_completed",
              "totalPasses": "passes", "wonCorners": "corners", "foulsCommitted": "fouls", "offsides": "offsides", "yellowCards": "yellow",
              "redCards": "red", "saves": "saves", "blockedShots": "blocks", "effectiveTackles": "tackles_won", "totalTackles": "tackles",
              "totalClearance": "clearances", "penaltyKickGoals": "pk_goals", "penaltyKickShots": "pk_shots"}
PLAYER_STATS = {"totalGoals": "goals", "goalAssists": "assists", "totalShots": "shots", "shotsOnTarget": "shots_on_target", "foulsCommitted": "fouls",
                "foulsSuffered": "fouled", "offsides": "offsides", "yellowCards": "yellow", "redCards": "red", "ownGoals": "own_goals",
                "saves": "saves", "goalsConceded": "goals_conceded"}
SLOT_GROUP = {"G": "GK", "CD": "DF", "CD-L": "DF", "CD-R": "DF", "LB": "DF", "RB": "DF", "SW": "DF", "DM": "MF", "CM": "MF", "CM-L": "MF",
              "CM-R": "MF", "LM": "MF", "RM": "MF", "AM": "MF", "AM-L": "MF", "AM-R": "MF", "M": "MF", "F": "FW", "CF-L": "FW", "CF-R": "FW",
              "LF": "FW", "RF": "FW", "RCF": "FW"}
NATION_ALIASES = {"ivory coast": "cote d ivoire"}  # ESPN name -> Wikipedia name (both normalised)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c)).lower()).strip()


def minute(display):
    """ESPN clock text -> (minute, stoppage). "45'+2'" -> (45, 2); "7'" -> (7, 0)."""
    m = re.match(r"\s*(\d+)'(?:\+(\d+)')?", str(display or ""))
    return (int(m[1]), int(m[2] or 0)) if m else (None, 0)


def clock_total(display):
    base, extra = minute(display)
    return None if base is None else base + extra


def stage_of(slug):
    s = (slug or "").lower()
    for key, name, order in STAGES:
        if key in s:
            return name, order
    return s.replace("-", " ").title() or "Unknown", 9


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _int(v):
    n = _num(v)
    return None if n is None else int(n)


def _name(team):
    return re.sub(r"\s+U-?17$", "", team.get("displayName") or team.get("name") or "")


def parse_matches(events):
    rows = []
    for ev in events:
        comp = (ev.get("competitions") or [{}])[0]
        sides = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        if "home" not in sides or "away" not in sides:
            continue
        status = ev["status"]["type"]["name"]
        final = status in FINAL_STATUSES
        stage, order = stage_of((ev.get("season") or {}).get("slug"))
        venue = comp.get("venue") or ev.get("venue") or {}
        row = {"match_id": str(ev["id"]), "kickoff": ev["date"], "date": ev["date"][:10], "status": status, "is_final": final,
               "stage": stage, "stage_order": order, "group_letter": (comp.get("group") or {}).get("name", "").replace("Group ", "") or None,
               "venue": venue.get("fullName") or venue.get("displayName") or "", "attendance": _int(comp.get("attendance")) or None,  # ESPN sends 0 when unknown
               "end_minute": clock_total(ev["status"].get("displayClock")) if final else None}
        for side, c in sides.items():
            t = c["team"]
            row.update({f"{side}_id": str(t["id"]), f"{side}_code": t["abbreviation"], f"{side}_team": _name(t),
                        f"{side}_score": _int(c.get("score")) if final else None, f"{side}_pens": _int(c.get("shootoutScore")) if final else None})
        row["winner_code"] = next((c["team"]["abbreviation"] for c in sides.values() if c.get("winner")), None) if final else None
        rows.append(row)
    return pd.DataFrame(rows).sort_values(["kickoff", "match_id"]).reset_index(drop=True)


def fix_groups(matches):
    """ESPN mislabels some group matches. A team's group is the modal label over its own group matches; return corrected matches plus the corrections."""
    g = matches[matches["stage"] == "Group stage"]
    long = pd.concat([g[["home_code", "group_letter"]].set_axis(["code", "grp"], axis=1), g[["away_code", "group_letter"]].set_axis(["code", "grp"], axis=1)])
    team_group = long.groupby("code")["grp"].agg(lambda s: s.mode().iat[0])
    hg, ag = matches["home_code"].map(team_group), matches["away_code"].map(team_group)
    ok = (matches["stage"] == "Group stage") & (hg == ag)
    fixed = matches.assign(group_letter=matches["group_letter"].where(~ok, hg))
    changed = matches[ok & (matches["group_letter"] != hg)].assign(corrected_to=hg[ok & (matches["group_letter"] != hg)])
    return fixed, changed


def parse_summary(m, d):
    """One finished match -> (events, team_stats, roster rows). `m` is that match's row from parse_matches."""
    codes = {m["home_id"]: m["home_code"], m["away_id"]: m["away_code"]}
    other = {m["home_code"]: m["away_code"], m["away_code"]: m["home_code"]}
    events = []
    for k in d.get("keyEvents") or []:
        if k.get("shootout") or k["type"]["text"] not in EVENT_TYPES:
            continue
        label = (k.get("clock") or {}).get("displayValue")
        base, extra = minute(label)
        ps = [p["athlete"] for p in k.get("participants") or [] if p.get("athlete")]
        events.append({"match_id": m["match_id"], "event_id": k["id"], "type": EVENT_TYPES[k["type"]["text"]], "minute": base, "extra": extra,
                       "minute_label": label, "period": (k.get("period") or {}).get("number"), "team_code": codes.get(str((k.get("team") or {}).get("id"))),
                       "player_id": ps[0]["id"] if ps else None, "player_name": ps[0]["displayName"] if ps else None,
                       "related_player_id": ps[1]["id"] if len(ps) > 1 else None})  # Substitution: player = ON, related = OFF
    team_rows = []
    for t in (d.get("boxscore") or {}).get("teams") or []:
        code = codes.get(str(t["team"]["id"]), t["team"].get("abbreviation"))
        st = {x["name"]: _num(x.get("displayValue")) for x in t.get("statistics") or []}
        team_rows.append({"match_id": m["match_id"], "team_code": code, "opponent_code": other.get(code), **{v: st.get(k) for k, v in TEAM_STATS.items()}})
    on = {e["player_id"]: e["minute"] + e["extra"] for e in events if e["type"] == "Substitution"}
    off = {e["related_player_id"]: e["minute"] + e["extra"] for e in events if e["type"] == "Substitution"}
    red = {e["player_id"]: e["minute"] + e["extra"] for e in events if e["type"] == "Red card"}
    end = m["end_minute"] if pd.notna(m["end_minute"]) else 90
    roster_rows = []
    for ro in d.get("rosters") or []:
        code = codes.get(str(ro["team"]["id"]), ro["team"].get("abbreviation"))
        for p in ro.get("roster") or []:
            st = {x["name"]: x.get("value") for x in p.get("stats") or []}
            pid, played = p["athlete"]["id"], st.get("appearances") == 1
            start = 0 if p.get("starter") else on.get(pid)
            stop = min(x for x in (off.get(pid), red.get(pid), end) if x is not None)
            roster_rows.append({"match_id": m["match_id"], "player_id": pid, "player_name": p["athlete"]["displayName"], "team_code": code,
                                "opponent_code": other.get(code), "jersey": str(p.get("jersey") or ""), "slot": (p.get("position") or {}).get("abbreviation"),
                                "is_starter": bool(p.get("starter")), "played": played, "is_gk_row": "saves" in st,
                                "sub_on": on.get(pid), "sub_off": off.get(pid), "red_minute": red.get(pid),
                                "minutes": max(0, stop - start) if played and start is not None else 0,
                                **{v: st.get(k, 0) or 0 for k, v in PLAYER_STATS.items()}})
    return events, team_rows, roster_rows


def parse_wiki(text):
    """Squad tables -> one row per player. Each table takes the nearest preceding <h3> as its nation, so stray tables cannot shift the pairing."""
    doc = html.fromstring(text)
    parts = [pd.read_html(StringIO(html.tostring(t, encoding="unicode")))[0].assign(nation=t.xpath("preceding::h3[1]")[0].text_content().strip())
             for t in doc.xpath("//table[.//th[contains(., 'Date of birth')]]")]
    w = pd.concat(parts, ignore_index=True)
    w.columns = [str(c).strip() for c in w.columns]
    dob = w["Date of birth (age)"].astype(str)
    iso = dob.str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    dmy = pd.to_datetime(dob.str.extract(r"(\d{1,2} [A-Za-z]+ \d{4})")[0], format="%d %B %Y", errors="coerce")
    return pd.DataFrame({"nation_key": w["nation"].map(norm), "num": pd.to_numeric(w["No."], errors="coerce").astype("Int64").astype(str),
                         "name_key": w["Player"].map(norm), "wiki_name": w["Player"], "wiki_pos": w["Pos."], "club": w["Club"].astype(str).str.replace(r"\[.*?\]", "", regex=True).str.strip(),
                         "dob": pd.to_datetime(iso, errors="coerce").fillna(dmy)})


def same_person(a, b):
    ta, tb = {t for t in a.split() if len(t) > 2}, {t for t in b.split() if len(t) > 2}
    return bool(ta & tb) or SequenceMatcher(None, a, b).ratio() >= 0.6


def build_players(roster, wiki, matches, start_date):
    """One row per ESPN athlete (the key), enriched with Wikipedia DOB / club / position. Match order: nation+shirt number gated by a name check, then exact nation+name."""
    a = roster.groupby("player_id").agg(player_name=("player_name", "first"), team_code=("team_code", "first"), jersey=("jersey", "first"),
                                        is_gk=("is_gk_row", "any")).reset_index()
    names = pd.concat([matches[["home_code", "home_team"]].set_axis(["code", "team"], axis=1), matches[["away_code", "away_team"]].set_axis(["code", "team"], axis=1)])
    a["nation"] = a["team_code"].map(names.drop_duplicates("code").set_index("code")["team"])
    a["name_key"] = a["player_name"].map(norm)
    slots = roster[roster["is_starter"]].groupby("player_id")["slot"].agg(lambda s: s.map(SLOT_GROUP).mode().iat[0] if s.map(SLOT_GROUP).notna().any() else None)
    a["slot_group"] = a["player_id"].map(slots)
    by_num = {(w.nation_key, w.num): w for w in wiki.itertuples()}
    by_name = {(w.nation_key, w.name_key): w for w in wiki.itertuples()}
    out = []
    for r in a.itertuples():
        nk = NATION_ALIASES.get(norm(r.nation), norm(r.nation))
        hit, how = by_num.get((nk, r.jersey)), "nation+number"
        if hit is None or not same_person(r.name_key, hit.name_key):
            hit, how = by_name.get((nk, r.name_key)), "nation+name"
        out.append({"dob": hit.dob if hit else pd.NaT, "club": hit.club if hit else None, "wiki_pos": hit.wiki_pos if hit else None, "match_method": how if hit else "none"})
    a = pd.concat([a.reset_index(drop=True), pd.DataFrame(out)], axis=1)
    pos = a["wiki_pos"].map({"GK": "GK", "DF": "DF", "MF": "MF", "FW": "FW"})
    a["position_group"] = pd.Series("GK", index=a.index).where(a["is_gk"], pos.fillna(a["slot_group"]).fillna("UNK"))
    a["age"] = ((pd.Timestamp(start_date) - a["dob"]).dt.days / 365.25).round(1)
    return a.drop(columns=["name_key", "slot_group", "wiki_pos", "is_gk"])
