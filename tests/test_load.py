import pandas as pd

from fpdna.data.load import _nullable_int, parse_events, parse_matches

MATCH = {
    "wyId": 1, "competitionId": 524, "seasonId": 181248, "gameweek": 1, "roundId": 9,
    "dateutc": "2017-08-19 16:00:00", "status": "Played", "duration": "Regular", "winner": 7,
    "label": "A - B, 1 - 0",
    "teamsData": {
        "7": {"teamId": 7, "side": "home", "hasFormation": 1, "score": 1, "scoreHT": 0,
              "scoreET": 0, "scoreP": 0, "coachId": 1,
              "formation": {
                  "lineup": [{"playerId": 10, "goals": "1", "ownGoals": "0",
                              "yellowCards": "34", "redCards": "0"}],
                  "bench": [{"playerId": 20, "goals": "null", "ownGoals": "0",
                             "yellowCards": "0", "redCards": "0"}],
                  "substitutions": [{"playerIn": 20, "playerOut": 10, "minute": 61}]}},
        "8": {"teamId": 8, "side": "away", "hasFormation": 1, "score": 0, "scoreHT": 0,
              "scoreET": 0, "scoreP": 0, "coachId": 2,
              "formation": {"lineup": [], "bench": [], "substitutions": "null"}},
    },
}


def test_nullable_int():
    assert _nullable_int("0") == 0.0
    assert _nullable_int("67") == 67.0
    assert pd.isna(_nullable_int("null"))
    assert pd.isna(_nullable_int(None))


def test_parse_matches_flattens_lineups_cards_and_subs():
    t = parse_matches([MATCH], "Italy")
    assert len(t["matches"]) == 1
    assert set(t["team_matches"]["team_id"]) == {7, 8}
    ap = t["appearances"].set_index("player_id")
    assert ap.loc[10, "status"] == "starter"
    assert ap.loc[10, "yellow_cards"] == 34.0  # card fields hold the clock minute
    assert pd.isna(ap.loc[20, "goals"])
    assert t["substitutions"].iloc[0]["minute"] == 61
    # the literal string "null" for substitutions is treated as no substitutions
    assert t["team_matches"].set_index("team_id").loc[8, "n_subs"] == 0


def test_parse_events_handles_offside_and_single_position():
    rows = [
        {"id": 1, "matchId": 1, "teamId": 7, "playerId": 10, "eventId": 8, "eventName": "Pass",
         "subEventId": 85, "subEventName": "Simple pass", "matchPeriod": "1H", "eventSec": 2.5,
         "positions": [{"x": 49, "y": 50}, {"x": 38, "y": 58}], "tags": [{"id": 1801}]},
        {"id": 2, "matchId": 1, "teamId": 7, "playerId": 10, "eventId": 6, "eventName": "Offside",
         "subEventId": "", "subEventName": "", "matchPeriod": "2H", "eventSec": 3,
         "positions": [{"x": 80, "y": 40}], "tags": []},
    ]
    df = parse_events(rows, "Italy")
    assert df.loc[0, "end_x"] == 38
    assert df.loc[0, "tags"] == [1801]
    assert pd.isna(df.loc[1, "subtype_id"])
    assert pd.isna(df.loc[1, "end_x"])
    assert df.loc[1, "n_positions"] == 1
    assert df["event_sec"].dtype == "float64"
