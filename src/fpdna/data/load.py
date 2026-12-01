"""Load the raw Wyscout JSON files into flat, typed pandas tables.

Field names follow what the files actually contain (inspected 2026-11-10), which differ in
places from the paper: players carry ``shortName`` (not ``shortName2``) and line-up cards and
goals are stored as strings.

Event tables are cached as Parquet under ``data/interim`` (ignored by Git) because parsing
the ~930 MB of event JSON takes minutes.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fpdna.paths import data_dir, raw_dir

# File-name stem -> competition wyId, read from competitions.json and the match files.
COMPETITION_FILES: dict[str, int] = {
    "England": 364,
    "France": 412,
    "Germany": 426,
    "Italy": 524,
    "Spain": 795,
    "European_Championship": 102,
    "World_Cup": 28,
}
DOMESTIC_LEAGUES = ("England", "France", "Germany", "Italy", "Spain")


def _read_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _nullable_int(value) -> float:
    """Card/goal fields are strings such as '0', '67' or 'null'. Return a float (NaN if null)."""
    if value is None:
        return np.nan
    if isinstance(value, int | float):
        return float(value)
    value = str(value).strip()
    if value in ("", "null"):
        return np.nan
    return float(value)


def load_competitions(root: Path | None = None) -> pd.DataFrame:
    rows = _read_json((root or raw_dir()) / "competitions.json")
    return pd.DataFrame(
        [{"competition_id": r["wyId"], "name": r["name"], "type": r["type"],
          "format": r["format"], "area": r["area"]["name"]} for r in rows]
    )


def load_teams(root: Path | None = None) -> pd.DataFrame:
    rows = _read_json((root or raw_dir()) / "teams.json")
    return pd.DataFrame(
        [{"team_id": r["wyId"], "name": r["name"], "official_name": r["officialName"],
          "type": r["type"], "area": r["area"]["name"], "city": r["city"]} for r in rows]
    )


def load_players(root: Path | None = None) -> pd.DataFrame:
    rows = _read_json((root or raw_dir()) / "players.json")
    out = []
    for r in rows:
        role = r.get("role") or {}
        out.append({
            "player_id": r["wyId"],
            "short_name": r.get("shortName"),
            "first_name": r.get("firstName"),
            "last_name": r.get("lastName"),
            "birth_date": r.get("birthDate"),
            "foot": r.get("foot"),
            "height": r.get("height"),
            "weight": r.get("weight"),
            "role_code": role.get("code2"),
            "role_name": role.get("name"),
            "current_team_id_raw": r.get("currentTeamId"),
            "current_national_team_id_raw": r.get("currentNationalTeamId"),
        })
    return pd.DataFrame(out)


def parse_matches(rows: list[dict], file_key: str) -> dict[str, pd.DataFrame]:
    """Flatten match documents into matches, team-matches, appearances and substitutions."""
    matches, team_matches, apps, subs = [], [], [], []
    for m in rows:
        mid = m["wyId"]
        matches.append({
            "match_id": mid, "file_key": file_key, "competition_id": m["competitionId"],
            "season_id": m["seasonId"], "gameweek": m["gameweek"], "round_id": m["roundId"],
            "dateutc": m["dateutc"], "status": m["status"], "duration": m["duration"],
            "winner": m["winner"], "label": m["label"], "n_teams": len(m["teamsData"]),
        })
        for key, td in m["teamsData"].items():
            form = td.get("formation") or {}
            lineup = form.get("lineup") or []
            bench = form.get("bench") or []
            sub_list = form.get("substitutions") or []
            if sub_list == "null":  # some files store the literal string
                sub_list = []
            team_matches.append({
                "match_id": mid, "team_id": td["teamId"], "teams_data_key": key,
                "side": td["side"], "has_formation": td["hasFormation"],
                "score": td["score"], "score_ht": td["scoreHT"], "score_et": td["scoreET"],
                "score_p": td["scoreP"], "n_lineup": len(lineup), "n_bench": len(bench),
                "n_subs": len(sub_list) if isinstance(sub_list, list) else np.nan,
            })
            for status, group in (("starter", lineup), ("bench", bench)):
                for p in group:
                    apps.append({
                        "match_id": mid, "team_id": td["teamId"], "player_id": p["playerId"],
                        "status": status,
                        "goals": _nullable_int(p.get("goals")),
                        "own_goals": _nullable_int(p.get("ownGoals")),
                        "yellow_cards": _nullable_int(p.get("yellowCards")),
                        "red_cards": _nullable_int(p.get("redCards")),
                    })
            if isinstance(sub_list, list):
                for s in sub_list:
                    subs.append({"match_id": mid, "team_id": td["teamId"],
                                 "player_in": s.get("playerIn"), "player_out": s.get("playerOut"),
                                 "minute": s.get("minute")})
    return {
        "matches": pd.DataFrame(matches),
        "team_matches": pd.DataFrame(team_matches),
        "appearances": pd.DataFrame(apps),
        "substitutions": pd.DataFrame(subs),
    }


def load_matches(root: Path | None = None) -> dict[str, pd.DataFrame]:
    root = root or raw_dir()
    parts: dict[str, list[pd.DataFrame]] = {}
    for key in COMPETITION_FILES:
        tables = parse_matches(_read_json(root / "matches" / f"matches_{key}.json"), key)
        for name, df in tables.items():
            df = df.assign(file_key=key) if "file_key" not in df else df
            parts.setdefault(name, []).append(df)
    return {name: pd.concat(dfs, ignore_index=True) for name, dfs in parts.items()}


def parse_events(rows: list[dict], file_key: str) -> pd.DataFrame:
    """Flatten event documents. Tags become a sorted tuple of ints; positions become x/y columns."""
    n = len(rows)
    cols: dict[str, list] = {k: [None] * n for k in (
        "event_id", "match_id", "team_id", "player_id", "type_id", "type_name", "subtype_id",
        "subtype_name", "period", "event_sec", "n_positions", "x", "y", "end_x", "end_y",
        "tags")}
    for i, e in enumerate(rows):
        pos = e.get("positions") or []
        cols["event_id"][i] = e["id"]
        cols["match_id"][i] = e["matchId"]
        cols["team_id"][i] = e["teamId"]
        cols["player_id"][i] = e["playerId"]
        cols["type_id"][i] = e["eventId"]
        cols["type_name"][i] = e["eventName"]
        sub = e.get("subEventId")
        cols["subtype_id"][i] = sub if isinstance(sub, int) else None
        cols["subtype_name"][i] = e.get("subEventName") or None
        cols["period"][i] = e["matchPeriod"]
        cols["event_sec"][i] = float(e["eventSec"])
        cols["n_positions"][i] = len(pos)
        cols["x"][i] = pos[0]["x"] if len(pos) > 0 else None
        cols["y"][i] = pos[0]["y"] if len(pos) > 0 else None
        cols["end_x"][i] = pos[1]["x"] if len(pos) > 1 else None
        cols["end_y"][i] = pos[1]["y"] if len(pos) > 1 else None
        cols["tags"][i] = sorted(t["id"] for t in (e.get("tags") or []))
    df = pd.DataFrame(cols)
    df["file_key"] = file_key
    for c in ("subtype_id", "x", "y", "end_x", "end_y"):
        df[c] = pd.to_numeric(df[c]).astype("Float64")
    df["event_sec"] = df["event_sec"].astype("float64")
    return df


def interim_dir() -> Path:
    return data_dir() / "interim"


def load_events(file_key: str, root: Path | None = None, use_cache: bool = True) -> pd.DataFrame:
    cache = interim_dir() / f"events_{file_key}.parquet"
    if use_cache and root is None and cache.exists():
        return pd.read_parquet(cache)
    rows = _read_json((root or raw_dir()) / "events" / f"events_{file_key}.json")
    df = parse_events(rows, file_key)
    if use_cache and root is None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(cache, index=False)
    return df


def load_all_events(keys=None, use_cache: bool = True) -> pd.DataFrame:
    keys = keys or tuple(COMPETITION_FILES)
    return pd.concat([load_events(k, use_cache=use_cache) for k in keys], ignore_index=True)


def load_mapping_csvs(root: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    root = root or raw_dir()
    return (pd.read_csv(root / "eventid2name.csv"), pd.read_csv(root / "tags2name.csv"))
