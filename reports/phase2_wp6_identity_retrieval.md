# Phase 2 (WP6): split-half identity retrieval: results

**Run:** 2026-11-15. **Protocol:** [`docs/phase2_identity_retrieval_protocol.md`](../docs/phase2_identity_retrieval_protocol.md)
revision 2, approved at Gate 2, frozen as Git blob `f7c5880` (commit `6984434`, merged in `fdc1336`).
**Implementation notes and clarifications made before execution:**
[`docs/phase2_implementation_notes.md`](../docs/phase2_implementation_notes.md).
**Aggregates:** [`phase2/wp6_results.json`](phase2/wp6_results.json). Per-query tables stay in
`data/interim/phase2/` (ignored by Git).

```bash
python -u scripts/run_wp6.py
```

**Preregistered verdict: internal consistency SUPPORTED.** Within their own team, a player's
second half of the season is recognised from the first (and vice versa) far better than by a ranking
that already knows team and coarse role (ν = 0.86, 95% CI 0.84–0.88; preregistered bar 0.10). H2
and H3 are also rejected. **This supports internal consistency of the representation in this
season only. It does not show generalisation, cross-league transfer, similarity between different
players, or anything about player quality** (section 7).

---

## 1. Fidelity to the protocol

| Item | Evidence |
|---|---|
| Protocol frozen | The run script computes the protocol's Git blob and stops if it is not `f7c5880…`; logged at start |
| Configuration | `configs/wp6_config.json` transcribes the protocol (blocks, 25% weights, 450 minutes, seeds, α, δ_min) |
| Code frozen before the run | Git blobs: `run_wp6.py` `a4482b0`, `retrieval/core.py` `4a5f2da`, `retrieval/inference.py` `463eebe`, config `6be6b52` |
| Primary configuration | Conservative eligibility at 900 regulation minutes; ≥ 450 lower-bound minutes per half; chronological odd/even, both directions; profile target with same-person masking; 23 primary columns (folded grid); within-role rank scores fitted on the reference half; raw D1; block-weighted Euclidean |
| Checks A–J | Implemented and unit-tested (implementation notes, section 1) |
| Clarifications | 17 written before execution (implementation notes, section 2); none changes a preregistered choice |
| Order of work | Unit tests → label-shuffled smoke test → noise dry run → **one** real run. No parameter was changed after the real run. |

**Deviations:**
1. The configuration file did not exist at Gate 2; it is a transcription written before execution
   (procedural).
2. Before the real run, the "nearer another role" stratum was corrected to use conservative outfield
   profiles, as in Phase 1.3 (it had included goalkeepers in a draft). Descriptive only.
3. **B3f is not a pure team baseline (found after the run; not changed).** A leave-one-out teammate
   mean equals (team sum − own value) / (n − 1), so it still carries the player's own values with a
   negative weight, which helps it identify the player. Its MRR (0.44) therefore overstates what team
   identity alone achieves. The B3 team oracle (0.23) is the clean team diagnostic.

## 2. Tests and resources

- `tests/test_retrieval.py`: **24 synthetic tests** (rank scores, ties, out-of-range values, zero
  variance, reference-only fitting, block weights in the distance, distances, Ledoit–Wolf, ranks,
  masking, exact baselines, planted and absent identity, direction averaging, cluster bootstrap,
  p-values, ν, Holm, verdict, disjoint split labels). Full suite: see the PR description.
- **Smoke test** (all labels shuffled): shuffle control passed; peak committed memory 1.04 GB.
- **Noise dry run** (every feature replaced by noise, full pipeline): full-gallery MRR 0.0047 against
  random 0.0055; within-team MRR 0.228 against within-team chance 0.232. Peak 1.19 GB.
- **Real run:** `STAGE wp6 DONE`, Python exit 0, **117 s, peak committed memory 1.10 GB**
  (ceiling 4 GB). Events never loaded. Label-shuffle control passed (MRR 0.0058 against B0 0.0055).

## 3. Population

| | Count |
|---|---|
| Conservative eligible (900 regulation minutes) | 1,492 |
| **Qualifying (≥ 450 lower-bound minutes in each half)** | **1,427** |
| Excluded | 65 (MD 28, FW 24, DF 13) |
| H1 queries (single-team) | 1,375 in 98 teams |
| Multi-team profiles (full gallery only) | 52 |
| Players with two qualifying profiles (masked) | 2 |

By league × role: England 124/115/57, France 122/110/59, Germany 100/106/50, Italy 116/103/65,
Spain 123/119/58 (DF/MD/FW).

## 4. Primary results

### 4.1 Hypotheses (odd/even, both directions averaged per profile, team-cluster bootstrap B = 2,000)

