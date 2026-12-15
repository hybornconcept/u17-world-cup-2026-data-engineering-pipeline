from datetime import date

import pandas as pd

from app.views.helpers import (
    alive_nation_count,
    comparison_candidates,
    team_comparison_candidates,
    tournament_has_ended,
)


def test_tournament_completion_controls_alive_count():
    statuses = pd.Series(["Alive - Final", "Champion", "Out - Final"])

    assert not tournament_has_ended("2026-12-13", date(2026, 12, 13))
    assert tournament_has_ended("2026-12-13", date(2026, 12, 14))
    assert alive_nation_count(statuses, tournament_finished=False) == 1
    assert alive_nation_count(statuses, tournament_finished=True) == 0


def test_comparison_candidates_include_unfiltered_same_position_players():
    players = pd.DataFrame(
        {
            "player_id": ["selected", "best-peer", "other-peer", "other-position"],
            "position_group": ["FW", "FW", "FW", "MF"],
            "g_a": [9, 7, 5, 10],
            "minutes": [400, 300, 200, 500],
        }
    )

    assert comparison_candidates(players, "selected", "FW") == [
        "best-peer",
        "other-peer",
    ]


def test_comparison_candidates_can_be_limited_to_selected_continents():
    players = pd.DataFrame(
        {
            "player_id": ["selected", "same-continent", "other-continent"],
            "position_group": ["FW", "FW", "FW"],
            "continent": ["Africa", "Africa", "Europe"],
            "g_a": [9, 7, 5],
            "minutes": [400, 300, 200],
        }
    )

    assert comparison_candidates(
        players,
        "selected",
        "FW",
        continents=["Africa"],
    ) == ["same-continent"]


def test_team_comparison_candidates_exclude_selected_team_and_rank_by_elo():
    nations = pd.DataFrame(
        {
            "team_name": ["Selected", "Lower Elo", "Higher Elo"],
            "elo": [1700, 1500, 1650],
        }
    )

    assert team_comparison_candidates(nations, "Selected") == [
        "Higher Elo",
        "Lower Elo",
    ]
