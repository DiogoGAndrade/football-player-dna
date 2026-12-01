"""WP10 builder: full-season frozen-model neighbours -> local app data and pilot items.

Uses only the FROZEN primary representation (WP6 'primary' configuration, G_rw pools). It does not
change the model, rerun WP8/WP9 or compute anything new about reliability. Output goes to the
ignored directory data/interim/wp10 (player names, rankings and comparisons stay local).

Usage:  python -u scripts/wp10_build.py            (app data + pilot items)
        python -u scripts/wp10_build.py --no-items (app data only)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_wp6 as W  # noqa: E402
import run_wp8 as R8  # noqa: E402
import run_wp9 as R9  # noqa: E402

from fpdna.data import load as L  # noqa: E402
from fpdna.paths import PROJECT_ROOT, data_dir  # noqa: E402
from fpdna.pilot import selection as SEL  # noqa: E402
from fpdna.retrieval import core as C  # noqa: E402
from fpdna.retrieval import similarity as S  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp10_config.json").read_text(encoding="utf-8"))
OUT = data_dir() / "interim" / "wp10"
BLOCK_NAMES = {
    "A_action_mix": "Mix de acções",
    "B_passing": "Passe",
    "C_location": "Localização no campo",
    "D_volume": "Volume de acções",
}


def full_season_embedding(ctx, ids, cfg_name: str):
    """Standardised, weighted vectors of the whole season for the H population (one part)."""
    zeros = np.zeros(len(ctx.pmc), dtype=int)
    H = W.build_halves(ctx.pmc, zeros, ctx.locs, ctx.pos)
    pop = W.Population(H, ids, [], ctx.attrs)
    _, zq, w, _ = W.embed(pop, ctx.configs[cfg_name], 0, 0)
    return zq, w, ctx.configs[cfg_name]


def unescape(text) -> str:
    """The Wyscout dump stores some names as literal backslash-u sequences."""
    text = str(text)
    if "\\u" in text:
        try:
            return json.loads('"' + text.replace('"', '\\"') + '"')
        except ValueError:
            return text
    return text


def labels_for(ctx, ids) -> pd.DataFrame:
    players = L.load_players().set_index("player_id")
    teams = L.load_teams().set_index("team_id")
    a = ctx.attrs.loc[ids]
    rows = []
    for pid in ids:
        pl, tm = a.at[pid, "player"], a.at[pid, "team"]
        born = players["birth_date"].get(pl)
        rows.append(
            {
                "code": pid,
                "name": unescape(players["short_name"].get(pl, "?")),
                "full_name": unescape(
                    f"{players['first_name'].get(pl, '')} {players['last_name'].get(pl, '')}"
                ).strip(),
                "born": None if pd.isna(born) else str(born)[:4],
                "team": unescape(teams["name"].get(tm, "?")),
                "league": a.at[pid, "league"],
                "role": a.at[pid, "role"],
            }
        )
    return pd.DataFrame(rows).set_index("code")


def local_strata(ids) -> pd.DataFrame:
    raw = json.loads(
        (data_dir() / "interim" / "wp9" / "wp9_player_level_LOCAL_ONLY.json").read_text(
            encoding="utf-8"
        )
    )["queries"]
    df = pd.DataFrame(raw).set_index("profile_id")
    if set(df.index) != set(ids):
        raise AssertionError("WP9 local query set differs from the rebuilt population H")
    return df.reindex(ids)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-items", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = R8.context()
    d = R9.build_design(ctx)
    ids = d.ids
    sc, pool = d.sc, d.mask
    print("H =", len(ids), "pool sizes", S.check_pools(pool, np.arange(sc.n), 5, 20))
    z, w, cfg = full_season_embedding(ctx, ids, "primary")
    zl, wl, cfgl = full_season_embedding(ctx, ids, "X2_location_only")
    D = C.distances(z, z, w, cfg["metric"])
    DL = C.distances(zl, zl, wl, cfgl["metric"])
    info = labels_for(ctx, ids)
    strata = local_strata(ids)
    info["c10"] = strata["c10_E3"]
    info["band"] = strata["stability_band"]
    info["exposure_band"] = strata["exposure_band"]
    info["minutes"] = sc.minutes
    info["width"] = sc.width
    codes = np.array(ids)
    role = sc.role
    # ---------------------------------------------------------------- app data
    blocks = [b for b, cols in cfg["blocks"].items() for _ in cols]
    order, dist, rand_block = [], [], []
    for i in range(len(ids)):
        o = SEL.pool_order(D[i], pool[i], codes, CFG["seeds"]["comparators"])
        order.append(o)
        dist.append([round(float(D[i, j]), 4) for j in o])
        if o:
            contrib = w * (z[i][None, :] - z[o]) ** 2
            rand_block.append(
                [
                    float(
                        contrib[:, [k for k, b in enumerate(blocks) if b == nm]].sum(axis=1).mean()
                    )
                    for nm in BLOCK_NAMES
                ]
            )
        else:
            rand_block.append([0.0] * len(BLOCK_NAMES))
    app = {
        "version": CFG["design_version"],
        "players": [
            {
                "id": str(c),
                "n": r["name"],
                "fn": r["full_name"],
                "y": r["born"],
                "t": r["team"],
                "l": r["league"],
                "r": r["role"],
                "m": int(round(r["minutes"])),
                "w": str(r["width"]),
                "b": r["band"],
                "c10": round(float(r["c10"]), 2),
                "e": r["exposure_band"],
            }
            for c, r in info.iterrows()
        ],
        "z": [[round(float(x), 3) for x in row] for row in z],
        "w": [round(float(x), 6) for x in w],
        "blocks": blocks,
        "block_names": BLOCK_NAMES,
        "order": [[int(j) for j in o] for o in order],
        "dist": dist,
        "rand_d2": rand_block,
    }
    (OUT / "app_data.json").write_text(
        json.dumps(app, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print("app_data.json written:", (OUT / "app_data.json").stat().st_size // 1024, "KB")
    if args.no_items:
        return
    # ---------------------------------------------------------------- pilot items
    cfg_hash = hashlib.sha256(
        json.dumps(CFG, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    tert = SEL.stability_tertiles(
        info["c10"].to_numpy(float), role, CFG["seeds"]["tertile_ties"], codes
    )
    chosen, reserve = SEL.select_queries(
        codes,
        role,
        tert,
        CFG["seeds"]["query_selection"],
        CFG["queries_per_stability_tertile_per_role"],
    )
    person = sc.player
    trips = [
        SEL.build_triplet(
            i,
            D,
            DL,
            pool,
            sc.minutes,
            person,
            codes,
            CFG["seeds"]["comparators"],
            CFG["comparators"]["exposure_tolerance"],
        )
        for i in chosen
    ]
    problems = {str(codes[t.query]): t.problems for t in trips if t.problems}
    if problems:
        print("COMPARATOR PROBLEMS (not substituted):", problems)
    items = []
    for t in trips:
        for cond in SEL.CONDITIONS:
            if cond in t.comparators:
                items.append(
                    {
                        "query": str(codes[t.query]),
                        "condition": cond,
                        "b": str(codes[t.b]),
                        "c": str(codes[t.comparators[cond]]),
                        "rank_c": int(t.ranks[cond]),
                        "pool": int(t.pool_size),
                    }
                )
    for it in items:  # opaque ids: seeded permutation, not tied to condition
        it["_k"] = SEL.hkey(CFG["seeds"]["item_ids"], it["query"], it["condition"])
    items.sort(key=lambda x: x["_k"])
    for n, it in enumerate(items, 1):
        it["item_id"] = f"I{n:02d}"
        del it["_k"]
    lab = {
        str(c): {
            "name": r["name"],
            "y": r["born"],
            "team": r["team"],
            "league": r["league"],
            "role": r["role"],
        }
        for c, r in info.iterrows()
    }
    qinfo = [
        {
            "query": str(codes[i]),
            "role": str(role[i]),
            "tertile": int(tert[i]),
            "c10": float(info["c10"].iloc[i]),
            "band": str(info["band"].iloc[i]),
            "league": str(info["league"].iloc[i]),
            "exposure_band": str(info["exposure_band"].iloc[i]),
        }
        for i in chosen
    ]
    payload = {
        "design_version": CFG["design_version"],
        "config_sha256": cfg_hash,
        "n_queries": len(chosen),
        "n_items": len(items),
        "problems": problems,
        "queries": qinfo,
        "items": items,
        "labels": {
            c: lab[c] for c in sorted({x for it in items for x in (it["query"], it["b"], it["c"])})
        },
        "reserve_counts": {k: len(v) for k, v in reserve.items()},
    }
    (OUT / "pilot_items_LOCAL_ONLY.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print("pilot items:", len(items), "queries:", len(chosen))


if __name__ == "__main__":
    main()