| | Statistic | Estimate | 95% CI | One-sided p | Decision |
|---|---|---|---|---|---|
| **H1** | Δ₁ = mean(s_G1 − W0) | **0.464** | 0.452–0.475 | 0.0005* | **Rejected** |
| H2 | Δ₂ = mean(s_full − B1) | 0.576 | 0.549–0.601 | 0.0005* | Rejected (Holm) |
| H3 | Δ₃ = Δ₁ without A1, A5, B8, D1 | 0.436 | 0.424–0.447 | 0.0005* | Rejected (Holm) |
| **ν** | Δ₁ / (1 − W̄0) | **0.859** | 0.839–0.879 | one-sided lower bound **0.843** | ≥ 0.10 |

\* 1/(B + 1), the smallest value the bootstrap can give: no resample was ≤ 0.

**Verdict: supported** (also under the alternative reading of the failure bound).

**Statistically significant and practically meaningful.** The bar was ν ≥ 0.10; the lower bound is
0.84. The representation achieves 86% of the possible improvement over a ranking that knows team and
coarse role.

### 4.2 Retrieval metrics

| Gallery | Candidates | MRR | Top-1 | Top-5 | Median rank | Null baseline |
|---|---|---|---|---|---|---|
| **Within team (G1)** | median 14 | **0.924** | **87.2%** | 99.4% | 1 | W0 0.460; chance 0.232 |
| Same team and role (G1r) | ≥ 3 (1,301 profiles) | 0.950 | 90.9% | — | — | chance 0.443 |
| **Full gallery** | 1,426 | **0.590** | **48.4%** | 71.9% | 2 | B1 0.014; random 0.0055 |
| Same role (G3) | — | 0.638 | 53.3% | — | — | 0.014 |
| Same league (G4) | — | 0.735 | 63.9% | — | — | 0.022 |

Directions agree: full MRR 0.592 (half 0 → half 1) against 0.588; within-team 0.923 against 0.926.
Person-level scoring changes no profile's score.

### 4.3 Diagnostics (full gallery; required, not pass/fail)

| Baseline | MRR | Primary minus baseline (95% CI) |
|---|---|---|
| B0 random | 0.006 | 0.584 (0.558–0.610) |
| B1 role-matched random | 0.014 | 0.576 (0.549–0.601) |
| B2 playing time only | 0.075 | 0.515 (0.488–0.542) |
| B4 league oracle | 0.022 | 0.568 (0.542–0.594) |
| **B3 team oracle** | **0.225** | **0.365 (0.339–0.389)** |
| B3f team-mean features (see deviation 3) | 0.442 | 0.148 (0.116–0.178) |
| **B5 team + role oracle** | **0.451** | **0.139 (0.113–0.164)** |

**Pre-declared reading: MRR > B5.** Full-gallery recognition exceeds what knowing both the team and
the coarse role would give. The margin over B5 (0.14) is much smaller than over B3 (0.36), so team
and position carry a large part of full-gallery recognition.

**Errors** (nearest non-self candidates):
- Teammates are **2.6× over-represented** among top-1 errors (2.5% against 1.0% of the gallery).
- Other-role candidates are under-represented (30% of top-1 errors against 64% of the gallery).
- Other-league candidates: 76% of top-1 errors against 80% of the gallery: a mild same-league pull.

## 5. Team and positional controls, ablations

| Configuration | Full MRR | Within-team MRR | ν (95% CI) | Δ₁ minus primary (paired, 95% CI) |
|---|---|---|---|---|
| **Primary** | 0.590 | 0.924 | 0.859 (0.839–0.879) | — |
| X1: without A1, A5, B8, D1 | 0.495 | 0.896 | 0.807 (0.785–0.829) | −0.028 (−0.036, −0.021) |
| X2: location block only | 0.276 | 0.845 | 0.713 (0.688–0.737) | −0.079 (−0.092, −0.067) |
| X3: non-location blocks only | 0.406 | 0.860 | 0.740 (0.715–0.766) | −0.065 (−0.073, −0.057) |

- Removing the four team-shaped features lowers full-gallery MRR by 0.09 but within-team retrieval
  only slightly: their contribution is mostly team identity, as expected.
- **Location alone identifies a player within the team very well (0.845)**, and so do the
  non-location blocks alone (0.860). Part of what is recognised is *where in the team a player is
  deployed* (side, depth), which is consistent behaviour but partly assigned by the coach.

**Stratified (primary; descriptive):**

| Stratum | n | Full MRR | Within-team MRR | W0 |
|---|---|---|---|---|
| DF / MD / FW | 585 / 553 / 289 | 0.505 / 0.653 / 0.640 | 0.882 / 0.961 / 0.941 | 0.412 / 0.430 / 0.623 |
| Nearer another role: no / yes | 1,053 / 374 | 0.561 / 0.670 | 0.912 / 0.957 | 0.475 / 0.420 |
| Single / multi-team | 1,375 / 52 | 0.595 / 0.440 | 0.924 / — | — |
| Smaller-half minutes, tertile 1 / 2 / 3 | 476 / 475 / 476 | 0.413 / 0.614 / 0.741 | 0.863 / 0.937 / 0.970 | — |
| League (Eng / Fra / Ger / Ita / Spa) | — | 0.622 / 0.560 / 0.583 / 0.600 / 0.582 | 0.925 / 0.917 / 0.934 / 0.934 / 0.912 | — |

