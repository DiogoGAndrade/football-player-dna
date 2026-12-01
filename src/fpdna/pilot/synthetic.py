"""SYNTHETIC data for testing the pilot pipeline end to end. Never a real rating.

``synthetic_payload`` builds an invented item set (fake players); ``synthesise_response`` writes a
response file in the exact schema the questionnaire exports, from a private key, using planted
probabilities. Files made here are labelled synthetic and must never be mixed with real responses.
"""

from __future__ import annotations

import numpy as np

from fpdna.pilot import analysis as A
from fpdna.pilot import questionnaire as Q
from fpdna.pilot.selection import CONDITIONS, ROLES

LEAGUES = ("England", "France", "Germany", "Italy", "Spain")


def synthetic_payload(seed: int = 1, per_cell: int = 2) -> dict:
    """18 invented queries (6 per role, 2 per tertile) with three comparators each."""
    rng = np.random.default_rng(seed)
    labels, queries, items = {}, [], []

    def player(code, role, league):
        labels[code] = {
            "name": f"Synthetic {code}",
            "y": str(1985 + int(rng.integers(0, 12))),
            "team": f"Club {int(rng.integers(1, 30))}",
            "league": league,
            "role": role,
        }

    n = 0
    for role in ROLES:
        for tert in range(3):
            for _ in range(per_cell):
                n += 1
                qc = f"Q{n:03d}"
                league = LEAGUES[int(rng.integers(0, 5))]
                player(qc, role, league)
                queries.append(
                    {
                        "query": qc,
                        "role": role,
                        "tertile": tert,
                        "c10": float(tert),
                        "band": ("low", "moderate", "stable")[tert],
                        "league": league,
                        "exposure_band": "mid",
                    }
                )
                bcode = f"B{n:03d}"
                player(bcode, role, LEAGUES[int(rng.integers(0, 5))])
                for cond in CONDITIONS:
                    ccode = f"{cond[2:].upper()}{n:03d}"
                    player(ccode, role, LEAGUES[int(rng.integers(0, 5))])
                    items.append(
                        {
                            "query": qc,
                            "condition": cond,
                            "b": bcode,
                            "c": ccode,
                            "rank_c": 20,
                            "pool": 200,
                        }
                    )
    order = rng.permutation(len(items))
    items = [items[i] for i in order]
    for k, it in enumerate(items, 1):
        it["item_id"] = f"I{k:02d}"
    return {
        "design_version": "synthetic-test",
        "config_sha256": "0" * 64,
        "n_queries": len(queries),
        "n_items": len(items),
        "problems": {},
        "queries": queries,
        "items": items,
        "labels": labels,
        "reserve_counts": {},
    }


SEEDS = {"evaluator_order": 11, "evaluator_side": 12}


def synthetic_key(seed: int = 1, pids=("P01", "P02", "P03")) -> tuple[dict, dict]:
    payload = synthetic_payload(seed)
    return payload, Q.build_key(payload, list(pids), SEEDS)


def synthesise_response(
    key: dict,
    pid: str,
    p_b: dict,
    p_cj: float,
    rng: np.random.Generator,
    completion: float = 1.0,
    p_conf: float = 0.7,
    bias: float = 0.0,
    truth: dict | None = None,
    p_agree: float = 0.95,
) -> dict:
    """A response file as the questionnaire would export it.

    ``p_b[condition]`` is the planted probability of choosing B in a judgeable item, ``p_cj`` the
    cannot-judge rate, ``completion`` the share of items answered (the first ones in the
    evaluator's own order, as a stopped session would leave them).
    """
    plan = key["plans"][pid]
    ids = [p["item_id"] for p in plan]
    answers = {}
    n_done = int(round(completion * len(plan)))
    for step in plan[:n_done]:
        it = key["items"][step["item_id"]]
        b_left = step["b_left"]
        lab = key["labels"]
        left = lab[it["b"] if b_left else it["c"]]
        right = lab[it["c"] if b_left else it["b"]]
        if rng.random() < p_cj:
            choice = "cannot_judge"
        else:
            if truth is not None:  # shared latent item truth: agreeing raters follow it
                pick_b = (
                    truth[step["item_id"]] if rng.random() < p_agree else not truth[step["item_id"]]
                )
            else:
                pick_b = rng.random() < min(1.0, max(0.0, p_b[it["condition"]] + bias))
            choice = "left" if pick_b == b_left else "right"
        answers[step["item_id"]] = {
            "choice": choice,
            "confidence": int(rng.integers(1, 4)) if rng.random() < p_conf else None,
            "familiarity": {
                "a": int(rng.integers(1, 4)),
                "left": int(rng.integers(1, 4)),
                "right": int(rng.integers(1, 4)),
            },
            "time_ms": int(rng.integers(15000, 150000)),
            "visits": 1,
            "left": f"{left['name']} | {left['team']}",
            "right": f"{right['name']} | {right['team']}",
        }
    return {
        "schema": A.SCHEMA,
        "design_version": key["design_version"],
        "participant": pid,
        "package_nonce": "synthetic",
        "language": "pt",
        "consent": True,
        "complete": n_done == len(plan),
        "sessions": 2,
        "n_items": len(plan),
        "item_order": ids,
        "league_knowledge": {},
        "debrief": {"guessed_method_suggestion": "sometimes", "comments": ""},
        "answers": answers,
        "checksum": A.fnv1a(A.canonical(ids, answers)),
        "SYNTHETIC": True,
    }
