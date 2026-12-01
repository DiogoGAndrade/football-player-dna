"""Phase 0 audit checks. Each function returns plain Python/pandas results; nothing is assumed
about a field before the loaders have read it from the files."""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.audit.minutes import PLAY_PERIODS, is_regulation_event
from fpdna.data.load import DOMESTIC_LEAGUES

# Scientific Data 6:236 (2019), Table 1, read from the full text (Europe PMC, PMC6817871).
PAPER_TABLE1 = {
    "Spain": {"matches": 380, "events": 628_659, "players": 619},
    "England": {"matches": 380, "events": 643_150, "players": 603},
    "Italy": {"matches": 380, "events": 647_372, "players": 686},
    "Germany": {"matches": 306, "events": 519_407, "players": 537},
    "France": {"matches": 380, "events": 632_807, "players": 629},
    "World_Cup": {"matches": 64, "events": 101_759, "players": 736},
    "European_Championship": {"matches": 51, "events": 78_140, "players": 552},
}
PAPER_TOTALS = {"matches": 1_941, "events": 3_251_294, "players": 4_299}

TAG_ACCURATE, TAG_NOT_ACCURATE = 1801, 1802
TAG_RED, TAG_YELLOW, TAG_SECOND_YELLOW = 1701, 1702, 1703


def counts_vs_paper(events, matches, appearances, teams_in_matches) -> pd.DataFrame:
    """Per-competition counts from the files, side by side with the paper's Table 1."""
    rows = []
    for key, paper in PAPER_TABLE1.items():
        ev = events[events["file_key"] == key]
        ap = appearances[appearances["file_key"] == key]
        rows.append({
            "competition": key,
            "matches": int((matches["file_key"] == key).sum()),
            "paper_matches": paper["matches"],
            "events": len(ev),
            "paper_events": paper["events"],
            "teams": int(teams_in_matches.loc[teams_in_matches["file_key"] == key, "team_id"]
                         .nunique()),
            "players_listed": int(ap.loc[ap["player_id"] != 0, "player_id"].nunique()),
            "paper_players": paper["players"],
            "players_with_events": int(ev.loc[ev["player_id"] != 0, "player_id"].nunique()),
            "players_with_minutes": None,  # filled by caller
        })
    return pd.DataFrame(rows)


def event_integrity(events, matches, team_matches, appearances, players, teams) -> dict:
    played = events["period"].isin(PLAY_PERIODS)
    content_key = ["match_id", "team_id", "player_id", "type_id", "subtype_id", "period",
                   "event_sec", "x", "y", "end_x", "end_y"]
    pairs = events[["match_id", "team_id"]].drop_duplicates().merge(
        team_matches[["match_id", "team_id"]].assign(ok=True), how="left")
    ev_pm = events.loc[events["player_id"] != 0, ["match_id", "team_id", "player_id"]]
    ev_pm = ev_pm.drop_duplicates().merge(
        appearances[["match_id", "player_id", "team_id"]].rename(columns={"team_id": "ap_team"}),
        on=["match_id", "player_id"], how="left")
    xy = events[["x", "y", "end_x", "end_y"]]
    return {
        "n_events": len(events),
        "duplicate_event_ids": int(events["event_id"].duplicated().sum()),
        "duplicate_event_content": int(events.duplicated(subset=content_key).sum()),
        "events_player_id_0": int((events["player_id"] == 0).sum()),
        "events_player_id_0_by_type": events.loc[events["player_id"] == 0, "type_name"]
        .value_counts().to_dict(),
        "events_by_period": events["period"].value_counts().to_dict(),
        "events_in_penalty_shootout": int((~played).sum()),
        "events_with_one_position": int((events["n_positions"] == 1).sum()),
        "events_with_one_position_by_type": events.loc[events["n_positions"] == 1, "type_name"]
        .value_counts().to_dict(),
        "events_without_subtype": int(events["subtype_id"].isna().sum()),
        "events_without_subtype_by_type": events.loc[events["subtype_id"].isna(), "type_name"]
        .value_counts().to_dict(),
        "coordinate_min": {c: float(xy[c].min()) for c in xy},
        "coordinate_max": {c: float(xy[c].max()) for c in xy},
        "coordinates_out_of_0_100": int(((xy < 0) | (xy > 100)).any(axis=1).sum()),
        "negative_event_sec": int((events["event_sec"] < 0).sum()),
        "event_matches_missing_from_matches": int((~events["match_id"].isin(matches["match_id"]))
                                                  .sum()),
        "matches_without_events": int((~matches["match_id"].isin(events["match_id"])).sum()),
        "event_teams_missing_from_teams_json": int((~events["team_id"].isin(teams["team_id"]))
                                                   .sum()),
        "event_team_not_in_match": int(pairs["ok"].isna().sum()),
        "event_players_missing_from_players_json": int(
            len(set(events["player_id"]) - {0} - set(players["player_id"]))),
        "event_player_matches_not_in_lineup_or_bench": int(ev_pm["ap_team"].isna().sum()),
        "event_player_team_differs_from_lineup_team": int(
            (ev_pm["ap_team"].notna() & (ev_pm["ap_team"] != ev_pm["team_id"])).sum()),
    }


