"""Synthetic matches for Phase 1.2a exposure tests. Expected values are derived by hand.

Match 10: 1H lasts 46 min, 2H 48 min, so actual T = 94 and regulation T = 90. On the actual
axis the second half starts at 46; on the regulation axis at 45.
Match 11: 1H 45.5, 2H 47.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from foundation_fixtures import ev

LENGTHS = pd.DataFrame({"1H": [46.0, 45.5], "2H": [48.0, 47.0], "E1": [np.nan, np.nan],
                        "E2": [np.nan, np.nan]}, index=pd.Index([10, 11], name="match_id"))


def events() -> pd.DataFrame:
    m = 60
    rows = [
        # match 10, team 1 (three recorded substitutions)
        ev(10, 1, 101, "1H", 5 * m), ev(10, 1, 101, "2H", 14 * m),   # replaced at 60
        ev(10, 1, 111, "2H", 16 * m), ev(10, 1, 111, "2H", 30 * m),  # comes on at 60
        ev(10, 1, 102, "1H", 10 * m), ev(10, 1, 102, "2H", 35 * m),  # 10 min after exit: conflict
        ev(10, 1, 112, "2H", 26 * m),
        ev(10, 1, 103, "1H", 5 * m), ev(10, 1, 113, "2H", 36 * m),
        ev(10, 1, 104, "2H", 24.5 * m),                               # sent off at 70
        ev(10, 1, 105, "1H", 1 * m), ev(10, 1, 105, "2H", 40 * m),
        ev(10, 1, 114, "2H", 30 * m, "Foul", "Out of game foul", n_pos=1, tags=(1702,)),
        # match 10, team 2 (two recorded substitutions, one unrecorded substitute)
        ev(10, 2, 201, "1H", 3 * m), ev(10, 2, 211, "2H", 16 * m),
        ev(10, 2, 202, "1H", 4 * m), ev(10, 2, 212, "2H", 31 * m),
        ev(10, 2, 203, "1H", 20 * m),                                 # candidate (last at 20)
        ev(10, 2, 204, "2H", 44 * m),                                 # active late: not one
        ev(10, 2, 213, "2H", 20 * m), ev(10, 2, 213, "2H", 25 * m), ev(10, 2, 213, "2H", 30 * m),
        # match 11, team 3 (three substitutions, single-event unrecorded player)
        ev(11, 3, 301, "1H", 2 * m), ev(11, 3, 311, "2H", 7 * m),
        ev(11, 3, 302, "1H", 2 * m), ev(11, 3, 312, "2H", 17 * m),
        ev(11, 3, 303, "1H", 2 * m), ev(11, 3, 313, "2H", 27 * m),
        ev(11, 3, 314, "2H", 40 * m),
        # match 11, team 4 (no substitutions, single-event unrecorded player)
        ev(11, 4, 401, "1H", 2 * m), ev(11, 4, 414, "2H", 20 * m),
    ]
    return pd.DataFrame(rows)


def appearances() -> pd.DataFrame:
    rows = []
    for p in (101, 102, 103, 104, 105):
        rows.append((10, 1, p, "starter", 70.0 if p == 104 else 0.0))
    for p in (111, 112, 113, 114):
        rows.append((10, 1, p, "bench", 0.0))
    for p in (201, 202, 203, 204):
        rows.append((10, 2, p, "starter", 0.0))
    for p in (211, 212, 213):
        rows.append((10, 2, p, "bench", 0.0))
    for p in (301, 302, 303):
        rows.append((11, 3, p, "starter", 0.0))
    for p in (311, 312, 313, 314):
        rows.append((11, 3, p, "bench", 0.0))
    rows += [(11, 4, 401, "starter", 0.0), (11, 4, 414, "bench", 0.0)]
    return pd.DataFrame(rows, columns=["match_id", "team_id", "player_id", "status",
                                       "red_cards"])


def substitutions() -> pd.DataFrame:
    s = [(10, 1, 111, 101, 60), (10, 1, 112, 102, 70), (10, 1, 113, 103, 80),
         (10, 2, 211, 201, 60), (10, 2, 212, 202, 75),
         (11, 3, 311, 301, 50), (11, 3, 312, 302, 60), (11, 3, 313, 303, 70)]
    return pd.DataFrame(s, columns=["match_id", "team_id", "player_in", "player_out",
                                    "minute"])


def matches() -> pd.DataFrame:
    return pd.DataFrame([{"match_id": 10, "file_key": "Italy", "competition_id": 524,
                          "season_id": 181248},
                         {"match_id": 11, "file_key": "Italy", "competition_id": 524,
                          "season_id": 181248}])


def team_matches() -> pd.DataFrame:
    return pd.DataFrame([(10, 1, "home"), (10, 2, "away"), (11, 3, "home"), (11, 4, "away")],
                        columns=["match_id", "team_id", "side"])


def players() -> pd.DataFrame:
    ids = appearances()["player_id"].unique()
    return pd.DataFrame({"player_id": ids, "role_code": ["MD"] * len(ids)})
