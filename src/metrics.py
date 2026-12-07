"""FBref-style team and player statistics, tournament Elo, goal timing and auto-generated insights."""
from collections import defaultdict
import duckdb
import numpy as np
import pandas as pd

GOAL_TYPES = ("Goal", "Penalty goal", "Own goal")
STAT_AVG = ("shots", "shots_on_target", "corners", "fouls", "passes", "tackles", "clearances", "blocks", "saves", "yellow", "red", "offsides")
PER90 = ("goals", "assists", "g_a", "npg", "shots", "sot", "fouled", "fouls")


def _per(df, num, den):
    return (df[num] / df[den].replace(0, np.nan))


def player_table(roster, events, players, matches):
    """One row per athlete: playing time, standard, shooting, goalkeeping and misc stats plus per-90s (FBref categories)."""
    pm = roster[roster["played"]]
    con = duckdb.connect()
    for n, df in (("pm", pm), ("ev", events), ("pl", players), ("m", matches)):
        con.register(n, df)
    t = con.sql("""
        WITH ga AS (SELECT match_id, home_code AS code, away_score AS ga FROM m WHERE is_final
                    UNION ALL SELECT match_id, away_code, home_score FROM m WHERE is_final),
        b AS (SELECT pm.player_id, count(*) AS mp, count(*) FILTER (WHERE is_starter) AS starts, sum(minutes) AS minutes,
                     sum(goals) AS goals, sum(assists) AS assists, sum(shots) AS shots, sum(shots_on_target) AS sot, sum(fouls) AS fouls,
                     sum(fouled) AS fouled, sum(offsides) AS offsides, sum(yellow) AS yellow, sum(red) AS red, sum(own_goals) AS own_goals,
                     sum(saves) AS saves, sum(goals_conceded) AS ga, count(*) FILTER (WHERE ga.ga = 0 AND minutes >= 60 AND is_gk_row) AS cs
              FROM pm JOIN ga ON ga.match_id = pm.match_id AND ga.code = pm.team_code GROUP BY 1),
        pk AS (SELECT player_id, count(*) FILTER (WHERE type = 'Penalty goal') AS pk, count(*) FILTER (WHERE type LIKE 'Penalty%') AS pk_att
               FROM ev GROUP BY 1)
        SELECT pl.*, COALESCE(b.mp, 0) AS mp, COALESCE(b.starts, 0) AS starts, COALESCE(b.minutes, 0) AS minutes, b.* EXCLUDE (player_id, mp, starts, minutes),
               COALESCE(pk.pk, 0) AS pk, COALESCE(pk.pk_att, 0) AS pk_att
        FROM pl LEFT JOIN b USING (player_id) LEFT JOIN pk USING (player_id)""").df()
    t["n90"] = t["minutes"] / 90
    t["g_a"] = t["goals"] + t["assists"]
    t["npg"] = t["goals"] - t["pk"]
    for c in PER90:
        t[f"{c}_90"] = _per(t, c, "n90")
    t["sot_pct"] = _per(t, "sot", "shots") * 100
    t["goals_per_shot"] = _per(t, "goals", "shots")
    t["goals_per_sot"] = _per(t, "goals", "sot")
    gk = t["position_group"] == "GK"
    t["sota"] = t["saves"] + t["ga"]
    t["save_pct"] = _per(t, "saves", "sota") * 100
    t["ga_90"] = _per(t, "ga", "n90")
    t["saves_90"] = _per(t, "saves", "n90")
    t["cs_pct"] = _per(t, "cs", "mp") * 100
    for c in ("saves", "ga", "cs", "sota", "save_pct", "ga_90", "saves_90", "cs_pct"):
        t.loc[~gk, c] = np.nan
    return t


def _mini(codes, gm):
    """Points, goal difference and goals scored in the matches played only among `codes`."""
    s = {c: [0, 0, 0] for c in codes}
    for r in gm[gm["home_code"].isin(codes) & gm["away_code"].isin(codes)].itertuples():
        for c, gf, ga in ((r.home_code, r.home_score, r.away_score), (r.away_code, r.away_score, r.home_score)):
            s[c][0] += 3 if gf > ga else 1 if gf == ga else 0
            s[c][1] += gf - ga
            s[c][2] += gf
    return s


def rank_groups(n, matches):
    """FIFA order: points, then head-to-head (points, GD, GF) among teams level on points, then overall GD and GF. Matches ESPN's table for 48 of 48 teams."""
    gm = matches[(matches["stage"] == "Group stage") & matches["is_final"]]
    h = {}
    for letter, df in n.groupby("group_letter"):
        for _, tied in df.groupby("group_pts"):
            h.update(_mini(list(tied["nation_code"]), gm[gm["group_letter"] == letter]))
    n = n.assign(**dict(zip(("h_pts", "h_gd", "h_gf"), zip(*n["nation_code"].map(lambda c: h.get(c, [0, 0, 0]))))))
    n = n.sort_values(["group_letter", "group_pts", "h_pts", "h_gd", "h_gf", "group_gd", "group_gf"], ascending=[True] + [False] * 6)
    n["group_rank"] = n.groupby("group_letter").cumcount() + 1
    return n.drop(columns=["h_pts", "h_gd", "h_gf"])


