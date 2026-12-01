"""Synthetic match data for Phase 1.1 unit tests. Every rule case has a known answer."""

from __future__ import annotations

import numpy as np
import pandas as pd

LENGTHS = pd.DataFrame({"1H": [46.0, 45.5], "2H": [48.0, 47.0], "E1": [np.nan, np.nan],
                        "E2": [np.nan, np.nan]}, index=pd.Index([1, 2], name="match_id"))

_EV_ID = iter(range(1000, 9999))


def ev(match, team, player, period, sec, type_name="Pass", subtype="Simple pass",
       x=50.0, y=50.0, end_x=60.0, end_y=50.0, n_pos=2, tags=(1801,), league="Italy"):
    type_ids = {"Pass": 8, "Duel": 1, "Shot": 10, "Free Kick": 3, "Others on the ball": 7,
                "Interruption": 5, "Offside": 6, "Save attempt": 9, "Foul": 2}
    return {"event_id": next(_EV_ID), "match_id": match, "team_id": team, "player_id": player,
            "type_id": type_ids[type_name], "type_name": type_name,
            "subtype_id": None if subtype is None else 1, "subtype_name": subtype,
            "period": period, "event_sec": float(sec), "n_positions": n_pos, "x": x, "y": y,
            "end_x": end_x if n_pos > 1 else None, "end_y": end_y if n_pos > 1 else None,
            "tags": list(tags), "file_key": league}


def events() -> pd.DataFrame:
    rows = [
        # match 1, team 7
        ev(1, 7, 10, "1H", 10 * 60),                     # starter, regulation
        ev(1, 7, 10, "2H", 47 * 60),                     # stoppage time: actual basis only
        ev(1, 7, 20, "2H", 14.5 * 60),                   # 0.5 min before recorded entry (R10p)
        ev(1, 7, 20, "2H", 30 * 60),
        ev(1, 7, 21, "2H", 10 * 60),                     # 15 min before entry (R10c)
        ev(1, 7, 21, "2H", 40 * 60),
        ev(1, 7, 23, "2H", 36 * 60),                     # unrecorded sub, playerIn=0 (R09)
        ev(1, 7, 10, "1H", 20 * 60, "Free Kick", "Corner", x=100, y=100,
           end_x=90, end_y=50),                          # set piece; corner start exempt
        # match 1, team 8
        ev(1, 8, 30, "1H", 5 * 60, "Shot", "Shot", x=88, y=45, end_x=100, end_y=100),
        ev(1, 8, 30, "1H", 6 * 60, "Pass", "Cross", end_x=0, end_y=0),   # R04b end
        ev(1, 8, 31, "2H", 20.5 * 60),                   # unrecorded sub, no record (R08)
        ev(1, 8, 0, "1H", 7 * 60, "Duel", "Ground defending duel"),      # R07
        ev(1, 8, 30, "1H", 8 * 60, "Pass", "Simple pass", x=-1, y=101),  # R02
        ev(1, 8, 30, "1H", 9 * 60, "Offside", None, n_pos=1),            # R05, R03
        # match 2 (other league for player 10), team 7
        ev(2, 7, 10, "1H", 30 * 60, league="Spain"),
        ev(2, 7, 10, "P", 10, "Shot", "Shot", league="Spain"),           # R06
    ]
    df = pd.DataFrame(rows)
    dup = df.iloc[[0]].copy()
    dup["event_id"] = 9999                               # R01: same content, higher id
    return pd.concat([df, dup], ignore_index=True)


def appearances() -> pd.DataFrame:
    rows = []
    for p in (10, 11, 12, 13):
        rows.append((1, 7, p, "starter"))
    for p in (20, 21, 23):
        rows.append((1, 7, p, "bench"))
    rows += [(1, 8, 30, "starter"), (1, 8, 31, "bench"), (1, 8, 32, "bench"),
             (2, 7, 10, "starter"), (2, 9, 40, "starter")]
    df = pd.DataFrame(rows, columns=["match_id", "team_id", "player_id", "status"])
    df["red_cards"] = 0.0
    return df


def substitutions() -> pd.DataFrame:
    return pd.DataFrame([
        {"match_id": 1, "team_id": 7, "player_in": 20, "player_out": 11, "minute": 60},
        {"match_id": 1, "team_id": 7, "player_in": 21, "player_out": 12, "minute": 70},
        {"match_id": 1, "team_id": 7, "player_in": 0, "player_out": 13, "minute": 80},
    ])


def matches() -> pd.DataFrame:
    return pd.DataFrame([
        {"match_id": 1, "file_key": "Italy", "competition_id": 524, "season_id": 181248},
        {"match_id": 2, "file_key": "Spain", "competition_id": 795, "season_id": 181144},
    ])


def team_matches() -> pd.DataFrame:
    return pd.DataFrame([
        {"match_id": 1, "team_id": 7, "side": "home"}, {"match_id": 1, "team_id": 8,
                                                         "side": "away"},
        {"match_id": 2, "team_id": 7, "side": "home"}, {"match_id": 2, "team_id": 9,
                                                         "side": "away"},
    ])


def players() -> pd.DataFrame:
    ids = (10, 11, 12, 13, 20, 21, 23, 30, 31, 40)  # 32 deliberately missing (R12)
    return pd.DataFrame({"player_id": ids, "role_code": ["MD"] * len(ids)})
