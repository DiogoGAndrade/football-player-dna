# WP6 implementation notes: pre-execution checks and clarifications

**Written:** 2026-11-15, **before any player-to-player distance was computed**, after Diogo
authorised G8.
**Frozen protocol:** `docs/phase2_identity_retrieval_protocol.md`, revision 2, Git blob
`f7c5880cbf172f7ff9cd9d777b37c684cdbac4be`, last changed in commit `6984434`, merged to `main` in
`fdc1336` (PR #9). The configuration file `configs/wp6_config.json` transcribes it and records the
same blob hash; the run script refuses to start if the protocol file's blob hash differs.

**Rule:** nothing below changes a preregistered choice. Where the protocol was ambiguous or silent,
the reading chosen is the most literal one, and it is written down here before execution.

## 1. Checks A–J

| # | Check | Implementation | Verified by |
|---|---|---|---|
| A | ν | ν = Δ₁ / (1 − w̄), where Δ₁ = mean_q (s_q − w_q) and w̄ = mean_q w_q over the H1 queries. The denominator is the gap between the null and a perfect score (RR = 1). **Edge case:** w̄ = 1 only if every query is the only player of its role in its team; the code raises an error. Stage 0: never close (teams have 11–19 players). In each bootstrap resample ν* is recomputed as Δ₁* / (1 − w̄*). | `test_nu_definition`, `test_nu_edge_case` |
| B | Tests and bounds | One-sided p for Δ > 0: p = (1 + #{Δ* ≤ 0}) / (B + 1), B = 2,000. Reject at α if p ≤ α. One-sided 95% lower bound = 5th percentile of the bootstrap distribution; one-sided upper = 95th; two-sided 95% interval = 2.5th–97.5th. With B = 2,000, "p ≤ 0.05" and "5th percentile > 0" can differ only when 100 of 2,000 resamples are ≤ 0; p is the decision rule. | `test_pvalue_and_bounds` |
| C | δ_min = 0.10 | Supported needs the one-sided 95% lower bound of ν ≥ 0.10. Failure needs **the upper end of the two-sided 95% interval** (97.5th percentile) < 0.10: see clarification 2.1. | `test_verdict_*` |
| D | H1–H3 | H1: Δ₁ > 0, one-sided, α = 0.05. If, and only if, H1 is rejected: Holm on {H2: Δ₂ > 0, H3: Δ₃ > 0} at familywise α = 0.05 (smaller p against 0.025, the other against 0.05; stop at the first non-rejection). | `test_holm`, `test_gatekeeping` |
| E | Cluster bootstrap | One matrix of team counts K (2,000 × 98 teams, seed 20261121) is drawn once. For any per-query statistic, a resample mean is (K · cluster sums) / (K · cluster counts). Galleries, distances and ranks are computed once and never resampled; the same K is used for every configuration, so all comparisons are paired. | `test_cluster_bootstrap_matches_direct_resampling` |
| F | Directions | s_q = mean of the two directions' reciprocal ranks, computed per profile before any statistic. | `test_direction_average` |
| G | Block weights in the distance | Each column is multiplied by √(W_b / n_b) before the Euclidean distance (by W_b / n_b before Manhattan). On unit-variance data, each block's expected contribution to d² is W_b regardless of its column count. | `test_block_weights_in_distance` |
| H | Reference-only fitting | The standardiser, residual regressions, effective-dimension weights, whitening and V2 role means are fitted on the reference matrix only, separately per direction. A test changes query values and checks that the fitted state is identical. | `test_fit_uses_reference_only` |
| I | Same-person masking | In the full-gallery and oracle rankings, the same player's other profile is removed from that query's candidates. | `test_masking` |
| J | Disjoint halves | Each player-match row gets exactly one half label; the script asserts that no (profile, match) appears in both halves of any split before computing features. | `test_split_labels_disjoint`, run-time assertion |

## 2. Clarifications where the protocol was ambiguous or silent

1. **Failure bound (section L).** "Supported" says *one-sided* 95% lower bound; "failure" says "the
   95% upper bound". Section K.2 defines intervals as two-sided percentile 95%. **Literal reading
   used: the 97.5th percentile** (upper end of the two-sided interval). This is the more conservative
   reading for declaring failure. The 95th percentile is also reported.
2. **"Reference halves of the gallery profiles" for G1 (section C.1).** The within-team gallery has
   11–19 profiles, too few to fit a within-role rank transform. **The transform is fitted once per
   direction on the reference halves of all qualifying profiles** (the reference partition) and used
   for every gallery. No query half enters it.
3. **S16 distractors.** The transform stays fitted on the qualifying profiles' reference halves only,
   so S16 changes one element (the gallery), not two.
4. **B2 (playing time only).** Columns: the half's midpoint regulation minutes and number of matches,
   rank-scored within role on the reference, equal weights, Euclidean.
5. **B3f (team-mean features).** In each partition, every qualifying profile is replaced by the mean
   of its teammates' standardised primary vectors (teammates = other qualifying profiles with the
   same majority team in that half, leave-one-out), then ranked with the primary distance.
6. **S6.** D3, D5, D6 replace A6, A2, B4 in the same block positions.
7. **S9.** C3 and C4 are the regressors and are not residualised themselves.
8. **S11.** Shares and per-90 values on the actual basis; C3/C4 are not basis-specific; the per-half
   minimum stays on regulation minutes (the population is unchanged).
9. **S8 V2.** Role means fitted on the reference; teammates = other qualifying profiles with the same
   majority team in that half (all roles, leave-one-out), as in Phase 1.3.
10. **S12.** Stage 0 found that no profile with uncertain or unresolved eligibility meets the
    per-half rule, so S12's population equals the primary one. It is still run and reported.
11. **Median rank.** The median over profiles of the rank averaged over the two directions.
    Top-1 and top-5 are averaged over directions per profile.
12. **Label-shuffle control (J.2).** The correct match of each query is replaced by a random
    permutation of gallery profiles; the shuffled MRR's two-sided 95% cluster interval must contain
    B0's exact expected MRR. Otherwise the run stops.
13. **Configuration file (J.3).** The protocol says a configuration file is "approved at Gate 2". No
    such file existed at Gate 2; `configs/wp6_config.json` is a transcription of the approved
    protocol, written before execution. This is recorded as a procedural deviation.
14. **Technical smoke test.** Runs the full pipeline on real data with **all identity labels
    shuffled**, and writes only technical checks (dimensions, timing, memory, the shuffle control).
    It cannot reveal or tune retrieval performance.
15. **Verdict precedence (section L).** If H1 is significant but the two-sided upper bound of ν is
    below 0.10, the "failure" condition (a meaningful effect excluded) is met explicitly, while
    "inconclusive" is defined as "anything else". The failure condition therefore takes precedence;
    the H1 significance is still reported.
16. **Technical dry run.** In addition to the label-shuffled smoke test, the whole pipeline (every
    variant, baseline and split) was run once with **every feature value replaced by random noise**
    (`--dryrun`, output in `data/interim/phase2/dryrun.json`, never committed). With noise features,
    the full-gallery MRR matched random chance and within-team retrieval matched within-team chance,
    as required. It exercised the code; it carries no information about the real features.
17. **"Nearer another role" stratum (section H).** Computed as in Phase 1.3 WP4: role medians of C3
    over the conservative outfield profiles (reproduces 393 profiles). An earlier draft of the run
    script included goalkeepers in the medians; this was corrected before the real run.

## 3. Pre-execution test and resource record

- Unit tests: `tests/test_retrieval.py`, 24 synthetic tests, all passing.
- Smoke test (labels shuffled): peak committed memory 1.04 GB, 6 s; shuffle control passed.
- Noise dry run (full pipeline): peak committed memory 1.19 GB, about 2 minutes; every control
  behaved as expected.
- Memory ceiling during the real run: `FPDNA_MAX_COMMIT_MB=4000`.

## 4. After the run

One real run (`STAGE wp6 DONE`, exit 0, 117 s, peak 1.10 GB). Nothing was changed afterwards. One
issue was found while interpreting the results and is reported, not fixed: **B3f is not a pure team
baseline**, because a leave-one-out teammate mean still contains the player's own values with weight
−1/(n − 1). See the report, section 1, deviation 3.