def team_table(matches, tms, elo_now):
    """One row per nation: record, group table, per-match team stats FOR and AGAINST, passing / defending ratios, Elo."""
    con = duckdb.connect()
    con.register("m", matches)
    con.register("t", tms)
    avg = ", ".join(f"avg(t.{s}) AS {s}_pm, avg(o.{s}) AS {s}_against_pm" for s in STAT_AVG)
    f = lambda cond: f"FROM m WHERE {cond}"
    sides = f"""SELECT match_id, stage, stage_order, group_letter, home_code AS code, away_code AS opp, home_score AS gf, away_score AS ga, winner_code {f("is_final")}
                UNION ALL SELECT match_id, stage, stage_order, group_letter, away_code, home_code, away_score, home_score, winner_code {f("is_final")}"""
    rec = con.sql(f"""
        WITH s AS ({sides})
        SELECT code AS nation_code, count(*) AS mp, count(*) FILTER (WHERE gf > ga) AS w, count(*) FILTER (WHERE gf = ga) AS d, count(*) FILTER (WHERE gf < ga) AS l,
               count(*) FILTER (WHERE gf = ga AND winner_code = code) AS pen_wins, sum(gf) AS gf, sum(ga) AS ga, sum(gf - ga) AS gd,
               count(*) FILTER (WHERE ga = 0) AS cs, any_value(group_letter) FILTER (WHERE stage = 'Group stage') AS group_letter,
               3 * count(*) FILTER (WHERE stage = 'Group stage' AND gf > ga) + count(*) FILTER (WHERE stage = 'Group stage' AND gf = ga) AS group_pts,
               sum(gf - ga) FILTER (WHERE stage = 'Group stage') AS group_gd, sum(gf) FILTER (WHERE stage = 'Group stage') AS group_gf,
               any_value(stage ORDER BY stage_order DESC) AS furthest_stage,
               any_value(stage ORDER BY stage_order DESC) FILTER (WHERE stage <> 'Group stage' AND (gf < ga OR (gf = ga AND winner_code <> code))) AS lost_in,
               count(*) FILTER (WHERE stage = 'Final' AND winner_code = code) AS won_final
        FROM s GROUP BY 1""").df()
    names = pd.concat([matches[["home_code", "home_team"]].set_axis(["nation_code", "team_name"], axis=1), matches[["away_code", "away_team"]].set_axis(["nation_code", "team_name"], axis=1)]).drop_duplicates("nation_code")
    ks = matches[~matches["is_final"] & (matches["stage"] != "Group stage")]
    pending = {c: s for s, a, b in zip(ks["stage"], ks["home_code"], ks["away_code"]) for c in (a, b)}
    group_done = bool(matches.loc[matches["stage"] == "Group stage", "is_final"].all())
    stats = con.sql(f"""SELECT t.team_code AS nation_code, count(*) AS stat_matches, avg(t.possession_pct) AS possession_pct, {avg},
                               sum(t.passes_completed) * 100.0 / sum(t.passes) AS pass_pct, sum(t.tackles_won) * 100.0 / sum(t.tackles) AS tackle_pct,
                               sum(o.passes_completed) * 100.0 / sum(o.passes) AS pass_pct_against, sum(t.pk_goals) AS pk_goals, sum(t.pk_shots) AS pk_shots
                        FROM t JOIN t o ON o.match_id = t.match_id AND o.team_code = t.opponent_code GROUP BY 1""").df()
    n = names.merge(rec, on="nation_code", how="left").merge(stats, on="nation_code", how="left").merge(elo_now, on="nation_code", how="left")
    n = rank_groups(n, matches)
    def status(r):
        if r.won_final == 1:
            return "Champion"
        if r.nation_code in pending:
            return f"Alive - {pending[r.nation_code]}"
        if pd.notna(r.lost_in):
            return "Runner-up" if r.lost_in == "Final" else f"Out - {r.lost_in}"
        return "Out - Group stage" if group_done else "Group stage"
    n["status"] = n.apply(status, axis=1)
    n["goals_per_shot"] = n["gf"] / (n["shots_pm"] * n["stat_matches"])
    n["sot_share"] = n["shots_on_target_pm"] / (n["shots_on_target_pm"] + n["shots_on_target_against_pm"]) * 100
    n["shot_share"] = n["shots_pm"] / (n["shots_pm"] + n["shots_against_pm"]) * 100
    n["gf_pm"], n["ga_pm"] = n["gf"] / n["mp"], n["ga"] / n["mp"]
    return n.sort_values(["group_letter", "group_rank"]).reset_index(drop=True)