- Spearman of percentile rank with the smaller half's minutes: −0.39. **More minutes, better
  recognition**: exposure limits retrieval, as Phase 1.3 predicted.
- Defenders are the hardest to recognise in the full gallery.

## 6. Registered sensitivity analyses (all reported; none replaces the primary)

| # | Variant | Full MRR | Within-team MRR | ν (95% CI) | Δ₁ − primary (95% CI) |
|---|---|---|---|---|---|
| — | Alternative distance (Manhattan) | 0.558 | 0.920 | 0.852 (0.832–0.872) | −0.004 (−0.008, −0.000) |
| S1 | 3 × 3 grid | 0.608 | 0.934 | 0.877 (0.858–0.897) | +0.010 (0.006, 0.014) |
| S2 | Location = C3–C5 only | 0.564 | 0.924 | 0.860 (0.840–0.880) | 0.000 (−0.004, 0.005) |
| S3 | Effective-dimension weights | 0.618 | 0.935 | 0.879 (0.861–0.897) | +0.011 (0.007, 0.014) |
| S4 | Equal column weights | 0.629 | 0.939 | 0.887 (0.870–0.905) | +0.015 (0.010, 0.020) |
| S5 | Duel-free A5, D2 | 0.558 | 0.912 | 0.836 (0.814–0.858) | −0.012 (−0.021, −0.004) |
| S6 | Per-90 duplicates for A2, A6, B4 | 0.587 | 0.927 | 0.864 (0.845–0.884) | +0.003 (0.000, 0.005) |
| S7 | On-ball-scaled D1 | 0.594 | 0.926 | 0.863 (0.844–0.882) | +0.002 (−0.002, 0.006) |
| S8 | Team-relative A1, A5, B8 (V2) | 0.604 | 0.921 | 0.854 (0.834–0.874) | −0.003 (−0.006, 0.001) |
| S9 | Location-residual standardisation | 0.482 | 0.855 | 0.732 (0.700–0.761) | −0.069 (−0.081, −0.057) |
| S10 | Global standardisation | 0.599 | 0.951 | 0.909 (0.894–0.924) | +0.027 (0.020, 0.033) |
| S11 | Actual time basis | 0.596 | 0.927 | 0.865 (0.845–0.884) | +0.003 (−0.001, 0.007) |
| S12 | Permissive eligibility | identical to primary (no added profile qualifies) | | | |
| S13 | Per-90 at lower / upper exposure | 0.590 / 0.588 | 0.925 / 0.923 | 0.860 / 0.857 | +0.001 / −0.001 |
| S14 | 600 minutes, ≥ 300 per half (1,650) | 0.537 | 0.893 | 0.814 (0.795–0.834) | +0.032 (0.027, 0.037)† |
| S15 | Within-block whitening | 0.535 | 0.887 | 0.791 (0.767–0.815) | −0.037 (−0.044, −0.029) |
| S16 | 65 excluded profiles as distractors | 0.588 | 0.922 | 0.859 (0.839–0.878) | +0.009 (0.007, 0.012) |

† On the 1,375 shared queries; the S14 gallery is larger.

**Every variant keeps ν far above 0.10** (lowest lower bound: 0.69, X2). The verdict does not depend on
any single choice.

**Not promoted, by rule:** S4 (equal column weights, which give location 39% of the variance), S3,
S1 and S10 score slightly higher than the primary. Under the protocol (K.5) this cannot change the
primary configuration; if wanted, it would motivate a separately registered analysis on new data.
S4's gain is consistent with location being highly identifying, which is also where team assignment
is strongest. Removing the location-explained part (S9) or whitening (S15) costs the most.

## 7. Secondary splits (descriptive)

| Split | Queries | Full MRR | Top-1 | Within-team MRR | ν | Δ₂ |
|---|---|---|---|---|---|---|
| **Odd/even (primary)** | 1,427 | 0.590 | 48.4% | 0.924 | 0.859 | 0.576 |
| **Temporal (first part of season vs rest)** | 1,435 | **0.447** | 34.3% | 0.876 | 0.770 (0.747–0.792) | 0.433 |
| 20 random splits, per-repeat population (1,409–1,425) | — | 0.561 (SD 0.008; 0.547–0.573) | — | 0.909 (0.900–0.917) | 0.831 (0.815–0.846) | 0.547 |
| 20 random splits, fixed 1,296 profiles | — | 0.586 (0.573–0.597) | — | 0.921 (0.913–0.929) | 0.848 (0.831–0.863) | 0.571 |

