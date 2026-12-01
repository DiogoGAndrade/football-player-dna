"""WP9 technical study (synthetic only): is the team bootstrap SE, or the full-deletion
leave-one-team-out jackknife SE, calibrated when every feature is pure N(0, 1) noise?

Uses the REAL pool structure (role, season width class, team; metadata only) with independent
standard-normal features in two parts. Replicates the S_5 statistic 60 times and compares the
empirical SD of S_5 across replicates with the mean bootstrap SE and the mean jackknife SE (the
first 6 replicates; the jackknife is the slow part). No real feature, distance or list is used;
the output goes to data/interim/wp9/noise_calibration.json (ignored by Git).

Usage:  python -u scripts/wp9_noise_calibration.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_wp6 as W  # noqa: E402
import run_wp9 as R9  # noqa: E402

from fpdna.retrieval import core as C  # noqa: E402
from fpdna.retrieval import similarity as S  # noqa: E402
from fpdna.retrieval import wp9 as N  # noqa: E402

REPLICATES, JACKKNIFE_REPLICATES, SEED = 60, 6, 2026


def main() -> None:
    W.NOISE.append(np.random.default_rng(R9.CFG["seeds"]["noise"]))     # no real half-level feature
    ctx = R9.R8.context()
    d = R9.build_design(ctx)
    sc, mask = d.sc, d.mask
    w = np.full(23, 1 / 23)
    rng = np.random.default_rng(SEED)
    teams = np.unique(sc.team)
    s5, bs_se, jk_se = [], [], []
    for rep in range(REPLICATES):
        z = [rng.normal(size=(sc.n, 23)) for _ in range(2)]
        dist = [C.distances(x, x, w, "euclidean") for x in z]
        res = S.reproducibility(dist[0], dist[1], mask, R9.K)
        s5.append(res.S)
        boot = S.team_bootstrap_means(ctx.bs, res.e, sc.cluster[res.rows])
        bs_se.append(float(np.std(boot, ddof=1)))
        if rep < JACKKNIFE_REPLICATES:
            _, mat = N.loto_by_group(dist[0], dist[1], d.pools, sc.team, teams, res.rows, R9.K,
                                     sc.role)
            jk_se.append(S.jackknife_se(mat[:, 0]))
    sd = float(np.std(s5, ddof=1))
    out = {"replicates": REPLICATES, "mean_S5": float(np.mean(s5)), "empirical_sd_of_S5": sd,
           "mean_bootstrap_se": float(np.mean(bs_se)),
           "mean_jackknife_se": float(np.mean(jk_se)), "jackknife_replicates": JACKKNIFE_REPLICATES,
           "bootstrap_se_over_empirical_sd": float(np.mean(bs_se)) / sd,
           "jackknife_se_over_empirical_sd": float(np.mean(jk_se)) / sd}
    R9.INTERIM.mkdir(parents=True, exist_ok=True)
    (R9.INTERIM / "noise_calibration.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
