# Phase 3 Tier 1: neighbourhood reproducibility, results (run 1)

**Protocol:** `docs/phase3_similarity_protocol.md` v1.0, blob `7acff6bc9d02c608ce0a3266181f669d3ccbf0f0`
(frozen, unchanged). **Run:** one execution, 2026-11-20, code head `3aba87a` (clean tree; authorisation commit
`34177ca`), `STAGE execute DONE`, Python exit 0, 43 s, peak committed memory 1.33 GB. Aggregates:
`reports/phase3/wp8_results.json`; input hashes: `reports/phase3/wp8_input_hashes.json`. Player-level files
stay in ignored `data/interim/phase3/`. **Provisional and not externally validated.** One season (Wyscout
2017/18), one provider, style not quality.

**Headline (protocol K):** the confirmatory decision is **inconclusive**. The reproducible neighbourhood
structure is clearly above the random-list benchmark, but whether it reaches the pre-registered practical
minimum (S₅ > 1.0) is not settled. This is *not* validated similarity.

## 0. Population and run record
1,375 queries (DF 576, MD 531, FW 268; 98 teams), 1,373 candidates after dedup (matches `--check`).
Effective post-dedup G-rw pools: 128–287, median 265 (protocol E.1 gave 129–287 before dedup); G-ctx 39–105;
G-role 260–572. Shuffle control (half-1 identities shuffled within role): S₅ = −0.0002, 95% interval
[−0.016, 0.017], passed.

## A. Primary confirmatory result (C1)
| Item | Value |
|---|---|
| S₅ (G-rw, odd/even, n = 1,375) | **0.988** |
| 90% / 95% interval | [0.930, 1.048] / [0.919, 1.062] |
| One-sided 95% lower bound L (5th pct) | **0.930** |
| Upper bound U (97.5th pct, the upper end of the two-sided 95% interval; used only by the "below" rule) | **1.062** |
| Verdict (G.3) | **Inconclusive** (L ≤ 1.0 and U ≥ 1.0) |
| Chance check | above the random-list benchmark but below the practical threshold (5th pct > 0) |
| Ladder | weak (0.5–1.0), at its upper edge |
| Bootstrap tail proportions | #{S* ≤ 1.0}/B = 0.63; #{S* ≤ 0}/B = 0 (descriptive, not p-values) |
| Mean shared neighbours c₅ | 1.10 of 5 against random-list mean 0.111: an excess of 0.99 neighbours (the ratio, about ten times, depends on pool size and is not comparable across galleries) |
| λ₅ | 0.202 |
| Share with c₅ ≥ 1 / ≥ 2 | 68.4% / 29.5% against hypergeometric 10.6% / 0.4% |

Reading: on average about one of five neighbours recurs across halves, roughly ten times chance, and the
point estimate sits 0.012 below the practical threshold. The bootstrap cannot separate it from 1.0, and the
interval is probably too narrow (section E), so the threshold question stays open.

## B. Registered sensitivities (same statistic and rule; none replaces C1)
| Analysis | S₅ | 95% interval | Verdict |
|---|---|---|---|
| G-ctx (exposure-matched pools, 39–105) | 1.373 | [1.296, 1.452] | meets the S₅ > 1 rule (sensitivity only; not confirmatory) |
| G-role (role only, 260–572) | 0.892 | [0.830, 0.958] | below threshold |
| X3 non-location ablation | 0.825 | [0.764, 0.891] | below threshold |
| Gap split early/late (n = 1,350) | 0.513 | [0.452, 0.578] | below threshold |
| k = 10 (descriptive, no verdict) | 2.539 | [2.416, 2.672] | n/a |

The sensitivities point in different directions and are reported as found: exposure-matched pools give
higher excess (their random-list benchmark is also higher), broader pools and the non-location ablation give
slightly lower values, and the temporally separated gap split roughly halves the excess. None is promoted
to a confirmatory result. *Random splits (descriptive, never pooled):* per-repeat population (mean n 1,366.5)
S₅ 0.901–1.001, mean 0.944, sd 0.027; fixed population (n = 1,257) 0.954–1.058, mean 0.995, sd 0.025.
The split changes S₅ by about ±0.05, comparable to the distance of C1 from the threshold. The registered
odd/even split of C1 (0.988) is above the per-repeat mean (0.944) and near the top of the per-repeat range (maximum 1.001), but within the fixed-population range (0.954-1.058, mean 0.995), where some splits are higher. The two sets use different populations and pools, so they are not directly comparable to C1 or to each other. Neither set contradicts the inconclusive verdict, and neither is pooled or tested. The gap-split drop (0.513) is far larger than this split
variability (sd about 0.03); it combines temporal change, removal of shared-match context and a lower
per-part minutes floor (300 against 450), which this design cannot separate.