The 20 random splits share players and matches; they are not independent experiments and are not
pooled. **The temporal split is clearly harder** (full MRR 0.45 against 0.59): behaviour drifts
within a season, and the interleaved odd/even split benefits from it. The verdict criteria would still
be met on the temporal split, but it is descriptive.

## 8. Interpretation and limitations

**What is supported:** with the frozen representation, a player's matches in one half of the
2017/18 season identify the same player's other half, even among teammates and beyond coarse role
(claims 1 and 2 of the protocol).

**What is not shown:**
- **Generalisation to unseen seasons or players.** Features were selected using split-half
  reliability on the same 1,492 profiles (Phase 1.2b, 1.3). Retrieval is therefore optimistic by an
  amount that cannot be estimated without independent data. No other season or provider was used.
- **Cross-league transfer.** League, tagging and refereeing are confounded; the mild same-league pull
  among errors is descriptive only.
- **Similarity between different players.** Recognising the *same* player is necessary, not
  sufficient. No ground truth for style similarity exists here.
- **Player quality or scouting suitability.** Nothing here measures performance.

**Further limitations:**
1. **Within-team recognition is partly positional deployment.** Location alone gives a within-team
   MRR of 0.85: side and depth separate teammates of the same coarse role. Consistent deployment is
   behaviour, but it is partly the coach's decision, not only the player's style.
2. **Team and coarse role carry much of full-gallery recognition** (B5 0.45 against 0.59).
3. **B3f overstates team-only identification** (deviation 3).
4. **Odd/even interleaving flatters retrieval**; the temporal split is 0.14 lower in full MRR.
5. **Exposure matters**: players with fewer minutes per half are recognised much less well.
6. **p-values are at the bootstrap's resolution** (0.0005); they say "no resample at or below zero",
   not an exact probability.
7. **One season, one provider, historical data (2017/18).** Nothing here is a current assessment.
8. **No novelty is claimed.** Identity retrieval as validation follows established practice (Player
   Vectors, Decroos & Davis); a systematic literature review has not been done.

## 9. Post-run review (2026-11-16)

A scientific review of the committed results was done after the run, **without rerunning the
experiment or changing any number above**.

**State checked:** CI passed on `4e3a57c`; all 136 tests passed (24 retrieval tests); the results
record protocol blob `f7c5880` and the committed configuration; the committed code is byte-identical
to the hashes recorded before the run; the headline values (MRR, Δ₁, Δ₂) recompute exactly from the
per-query table.

**B3f: classified as a methodological limitation, not a software defect.**

| Question | Finding |
|---|---|
| What it is | A required, descriptive full-gallery diagnostic (protocol F.2): each profile replaced by the leave-one-out mean of its teammates' standardised vectors in the same half |
| Implementation | Matches the protocol's definition exactly (implementation notes, clarification 5). No coding error. |
| The limitation | A leave-one-out mean is (team sum − own vector) / (n − 1): it still contains the player's own vector, with weight −1/(n − 1), so it carries individual identity. The protocol's description "what feature-based team identification achieves" is therefore wrong for this definition. |
| Effect on H1, H2, H3, verdict | **None.** B3f is not used in any hypothesis, the verdict, or the pre-declared reading of section G (which uses B3 and B5 only). |
| Effect on diagnostics | Only the B3f row: its MRR (0.442) and the margin "primary − B3f = 0.148" must not be read as a margin over team-only identification. |
| Logical check | Any representation identical for all teammates can at best identify the team and then tie the teammates, so its MRR cannot exceed the team oracle B3 (0.225). B3f's 0.442 > 0.225 proves it uses individual information. |
| Synthetic check (independent, no real data) | Individual signal and no team effect: B3f MRR 0.997, against 0.286 for a true team-only vector (the full team mean, identical for all teammates; 0.286 = 2/(n + 1), the theoretical value for a perfectly identified team with tied teammates). Team effect only: B3f 0.413, against the team oracle's 0.408. B3f behaves as a team baseline only when there is no individual signal. |
| Committed results | **Correct as computed.** Only the interpretation of B3f as team-only is invalid. |
| Correction | **None applied.** B3 already gives a clean upper bound for team-only identification. A corrected team-feature diagnostic (full team mean) may be added later only as a separately labelled, post-run supplementary analysis, reported beside the original. |

**Review conclusions** (unchanged numbers, sharper reading):
- The preregistered verdict stands: **supported**.
- Team and coarse role explain much of full-gallery recognition (B5 0.451 against 0.590).
- Within-team recognition is strong but cannot be separated from fine positional deployment (location
  alone gives within-team MRR 0.845).
- Retrieval is weaker on the temporal split (full MRR 0.447).
- External validity is limited by feature selection on the same players.
