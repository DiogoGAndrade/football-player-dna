# Phase 3 Tier 1 (WP8-2): implementation notes

**Written:** 2026-11-19, on branch `feature/wp8-2-tier1-implementation`, **before any real similarity
result.** Scope authorised by Diogo: implementation and technical validation only. **No real player
similarity distance, neighbour list or ranking has been computed, inspected or written.**
**Frozen protocol:** `docs/phase3_similarity_protocol.md` v1.0, Git blob
`7acff6bc9d02c608ce0a3266181f669d3ccbf0f0` (unchanged). `configs/wp8_config.json` transcribes it and holds
`"execution_authorised": false`; `scripts/run_wp8.py --execute` refuses to run while it is false.

## 1. Files

| File | Purpose |
|---|---|
| `src/fpdna/retrieval/similarity.py` | Pure functions: pools and identity exclusions, one candidate per person, tie-weighted top-k, weighted overlap, random-list benchmark, S_k, bootstrap decision rule, hubness, context alignment, leave-one-team-out, composition, block decomposition, case-file helpers, shuffle control, memory budget |
| `scripts/run_wp8.py` | Runner: `--check` (metadata only), `--dryrun` (every feature replaced by noise), `--execute` (guarded). Reuses `Ctx`, `season_width`, `build_halves`, `odd_even`, `random_split`, `gap_labels`, `Population`, `embed`, `make_configs`, `C.distances`, `team_only_vectors`, `ClusterBootstrap`, the blob guard and the memory logger **unchanged** |
| `configs/wp8_config.json` | Transcription of the protocol, protocol blob, `execution_authorised: false` |
| `tests/test_similarity.py` | 63 synthetic tests (no dataset) |
| `reports/phase3/wp8_report_template.md` | Reporting structure A-F (section 6 below) |
| `docs/phase3_implementation_notes.md` | This file |

No WP6/WP7 code, config, protocol or result was modified (`git diff main --stat` on those paths is empty).

## 2. Fidelity to the frozen protocol

| Protocol | Implementation |
|---|---|
| B.1 lists | `Scenario.emb` = `embed(pop, cfg, ref_half=h, qry_half=h)` and `C.distances`; standardisation fitted per half on the 1,375 population profiles; one pool mask for both halves (`reproducibility` asserts equal pool sizes) |
| B.3 ties | `tie_weights`: delta = k-th smallest pool distance, r strictly smaller, t tied, weights 1 / (k - r)/t / 0; sum = k (tested, including heavy ties); exact enumeration (m = 6, k = 2 gives 2/3) and Monte Carlo checks |
| C pools | `base_exclusion` (self, same person, teammate), `candidate_flags` (one profile per person: more regulation minutes; both stay queries), `PoolBuilder.mask` re-applies every exclusion on each call, so deletions and hub removal cannot reinstate one |
| E.1 galleries | G-rw (role x season width), G-ctx (+ minutes tertile), G-role; classes from season metadata, identical for both lists |
| F, G | `S_5`, `e_k`, lambda, shares against hypergeometric values; `ClusterBootstrap.means` on the WP6 matrix (98 teams, B = 2,000, seed 20261121); `decide`: supported L > 1.0 (strict), below U < 1.0 (strict), else inconclusive; chance check; tail proportions labelled descriptive; ladder |
| H.1 | G-ctx, G-role, gap split (single-team, >= 300 lower-bound minutes per part, pools rebuilt), X3 ablation, k = 10 (descriptive, no verdict) |
| H.2 | (a) query-side, (b) full deletion with lists re-taken from precomputed distances, jackknife SE and ratio to bootstrap SE, 1.25 flag sentence; never changes the decision |
| H.3 | k-occurrence, opportunity, rates, quantiles, skewness, top-5% slot share (flag 25%), never listed, Spearman, overlap share of top hubs, hub-removed rerun |
| H.4 | Z_loc (X2), Z_team (`team_only_vectors`), Z_exp (half minutes_lo and matches); AG_Z (opposite halves), S_5^Z, rho_Z only if the 5th percentile of S_5 > 0 |
| H.5, H.6 | same-league share and tertile concordance against pool base rates, S_5 by role and league, block and E.3-group decompositions (aggregate in the report; player-level only locally) |
| C case files | seeded 60 (20 per role, seed 20261400) plus 10 highest and 10 lowest c_5 by rule; written only to `data/interim/phase3` (ignored) |
| J stop conditions | protocol blob, pool < 20, < 100 queries in a role, missing feature value (`W.matrix`), memory ceiling, no authorisation, failed shuffle control, population count mismatch |

## 3. Decisions that were NOT in the protocol (flagged, nothing chosen silently)

These are implementation readings of under-specified details. None changes the registered statistic,
threshold or decision rule. **Items 1 and 2: Diogo accepted the defaults in chat (2026-11-20): both random-split populations are reported, and the post-dedup pool sizes are the registered pools.** This is not the G4.12 execution authorisation.

1. **Random-split population (D).** The protocol says "20 random splits, C1 statistic only" but not which
   profiles are queried. The runner reports **both** WP6 conventions: *per repeat* (single-team profiles
   qualifying under that split) and *fixed* (their intersection). Nothing is pooled. **Decision needed:**
   which is the headline descriptive population, or keep both.