def elo(matches, k=30, base=1500):
    """Tournament Elo from results. Goal-difference multiplier; a shootout counts as a draw. Neutral venue (no home edge)."""
    r, hist = defaultdict(lambda: float(base)), []
    for m in matches[matches["is_final"]].sort_values(["kickoff", "match_id"]).itertuples():
        a, b = m.home_code, m.away_code
        ea = 1 / (1 + 10 ** ((r[b] - r[a]) / 400))
        sa = 1.0 if m.home_score > m.away_score else 0.0 if m.home_score < m.away_score else 0.5
        gd = abs(m.home_score - m.away_score)
        delta = k * (1 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8) * (sa - ea)
        for code, opp, change in ((a, b, delta), (b, a, -delta)):
            hist.append({"match_id": m.match_id, "kickoff": m.kickoff, "stage": m.stage, "team_code": code, "opponent_code": opp,
                         "elo_before": r[code], "elo_after": r[code] + change})
        r[a] += delta
        r[b] -= delta
    return pd.DataFrame(hist), pd.DataFrame({"nation_code": list(r), "elo": list(r.values())})


def goal_timing(events):
    g = events[events["type"].isin(GOAL_TYPES) & events["minute"].notna()].copy()
    order = ["1-15", "16-30", "31-45", "45+", "46-60", "61-75", "76-90", "90+"]
    def label(r):
        if r.extra > 0:
            return "45+" if r.minute <= 45 else "90+"
        return order[min(int((r.minute - 1) // 15), 5) + (1 if r.minute > 45 else 0)] if r.minute <= 90 else "90+"
    g["bin"] = g.apply(label, axis=1)
    return g.groupby("bin").size().reindex(order, fill_value=0).rename("goals").reset_index()


def percentiles(df, cols, invert=()):
    """0-100 percentile of each column within df (higher = better). `invert` flips lower-is-better metrics."""
    out = df.copy()
    for c in cols:
        out[f"pct_{c}"] = df[c].rank(pct=True, ascending=c not in invert) * 100
    return out


def similar(df, target_id, cols, k=5):
    z = (df[cols] - df[cols].mean()) / df[cols].std(ddof=0).replace(0, np.nan)
    z = z.fillna(0)
    v = z.loc[df["player_id"] == target_id].to_numpy()
    if not len(v):
        return df.head(0)
    sim = (z.to_numpy() @ v[0]) / (np.linalg.norm(z.to_numpy(), axis=1) * np.linalg.norm(v[0]) + 1e-9)
    return df.assign(similarity=sim)[df["player_id"] != target_id].nlargest(k, "similarity")


def insights(matches, events, roster, tms):
    fm = matches[matches["is_final"]]
    g = events[events["type"].isin(GOAL_TYPES)]
    out = [("Goals per match", f"{(fm.home_score + fm.away_score).sum() / len(fm):.2f}", f"{int((fm.home_score + fm.away_score).sum())} goals in {len(fm)} matches")]
    late = (g["minute"] >= 76).mean() * 100
    out.append(("Goals from the 76th minute on", f"{late:.0f}%", "includes second-half stoppage time"))
    starters = roster[roster["played"]].set_index(["match_id", "player_id"])["is_starter"]
    sc = events[events["type"].isin(("Goal", "Penalty goal"))].join(starters, on=["match_id", "player_id"])
    out.append(("Goals scored by substitutes", f"{(~sc['is_starter'].fillna(True).astype(bool)).mean() * 100:.0f}%", f"{int((~sc['is_starter'].fillna(True).astype(bool)).sum())} of {len(sc)} non-own goals"))
    pk = events[events["type"].str.startswith("Penalty")]
    out.append(("Penalty conversion", f"{(pk['type'] == 'Penalty goal').mean() * 100:.0f}%", f"{int((pk['type'] == 'Penalty goal').sum())} scored from {len(pk)} penalties awarded in play"))
    both_scored = ((fm["home_score"] > 0) & (fm["away_score"] > 0)).sum()
    out.append(("Both teams scored", f"{both_scored / len(fm) * 100:.0f}%", f"{both_scored} of {len(fm)} finished matches"))
    d = tms.merge(fm[["match_id", "home_code", "home_score", "away_score"]], on="match_id")
    d["margin"] = np.where(d.team_code == d.home_code, d.home_score - d.away_score, d.away_score - d.home_score)
    o = d.merge(
        d[["match_id", "team_code", "possession_pct"]].rename(
            columns={"team_code": "opponent_code", "possession_pct": "o_possession_pct"}
        ),
        on=["match_id", "opponent_code"],
    )
    dec = o[o["margin"] != 0]
    n_dec = len(dec) // 2
    lead = dec[dec["possession_pct"] != dec["o_possession_pct"]]
    note = f"of {n_dec} matches with a winner inside 90 min (50% = coin flip)"
    out.append((
        "More possession won",
        f"{((lead['possession_pct'] > lead['o_possession_pct']) == (lead['margin'] > 0)).mean() * 100:.0f}%",
        note,
    ))
    return out