def duel_attribution(events) -> pd.DataFrame:
    """Share of duel events with no player attached (playerId 0), per competition."""
    d = events[events["type_name"] == "Duel"]
    out = d.groupby("file_key").agg(duels=("event_id", "size"),
                                    duels_player_0=("player_id", lambda s: int((s == 0).sum())))
    out["share_player_0"] = out["duels_player_0"] / out["duels"]
    by_sub = d.assign(p0=d["player_id"] == 0).groupby("subtype_name")["p0"].mean()
    out.attrs["share_by_subtype"] = by_sub.round(4).to_dict()
    return out.reset_index()


def duel_pairing(events) -> dict:
    """Is a playerId-0 duel the counterpart of an attributed duel by the other team?

    Pairs are duels by opposite teams with the identical match, period and timestamp.
    """
    d = events[events["type_name"] == "Duel"][
        ["event_id", "match_id", "period", "event_sec", "team_id", "player_id"]]
    p = d.merge(d, on=["match_id", "period", "event_sec"], suffixes=("", "_o"))
    p = p[p["team_id"] != p["team_id_o"]]
    paired = set(p["event_id"])
    zero = d["player_id"] == 0
    p0 = p[p["player_id"] == 0]
    return {
        "share_all_duels_paired_same_timestamp": round(float(d["event_id"].isin(paired).mean()), 4),
        "share_player_0_duels_paired": round(float(d.loc[zero, "event_id"].isin(paired).mean()), 4)
        if zero.any() else None,
        "share_attributed_duels_paired": round(float(d.loc[~zero, "event_id"].isin(paired)
                                                     .mean()), 4),
        "share_player_0_duel_partners_attributed": round(float((p0["player_id_o"] != 0).mean()), 4)
        if len(p0) else None,
    }


def match_metadata(matches, team_matches, appearances, substitutions, players) -> dict:
    listed = set(appearances["player_id"]) - {0}
    cur = players["current_team_id_raw"]
    return {
        "status": matches["status"].value_counts().to_dict(),
        "duration_by_competition": matches.groupby(["file_key", "duration"]).size()
        .rename("n").reset_index().to_dict("records"),
        "season_ids": matches.groupby("file_key")["season_id"].unique()
        .map(lambda v: [int(x) for x in v]).to_dict(),
        "date_range": matches.groupby("file_key")["dateutc"].agg(["min", "max"])
        .to_dict("index"),
        "has_formation": team_matches["has_formation"].value_counts().to_dict(),
        "lineup_size": team_matches["n_lineup"].value_counts().to_dict(),
        "bench_size": team_matches["n_bench"].value_counts().sort_index().to_dict(),
        "substitutions_per_team_match": team_matches["n_subs"].value_counts().sort_index()
        .to_dict(),
        "substitutions_player_in_0": int((substitutions["player_in"] == 0).sum()),
        "substitutions_player_out_0": int((substitutions["player_out"] == 0).sum()),
        "substitution_minute_range": [int(substitutions["minute"].min()),
                                      int(substitutions["minute"].max())],
        "substitutions_at_minute_46": int((substitutions["minute"] == 46).sum()),
        "appearances_red_card": int((appearances["red_cards"] > 0).sum()),
        "listed_players_missing_from_players_json": int(len(listed - set(players["player_id"]))),
        "players_json_rows": len(players),
        "players_json_unique_ids": int(players["player_id"].nunique()),
        "players_json_role_counts": players["role_name"].value_counts().to_dict(),
        "players_json_current_team_id_types": cur.map(lambda v: type(v).__name__)
        .value_counts().to_dict(),
        "players_json_current_team_id_str_values": sorted({str(v) for v in cur
                                                           if isinstance(v, str)})[:10],
        "unique_listed_players_all_competitions": len(listed),
        "sum_listed_players_per_competition": int(
            appearances[appearances["player_id"] != 0].groupby("file_key")["player_id"]
            .nunique().sum()),
    }