2. **Dedup changes the published pool sizes by one.** The metadata audit counted both profiles of the 2
   multi-profile persons as candidates. After the registered dedup, G-rw has 128-287 (median 265) instead
   of 129-287, and G-role 260-572 instead of 262-572; G-ctx is unchanged (39-105). `--check` reproduces the
   audit exactly when dedup is off. The protocol numbers in E.1 are therefore pre-dedup. **Decision
   needed:** none, if the post-dedup sizes are accepted as the registered pools; the report will state both.
3. **Dedup tie and fixed candidate set.** "More regulation minutes" is `minutes_mid__regulation`, the
   season mid-point (the quantity already used for the tertile). Ties go to the lower position. Under
   leave-one-team-out (full deletion) the candidate set is **not** re-selected (<= 2 persons affected).
4. **Hubness details (H.3).** "Uniform value of the rate" is implemented as U(j) = sum over pools containing
   j of k / m_i (so the ratio N / U equals 1 on average under uniform lists); both the rate N / O and the
   uniform rate U / O are reported. "Top 5%" = ceil(0.05 x number of candidates), ties by position; the
   flag is "at least 25%"; "never listed" means k-occurrence exactly 0 in that half. The hub-removed rerun
   keeps hubs as queries and removes them as candidates only.
5. **Shuffle control (J).** "S_5 not near 0" is implemented as: after permuting the half-1 profile identities
   within role (marginals identical, correspondence destroyed), the 95% team-bootstrap interval of S_5
   contains 0. The permutation is exchangeable within a role pool, so E[S_5] = 0 exactly. On the real
   features this control runs first inside `--execute`; it stops the run if it fails.
6. **Ties** are exact floating-point equality (the protocol's "d = delta"). Context comparators with
   identical vectors (Z_team) tie exactly (tested).
7. **Bootstrap SE** for the jackknife ratio is `numpy.std(S*, ddof=1)`; the jackknife covers the teams
   present in the population (98 in the metadata check).
8. **rho_Z** is a ratio of resampled means; if the 5th percentile of S_5 is positive but a few resamples
   have S* <= 0, the count is reported next to the interval.
9. **Season-level metadata in the dry run.** `--check` and `--dryrun` use the real role, team, league,
   minutes and season width class (a representation column, as in the committed metadata audit), but every
   half-level feature is replaced by standard-normal noise (WP6 mechanism). A safeguard stops the run if
   the half features do not look like noise. No real feature distance exists anywhere in the preparation.

## 4. Technical validation (synthetic and noise only)

- **Tests:** 63 new synthetic tests (candidate pools and masking by hand, duplicate persons, within-half
  feature use, identical pools, boundary ties, weights sum to k, E = k^2/m exactly and by simulation,
  hand-computed S_5, bootstrap toy and decision-rule boundaries, hubness by hand, alignment, leave-one-team-out
  against a manual re-implementation, jackknife toy, block decomposition sums, determinism, memory budget,
  execution guard, repository hygiene). Full suite: 222 passed (159 existing + 63 new), ruff clean.
- **`--check`** (metadata only, no distances): population 1,375 (DF 576, MD 531, FW 268), 2 same-person pairs,
  1,373 candidates, pool sizes as in section 3 item 2, no self/teammate/same-person entry, season classes
  symmetric, every bootstrap resample non-empty, estimated peak 387 MB.
- **`--dryrun`** (noise): S_5 = -0.010 (95% interval about -0.03 to 0.01) in G-rw, below-threshold wording with
  "not distinguishable from the random-list benchmark"; shuffle control passes; all sensitivities near 0;
  20 random splits spread about +-0.01; the run is bit-identical on repetition (result digest equal).
- **Decision-rule demonstration (synthetic planted signal, noise features):** sigma 0 gives below threshold;
  sigma 0.3 supported (strong); sigma 0.6 supported (moderate); sigma 0.7 inconclusive; sigma 0.8 below
  threshold ("above the random-list benchmark but below the practical threshold"). The same code path
  returns all three outcomes without any change of method.
- **Resources:** about 1.4 GB peak committed memory, about 95 s end to end on the dry run (the real run is
  expected to be similar); the largest dense objects are 1,375 x 1,375 float matrices (15 MB each).

## 5. What a noise dry run cannot show

Noise features have no candidate popularity (hubs), no team structure and no shared-match dependence, so the
dry run checks code paths, determinism, null behaviour and resources, **not** hubness, alignment or
interval coverage. Those remain exactly as limited as the protocol states (G.4, M).

## 6. Real-data run: required steps (separate authorisation)

1. Diogo decides section 3 items 1 and 2 (or accepts the defaults) and gives the G4.12 execution
   authorisation in chat.
2. In its own commit, set `"execution_authorised": true` and fill `"execution_authorisation"` with the
   authorisation text and date; change no other field. Commit everything else first: the tree must be clean.
3. `$env:FPDNA_MAX_COMMIT_MB = "4000"` then `python -u scripts/run_wp8.py --execute`.
4. Success = `STAGE execute DONE` plus a logged Python exit code 0. Aggregates go to
   `reports/phase3/wp8_results.json`; player-level files to `data/interim/phase3/` (ignored).
5. Fill `reports/phase3/wp8_report_template.md` from the JSON; do not edit methodology after seeing results.
