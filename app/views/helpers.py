"""Pure helpers for dashboard display state."""

from datetime import date

import pandas as pd


def tournament_has_ended(end_date, as_of):
    return as_of > date.fromisoformat(end_date)


def alive_nation_count(statuses, tournament_finished):
    if tournament_finished:
        return 0
    return int(statuses.str.startswith("Alive").sum())


def comparison_candidates(players, player_id, position_group):
    peers = players.loc[
        (players["position_group"] == position_group)
        & (players["player_id"] != player_id)
    ]
    return peers.sort_values(
        ["g_a", "minutes"], ascending=[False, True]
    )["player_id"].tolist()


def team_comparison_candidates(nations, team_name):
    peers = nations.loc[nations["team_name"] != team_name]
    return peers.sort_values(
        "elo", ascending=False, na_position="last"
    )["team_name"].tolist()