def substitution_timing(events, substitutions) -> dict:
    """Compare the recorded substitution minute with the players' event times.

    Clock minute of an event = period start (0, 45, 90, 105) + seconds into the period / 60.
    """
    start = {"1H": 0, "2H": 45, "E1": 90, "E2": 105}
    ev = events[(events["player_id"] != 0) & events["period"].isin(start)]
    clock = ev["period"].map(start) + ev["event_sec"] / 60
    g = ev.assign(clock=clock).groupby(["match_id", "player_id"])["clock"].agg(["min", "max"])
    g = g.reset_index()
    s = substitutions.merge(g.rename(columns={"player_id": "player_in", "min": "in_first"})
                            .drop(columns="max"), on=["match_id", "player_in"], how="left")
    s = s.merge(g.rename(columns={"player_id": "player_out", "max": "out_last"})
                .drop(columns="min"), on=["match_id", "player_out"], how="left")
    regular = s[s["minute"] != 46]
    d_in = regular["in_first"] - regular["minute"]
    d_out = regular["minute"] - regular["out_last"]
    consistent = (d_in.isna() | (d_in >= -1)) & (d_out.isna() | (d_out >= -1))
    return {
        "n_substitutions": len(s),
        "substitute_without_events": int(s["in_first"].isna().sum()),
        "median_minutes_from_sub_to_first_event_of_substitute": round(float(d_in.median()), 2),
        "median_minutes_from_last_event_of_replaced_to_sub": round(float(d_out.median()), 2),
        "share_consistent_within_1_min_excluding_halftime": round(float(consistent.mean()), 4),
        "minute_46_substitute_first_event_clock_median": round(float(
            s.loc[s["minute"] == 46, "in_first"].median()), 2),
    }


def card_consistency(events, appearances) -> dict:
    fouls = events[events["type_name"] == "Foul"][["match_id", "player_id", "tags"]].explode("tags")
    red = fouls[fouls["tags"].isin([TAG_RED, TAG_SECOND_YELLOW])].drop_duplicates()
    merged = red.merge(appearances[["match_id", "player_id", "red_cards"]],
                       on=["match_id", "player_id"], how="left")
    return {
        "foul_events_tagged_red_or_second_yellow": len(red),
        "of_which_lineup_red_card_minute_recorded": int((merged["red_cards"] > 0).sum()),
        "lineup_red_cards_total": int((appearances["red_cards"] > 0).sum()),
        "note": "Line-up card fields hold the clock minute of the card (0 means none).",
    }


def period_length_summary(lengths: pd.DataFrame) -> dict:
    out = {}
    for p in ("1H", "2H"):
        s = lengths[p].dropna()
        out[p] = {"min": round(float(s.min()), 2), "median": round(float(s.median()), 2),
                  "max": round(float(s.max()), 2), "p01": round(float(s.quantile(.01)), 2),
                  "p99": round(float(s.quantile(.99)), 2)}
    out["matches_1H_under_44_min"] = int((lengths["1H"] < 44).sum())
    out["matches_2H_under_44_min"] = int((lengths["2H"] < 44).sum())
    out["matches_1H_over_50_min"] = int((lengths["1H"] > 50).sum())
    out["matches_2H_over_55_min"] = int((lengths["2H"] > 55).sum())
    return out