## C. Context alignment and hubness (DESCRIPTIVE; alignment is not causation)
| Comparator | AG_Z [95%] | S₅^Z [95%] | ρ_Z [95%] |
|---|---|---|---|
| Z_loc (location only) | 0.337 [0.307, 0.368] | 0.618 [0.568, 0.668] | 0.341 [0.314, 0.370] |
| Z_team (team-mean profile) | 0.138 [0.109, 0.171] | 1.532 [1.262, 1.807] | 0.139 [0.113, 0.171] |
| Z_exp (minutes, matches) | 0.018 [0.002, 0.034] | 0.789 [0.741, 0.841] | 0.018 [0.002, 0.034] |

About a third of the reproducible excess aligns with location-only neighbourhoods, about 14% with
team-context neighbourhoods and about 2% with exposure. Context-only representations are themselves
reproducible (Z_team S₅^Z 1.53), so context is a plausible contributor to the neighbourhoods; this analysis
cannot say how much it causes. Composition: same-league share of list members 22.1% against a pool base
rate of 19.3% (by league 19.6–24.0% against 17.2–20.0%); same minutes-tertile 34.9% against 33.2%.
S₅ by role: **DF 0.69 [0.60, 0.78]; MD 1.18 [1.09, 1.27]; FW 1.25 [1.12, 1.39]**; by league 0.84 (Spain) to
1.16 (Italy), with wide intervals. Defenders (42% of queries) pull the pooled value down; these
stratum values are descriptive, post hoc, unadjusted for multiplicity and have no registered threshold. Role
point estimates above 1.0 (MD, FW) are not confirmatory results, and the stratum intervals share the
too-narrow team bootstrap of section E. The data cannot say whether the lower defender value reflects less
style variation, a representation less suited to defenders, or noisier defender profiles.

**Hubness.** k-occurrence maximum 24 (half 0) and 29 (half 1), against uniform-rate ratios up to 4.7 and
5.8; skewness 1.2; 101 and 88 candidates (7.4% and 6.4%) never listed. The top 5% of candidates (69) hold
15.7% and 15.1% of list slots (below the 25% flag). Spearman correlation of the two halves' k-occurrence is
0.476: popularity is partly shared. The top-5% hubs contribute 17.5% of total overlap, and a hub-removed
rerun gives S₅ = 0.984 [0.917, 1.057]: hubs do not drive the result.

## D. Feature-block explanations (DESCRIPTIVE)
List neighbours have a mean squared distance of 0.43 against 1.61 for an average random pool pair. The
ratio of neighbour to random-pair squared distance by group (lower = more alike): team-context-sensitive
features (A1, A5, B8, D1, D2) 0.16; mainly style (A2, A3, B1, B2, B6) 0.34; mixed (A6, B3, B4, B7) 0.31;
deployment 0.38. By block: D_volume 0.15, A_action_mix 0.25, B_passing 0.32, C_location 0.38. Neighbours are
closest on the team-context-sensitive features, consistent with section C, while the style groups are also
substantially closer than random pairs. Case-file explanations and rank stability exist only locally.

## E. Limitations of inference
- The team-cluster bootstrap covers only query-team variability. Leave-one-team-out: query-side S₅ 0.976 to
  0.996; full deletion 0.970 to 1.008 (a single team's removal can move the point estimate across 1.0); the
  point-estimate moves do not change the interval-based decision (the JSON records that no deletion changes
  it); the jackknife SE 0.066 is **1.83 times** the bootstrap SE 0.036, so **the bootstrap interval is probably too
  narrow because of candidate-side dependence**, and the true uncertainty about the threshold is larger.
- Not covered: candidate-side dependence, shared-match dependence (97.0% of matches have rows in both global
  halves; 8.05% of G-rw pool pairs met across halves), split variability, season/league/provider variability.
- Season-level pools are a transductive evaluation context, not a prospective scenario; 7.5% of players
  change width class between halves.
- Features were selected on these players; coarse role and model-derived width; no popularity-preserving
  null; k²/m is a random-list benchmark only.

## F. What this does and does not establish
**Established (provisionally):** within one season of Wyscout data, top-5 neighbourhoods among different
players of the same role and width class recur across disjoint halves of each player's matches well above
the random-list benchmark (an excess of about one neighbour of 5; ~1.1 of 5 recur), and the top-5% hubs do
not drive it (no popularity-preserving null exists, so moderate popularity inflation is not excluded).
Interleaved odd/even halves share match-level context; the temporally separated split gives about half
the excess. **Not
established:** that this reaches the pre-registered practical minimum (inconclusive); that the
neighbours play alike as experts mean it (**independent validation of playing-style similarity remains
untested**); that results hold for other seasons, providers or prospective use; anything about quality.
The structure is partly aligned with location and team context, and is weakest for defenders and in the
temporally separated split.

## Notes on process
Executed once as authorised; no parameter, population, seed or feature was changed after seeing output, and
no rerun is planned. `execution_authorised` was restored to `false` afterwards with the authorisation and run
history kept in `configs/wp8_config.json`.
