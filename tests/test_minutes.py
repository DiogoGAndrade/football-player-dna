import numpy as np
import pandas as pd
import pytest

from fpdna.audit.minutes import (
    MatchClock,
    clock_to_period,
    events_outside_interval,
    is_regulation_event,
    reconstruct_minutes,
)


@pytest.mark.parametrize(
    ("minute", "has_et", "expected"),
    [
        (30, False, ("1H", 30.0)),
        (45, False, ("1H", 45.0)),
        (46, False, ("2H", 0.0)),  # half-time change
        (60, False, ("2H", 15.0)),
        (94, False, ("2H", 49.0)),  # stoppage time stays in 2H without extra time
        (94, True, ("E1", 4.0)),
        (110, True, ("E2", 5.0)),
    ],
)
def test_clock_to_period(minute, has_et, expected):
    assert clock_to_period(minute, has_et) == expected


def test_is_regulation_event():
    period = pd.Series(["1H", "1H", "2H", "E1", "E1", "P"])
    sec = pd.Series([45 * 60, 45 * 60 + 1, 47 * 60, 15 * 60, 16 * 60, 10])
    assert is_regulation_event(period, sec).tolist() == [True, False, False, True, False, False]


def test_match_clock_clamps_to_period_length():
    clock = MatchClock({"1H": 46.0, "2H": 48.0, "E1": np.nan, "E2": np.nan})
    assert clock.total_actual == pytest.approx(94.0)
    assert clock.total_nominal == pytest.approx(90.0)
    # Minute 60 -> 15 min into 2H.
    assert clock.elapsed(60) == pytest.approx((46.0 + 15.0, 45.0 + 15.0))
    # Minute 99 in a 48-minute second half clamps to the end of the match.
    assert clock.elapsed(99) == pytest.approx((94.0, 90.0))


def _match():
    lengths = pd.DataFrame({"1H": [46.0], "2H": [48.0], "E1": [np.nan], "E2": [np.nan]},
                           index=pd.Index([1], name="match_id"))
    apps = pd.DataFrame([
        # player 10 plays the whole match
        {"match_id": 1, "team_id": 7, "player_id": 10, "status": "starter", "red_cards": 0.0},
        # player 11 is replaced at minute 60 by player 20
        {"match_id": 1, "team_id": 7, "player_id": 11, "status": "starter", "red_cards": 0.0},
        {"match_id": 1, "team_id": 7, "player_id": 20, "status": "bench", "red_cards": 0.0},
        # player 12 is sent off at minute 70
        {"match_id": 1, "team_id": 7, "player_id": 12, "status": "starter", "red_cards": 70.0},
        # player 13 is replaced at half-time (minute 46) by player 21
        {"match_id": 1, "team_id": 7, "player_id": 13, "status": "starter", "red_cards": 0.0},
        {"match_id": 1, "team_id": 7, "player_id": 21, "status": "bench", "red_cards": 0.0},
        # player 22 is never used
        {"match_id": 1, "team_id": 7, "player_id": 22, "status": "bench", "red_cards": 0.0},
    ])
    subs = pd.DataFrame([
        {"match_id": 1, "team_id": 7, "player_in": 20, "player_out": 11, "minute": 60},
        {"match_id": 1, "team_id": 7, "player_in": 21, "player_out": 13, "minute": 46},
    ])
    return apps, subs, lengths


def test_reconstruct_minutes_cases():
    apps, subs, lengths = _match()
    m = reconstruct_minutes(apps, subs, lengths).set_index("player_id")
    assert m.loc[10, "minutes_nominal"] == pytest.approx(90.0)
    assert m.loc[10, "minutes_actual"] == pytest.approx(94.0)
    assert m.loc[11, "minutes_nominal"] == pytest.approx(60.0)
    assert m.loc[20, "minutes_nominal"] == pytest.approx(30.0)
    assert m.loc[11, "minutes_actual"] + m.loc[20, "minutes_actual"] == pytest.approx(94.0)
    assert m.loc[12, "end_reason"] == "sent_off"
    assert m.loc[12, "minutes_nominal"] == pytest.approx(70.0)
    assert m.loc[13, "minutes_actual"] == pytest.approx(46.0)  # whole first half
    assert m.loc[21, "minutes_actual"] == pytest.approx(48.0)  # whole second half
    assert m.loc[22, "minutes_actual"] == 0.0
    assert m.loc[22, "end_reason"] == "unused"


def test_red_card_after_substitution_is_ignored():
    apps, subs, lengths = _match()
    apps.loc[apps["player_id"] == 11, "red_cards"] = 80.0  # e.g. a card shown on the bench
    m = reconstruct_minutes(apps, subs, lengths).set_index("player_id")
    assert m.loc[11, "end_reason"] == "subbed_off"
    assert m.loc[11, "minutes_nominal"] == pytest.approx(60.0)


def test_events_outside_interval_flags_impossible_events():
    apps, subs, lengths = _match()
    m = reconstruct_minutes(apps, subs, lengths)
    events = pd.DataFrame([
        # substitute 20 acts at minute 30 of 1H: before coming on -> flagged
        {"match_id": 1, "player_id": 20, "period": "1H", "event_sec": 30 * 60},
        # substitute 20 acts 20 min into 2H: fine
        {"match_id": 1, "player_id": 20, "period": "2H", "event_sec": 20 * 60},
        # player 11 acts 14 min into 2H (minute 59): fine
        {"match_id": 1, "player_id": 11, "period": "2H", "event_sec": 14 * 60},
        # unattributed events are ignored
        {"match_id": 1, "player_id": 0, "period": "1H", "event_sec": 10.0},
    ])
    out = events_outside_interval(events, m, lengths)
    assert len(out) == 1
    assert out.iloc[0]["player_id"] == 20