def coordinate_conventions(events) -> dict:
    """Checks that the coordinate frame is the acting team's attacking direction."""
    ev = events[events["period"].isin(PLAY_PERIODS)]
    mean_x = ev.groupby("type_name")["x"].mean().round(1).to_dict()
    # Duels are recorded for both sides. Pair events of opposite teams at the same instant.
    d = ev[ev["type_name"] == "Duel"][["match_id", "period", "event_sec", "team_id", "x", "y"]]
    p = d.merge(d, on=["match_id", "period", "event_sec"], suffixes=("_a", "_b"))
    p = p[p["team_id_a"] < p["team_id_b"]]
    sx = (p["x_a"] + p["x_b"]).astype(float)
    sy = (p["y_a"] + p["y_b"]).astype(float)
    edge = {}
    for col in ("x", "y"):
        v = ev[col]
        edge[col] = round(float(((v == 0) | (v == 100)).mean()), 4)
    shots = ev[ev["type_name"] == "Shot"]
    shot_end = shots[["end_x", "end_y"]]
    corners = {}
    for t in ("Save attempt", "Goalkeeper leaving line"):
        g = ev[ev["type_name"] == t]
        at = ((g["x"] == 0) & (g["y"] == 0)) | ((g["x"] == 100) & (g["y"] == 100))
        corners[t] = round(float(at.mean()), 4)
    return {
        "mean_start_x_by_type": mean_x,
        "duel_pairs_same_timestamp": len(p),
        "duel_pairs_median_x_sum": float(np.median(sx)) if len(p) else None,
        "duel_pairs_share_x_sum_within_100_pm_2": round(float((sx.sub(100).abs() <= 2).mean()), 4)
        if len(p) else None,
        "duel_pairs_share_y_sum_within_100_pm_2": round(float((sy.sub(100).abs() <= 2).mean()), 4)
        if len(p) else None,
        "share_events_on_edge_value": edge,
        "shot_end_positions_at_0_or_100": round(float(
            ((shot_end == 0) | (shot_end == 100)).any(axis=1).mean()), 4),
        "goalkeeper_event_start_at_corner_placeholder": corners,
        "out_of_range_rows_by_type": ev.loc[
            ((ev[["x", "y", "end_x", "end_y"]] < 0) | (ev[["x", "y", "end_x", "end_y"]] > 100))
            .any(axis=1), "type_name"].value_counts().to_dict(),
    }


def mapping_coverage(events, event_map: pd.DataFrame, tag_map: pd.DataFrame) -> dict:
    """Are all event/sub-event ids and tag ids in the events described by the mapping CSVs?"""
    pairs = events[["type_id", "subtype_id"]].drop_duplicates().dropna()
    known = set(zip(event_map["event"], event_map["subevent"], strict=True))
    unknown_pairs = sorted((int(a), int(b)) for a, b in zip(pairs["type_id"], pairs["subtype_id"],
                                                           strict=True) if (a, b) not in known)
    tags = set(events["tags"].explode().dropna().astype(int))
    names = events.groupby("type_id")["type_name"].unique().map(list).to_dict()
    return {
        "event_types_in_data": {int(k): [str(x) for x in v] for k, v in names.items()},
        "type_subtype_pairs_in_data": len(pairs),
        "type_subtype_pairs_missing_from_mapping": unknown_pairs,
        "distinct_tags_in_data": len(tags),
        "tags_missing_from_mapping": sorted(tags - set(tag_map["Tag"])),
    }


def tag_coverage(events) -> dict:
    passes = events[events["type_name"] == "Pass"]
    has_acc = passes["tags"].map(lambda t: TAG_ACCURATE in t or TAG_NOT_ACCURATE in t)
    duels = events[events["type_name"] == "Duel"]
    duel_outcome = duels["tags"].map(lambda t: any(x in t for x in (701, 702, 703)))
    return {
        "passes": len(passes),
        "passes_with_accuracy_tag": round(float(has_acc.mean()), 4),
        "duels_with_won_lost_neutral_tag": round(float(duel_outcome.mean()), 4),
        "events_without_tags": int(events["tags"].map(len).eq(0).sum()),
    }


