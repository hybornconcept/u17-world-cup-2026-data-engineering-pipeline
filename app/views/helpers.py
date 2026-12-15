"""Pure helpers for dashboard display state."""

from datetime import date

import pandas as pd

NATION_CONTINENTS = {
    "Algeria": "Africa",
    "Argentina": "South America",
    "Australia": "Oceania",
    "Belgium": "Europe",
    "Brazil": "South America",
    "Cameroon": "Africa",
    "Chile": "South America",
    "China": "Asia",
    "Colombia": "South America",
    "Costa Rica": "North America",
    "Croatia": "Europe",
    "Cuba": "North America",
    "Denmark": "Europe",
    "Dominican Republic": "North America",
    "Ecuador": "South America",
    "Egypt": "Africa",
    "Fiji": "Oceania",
    "France": "Europe",
    "Greece": "Europe",
    "Haiti": "North America",
    "Honduras": "North America",
    "Italy": "Europe",
    "Ivory Coast": "Africa",
    "Jamaica": "North America",
    "Japan": "Asia",
    "Mali": "Africa",
    "Mexico": "North America",
    "Montenegro": "Europe",
    "Morocco": "Africa",
    "Mozambique": "Africa",
    "New Caledonia": "Oceania",
    "New Zealand": "Oceania",
    "Panama": "North America",
    "Qatar": "Asia",
    "Republic of Ireland": "Europe",
    "Romania": "Europe",
    "Saudi Arabia": "Asia",
    "Senegal": "Africa",
    "Serbia": "Europe",
    "South Korea": "Asia",
    "Spain": "Europe",
    "Tajikistan": "Asia",
    "Tanzania": "Africa",
    "Uganda": "Africa",
    "Uruguay": "South America",
    "Uzbekistan": "Asia",
    "Venezuela": "South America",
    "Vietnam": "Asia",
}


def tournament_has_ended(end_date, as_of):
    return as_of > date.fromisoformat(end_date)


def alive_nation_count(statuses, tournament_finished):
    if tournament_finished:
        return 0
    return int(statuses.str.startswith("Alive").sum())


def comparison_candidates(players, player_id, position_group, continents=None):
    peers = players.loc[
        (players["position_group"] == position_group)
        & (players["player_id"] != player_id)
    ]
    if continents:
        peers = peers.loc[peers["continent"].isin(continents)]
    return peers.sort_values(
        ["g_a", "minutes"], ascending=[False, True]
    )["player_id"].tolist()


def team_comparison_candidates(nations, team_name):
    peers = nations.loc[nations["team_name"] != team_name]
    return peers.sort_values(
        "elo", ascending=False, na_position="last"
    )["team_name"].tolist()
