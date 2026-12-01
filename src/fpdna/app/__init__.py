"""Football Player DNA: a local, offline, single-file comparison app over the frozen model.

``build_html`` injects the (private, locally generated) data into the page template. Nothing is
uploaded or fetched: the page has a restrictive Content-Security-Policy and no network calls.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

TEMPLATE = Path(__file__).parent / "index.html"
BLOCKS = {
    "A_action_mix": "Mix de acções",
    "B_passing": "Passe",
    "C_location": "Localização no campo",
    "D_volume": "Volume de acções",
}


def build_html(data: dict) -> str:
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", r"<\/")
    return TEMPLATE.read_text(encoding="utf-8").replace("__APP_DATA__", blob)


def synthetic_app_data(n: int = 60, seed: int = 0) -> dict:
    """Invented players and vectors for the demo and tests (same schema as the real build)."""
    rng = np.random.default_rng(seed)
    roles = ["DF", "MD", "FW"]
    players = [
        {
            "id": f"s{i}",
            "n": f"Demo Player {i}",
            "fn": f"Demo Player {i}",
            "y": "1990",
            "t": f"Demo Club {i % 6}",
            "l": ("England", "Spain")[i % 2],
            "r": roles[i % 3],
            "m": 1500 + i,
            "w": "central",
            "b": ("stable", "moderate", "low")[i % 3],
            "c10": 1.0,
            "e": "mid",
        }
        for i in range(n)
    ]
    blocks = [b for b in BLOCKS for _ in range(3)]
    z = rng.normal(size=(n, len(blocks)))
    w = np.full(len(blocks), 1 / len(blocks))
    order, dist, rand = [], [], []
    for i in range(n):
        pool = [
            j
            for j in range(n)
            if j != i and players[j]["r"] == players[i]["r"] and players[j]["t"] != players[i]["t"]
        ]
        d = {j: float(np.sqrt((w * (z[i] - z[j]) ** 2).sum())) for j in pool}
        pool.sort(key=lambda j: d[j])
        order.append(pool)
        dist.append([round(d[j], 4) for j in pool])
        rand.append(
            [
                float(
                    np.mean(
                        [
                            (w * (z[i] - z[j]) ** 2)[
                                [k for k, b in enumerate(blocks) if b == nm]
                            ].sum()
                            for j in pool
                        ]
                    )
                )
                for nm in BLOCKS
            ]
        )
    return {
        "version": "synthetic",
        "players": players,
        "z": z.round(3).tolist(),
        "w": w.round(6).tolist(),
        "blocks": blocks,
        "block_names": BLOCKS,
        "order": order,
        "dist": dist,
        "rand_d2": rand,
    }