def league_tagging_profile(events, matches) -> pd.DataFrame:
    """Per-match event volumes by competition. Large gaps would hint at tagging differences."""
    ev = events[events["period"].isin(PLAY_PERIODS)]
    per = ev.groupby(["file_key", "match_id", "type_name"]).size().unstack(fill_value=0)
    per["total"] = per.sum(axis=1)
    out = per.groupby("file_key").mean().round(1)
    cols = ["total", "Pass", "Duel", "Others on the ball", "Free Kick", "Interruption", "Shot",
            "Foul"]
    return out[[c for c in cols if c in out]].reset_index()


def player_season_minutes(minutes: pd.DataFrame, appearances: pd.DataFrame,
                          players: pd.DataFrame) -> pd.DataFrame:
    """Minutes per player and competition (one row per player-competition-team)."""
    fk = appearances[["match_id", "file_key"]].drop_duplicates()
    m = minutes.merge(fk, on="match_id")
    played = m[m["minutes_actual"] > 0]
    ps = played.groupby(["file_key", "player_id", "team_id"]).agg(
        matches=("match_id", "nunique"), starts=("status", lambda s: int((s == "starter").sum())),
        minutes_actual=("minutes_actual", "sum"), minutes_nominal=("minutes_nominal", "sum"),
    ).reset_index()
    return ps.merge(players[["player_id", "role_code"]], on="player_id", how="left")


def eligibility_table(ps: pd.DataFrame, thresholds=(600, 900, 1500)) -> pd.DataFrame:
    """Outfield player-seasons in domestic leagues above each nominal-minute threshold.

    Minutes are summed per player and league across teams (a mid-season move within the same
    league is one player-season).
    """
    dom = ps[ps["file_key"].isin(DOMESTIC_LEAGUES)]
    per = dom.groupby(["file_key", "player_id", "role_code"], dropna=False)[
        "minutes_nominal"].sum().reset_index()
    rows = []
    for (fk, role), g in per.groupby(["file_key", "role_code"], dropna=False):
        row = {"league": fk, "role": role, "players_with_minutes": len(g)}
        for t in thresholds:
            row[f">={t}"] = int((g["minutes_nominal"] >= t).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def mobility(ps: pd.DataFrame) -> dict:
    dom = ps[ps["file_key"].isin(DOMESTIC_LEAGUES)]
    teams_per = dom.groupby(["file_key", "player_id"])["team_id"].nunique()
    leagues_per = dom.groupby("player_id")["file_key"].nunique()
    both = set(dom["player_id"]) & set(ps.loc[~ps["file_key"].isin(DOMESTIC_LEAGUES),
                                              "player_id"])
    return {
        "domestic_player_league_rows": int(len(teams_per)),
        "players_with_2plus_teams_same_league": int((teams_per > 1).sum()),
        "players_in_2plus_domestic_leagues": int((leagues_per > 1).sum()),
        "domestic_players_also_in_world_cup_or_euro": len(both),
    }


def position_signal(events: pd.DataFrame, minutes: pd.DataFrame, players: pd.DataFrame,
                    min_minutes: float = 900, min_match_minutes: float = 60,
                    min_match_events: int = 20) -> dict:
    """How informative the single, static role label is, measured from event locations.

    Uses outfield players in domestic leagues. Per player-match: mean x/y of the player's
    on-ball events (attacking-direction frame). Then within-player spread across matches is
    compared with between-player spread within the same role.
    """
    ev = events[(events["player_id"] != 0) & events["file_key"].isin(DOMESTIC_LEAGUES)
                & events["period"].isin(PLAY_PERIODS)]
    pm = ev.groupby(["match_id", "player_id"]).agg(
        x=("x", "mean"), y=("y", "mean"), n=("event_id", "size")).reset_index()
    pm = pm.merge(minutes[["match_id", "player_id", "minutes_nominal"]],
                  on=["match_id", "player_id"])
    pm = pm[(pm["minutes_nominal"] >= min_match_minutes) & (pm["n"] >= min_match_events)]
    pm = pm.merge(players[["player_id", "role_code"]], on="player_id")
    pm = pm[pm["role_code"] != "GK"]
    tot = minutes.groupby("player_id")["minutes_nominal"].sum()
    pm = pm[pm["player_id"].map(tot) >= min_minutes]
    pm["width"] = (pm["y"].astype(float) - 50).abs()
    per_player = pm.groupby(["player_id", "role_code"]).agg(
        x=("x", "mean"), width=("width", "mean"), sd_x=("x", "std"), sd_width=("width", "std"),
        matches=("match_id", "size")).reset_index()
    per_player = per_player[per_player["matches"] >= 10]
    out = {"players": int(len(per_player)), "by_role": {}}
    for role, g in per_player.groupby("role_code"):
        out["by_role"][role] = {
            "players": int(len(g)),
            "between_player_sd_mean_x": round(float(g["x"].astype(float).std()), 2),
            "median_within_player_sd_x_across_matches": round(float(
                g["sd_x"].astype(float).median()), 2),
            "between_player_sd_mean_width": round(float(g["width"].astype(float).std()), 2),
            "median_within_player_sd_width_across_matches": round(float(
                g["sd_width"].astype(float).median()), 2),
            "mean_x_quantiles": [round(float(q), 1) for q in
                                 g["x"].astype(float).quantile([.05, .5, .95])],
            "mean_width_quantiles": [round(float(q), 1) for q in
                                     g["width"].astype(float).quantile([.05, .5, .95])],
        }
    # Overlap between role labels in average depth: share of midfielders deeper than the
    # median defender or more advanced than the median forward.
    med = per_player.groupby("role_code")["x"].median().astype(float)
    md = per_player[per_player["role_code"] == "MD"]["x"].astype(float)
    if {"DF", "FW"} <= set(med.index) and len(md):
        out["midfielders_deeper_than_median_defender"] = round(float((md < med["DF"]).mean()), 3)
        out["midfielders_higher_than_median_forward"] = round(float((md > med["FW"]).mean()), 3)
    # Defenders split by width: wide (full-back like) versus central.
    dfp = per_player[per_player["role_code"] == "DF"]["width"].astype(float)
    if len(dfp):
        out["defenders_mean_width_over_20"] = round(float((dfp > 20).mean()), 3)
    return out


PER90_BASES = {
    # basis: (numerator restricted to regulation time?, exposure column)
    "regulation": (True, "minutes_nominal"),
    "actual": (False, "minutes_actual"),
}


def events_per_90(events, minutes, players, basis: str = "regulation",
                  min_minutes: float = 900) -> pd.DataFrame:
    """Attributed on-ball events per 90 minutes by role and league, on a consistent basis.

    * ``regulation``: events in regulation time only, over nominal minutes.
    * ``actual``: all in-play events, including stoppage time, over actual minutes.

    Eligibility always uses nominal minutes, so both bases describe the same players.
    """
    regulation_only, exposure = PER90_BASES[basis]
    ev = events[(events["player_id"] != 0) & events["file_key"].isin(DOMESTIC_LEAGUES)
                & events["period"].isin(PLAY_PERIODS)]
    if regulation_only:
        ev = ev[is_regulation_event(ev["period"], ev["event_sec"])]
    n = ev.groupby(["file_key", "player_id"]).size().rename("events")
    fk = events.loc[events["file_key"].isin(DOMESTIC_LEAGUES), ["match_id", "file_key"]]
    mins = minutes.merge(fk.drop_duplicates(), on="match_id").groupby(
        ["file_key", "player_id"])[["minutes_nominal", "minutes_actual"]].sum()
    df = mins.join(n).fillna({"events": 0}).reset_index()
    df = df[df["minutes_nominal"] >= min_minutes].merge(players[["player_id", "role_code"]])
    df["events_per_90"] = df["events"] / df[exposure] * 90
    out = df.groupby(["role_code", "file_key"])["events_per_90"].describe(
        percentiles=[.1, .5, .9])[["count", "10%", "50%", "90%"]].round(1).reset_index()
    return out.assign(basis=basis)


def stoppage_time_share(events) -> pd.DataFrame:
    """Share of attributed in-play events that happen in stoppage time, per league."""
    ev = events[(events["player_id"] != 0) & events["period"].isin(PLAY_PERIODS)]
    stoppage = ~is_regulation_event(ev["period"], ev["event_sec"])
    out = ev.assign(stoppage=stoppage).groupby("file_key")["stoppage"].agg(["size", "mean"])
    return out.rename(columns={"size": "events", "mean": "share_in_stoppage"}).round(4) \
        .reset_index()
