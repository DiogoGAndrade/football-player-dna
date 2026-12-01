# WP9: exploratory reliability diagnostics for player-to-player neighbourhoods (v0.2, APPROVED)

**Status: v0.2 APPROVED by Diogo Andrade in chat: design items W9.1-W9.7 on 2026-11-20, and the section 9 usability floor (X = 20%) on 2026-11-22. W9.8 is split: implementation and synthetic technical testing are authorised (to be done in a new session); the real WP9 exploratory run is NOT authorised. Not implemented, not executed.** Written 2026-11-20 after WP8 Tier 1 closed
(PR #17, merge `7bf1ccc`). **Exploratory and hypothesis-generating.** The Wyscout 2017/18 data, the WP7 R2
results and the WP8 results have all informed this question, so nothing here is confirmatory, and nothing
here can change or rescue the WP8 verdict (C1 **INCONCLUSIVE**, S5 = 0.988, threshold S5 > 1.0). The frozen
WP6/WP7/WP8 protocols, representation, thresholds and results are not modified. G4.11 (Tier 2) stays
unauthorised. No external data.

**v0.2 (self-review, same day, before approval):**
- E2 per-player imbalance was confounded with match sharing. Added E1*, a within-player permutation of
  E2's labels.
- The sequential E0→E3 decomposition is replaced by separate paired contrasts. E2 does not remove
  pairs who met in both parts.
- The time contrast is now E1 − E3 (WP7-like), with match sharing reported as metadata exposure.
- The section 9 rule was partly predictable from WP8 (k = 10 mean c 2.98 on odd/even). It is reworded and
  its threshold left to Diogo.
- Added that part-level stability understates full-season list stability.
- Added a no-selection reporting rule.

## 1. Question

**Primary (Q1).** Why does neighbourhood reproducibility fall from S5 0.988 (odd/even) to 0.513 (early/late gap
split)? How much of the drop goes with **(A) fewer minutes per part**, **(C) removing shared-match dependence**
and **(B) temporal separation** once the population, pools and exposure are harmonised?

**Secondary (Q2).** Why are defender neighbourhoods less reproducible (DF 0.69 against MD 1.18, FW 1.25)?
Descriptive checks only. No new representation.

**Practical (Q3).** Could the existing model support a provisional, explained, uncertainty-flagged
*shortlist* rather than an exact top-5?

**Prior evidence (already seen, so not a test):** in WP7 R2 identity retrieval, the exposure step and the
temporal-separation step cost comparable amounts (Δ1: about −0.065 and −0.059). WP8's gap split is **not**
like-for-like with C1. It uses a different exposure floor (≥300 per third against ≥450 per half), less
total exposure (middle third removed), a different population (1,350 against 1,375) and rebuilt pools.

## 2. Population, pools and fixed elements

- Representation: the frozen WP8 primary configuration (23 columns, block weights, role standardisation),
  `G_rw` pools, k = 5, the WP8 tie rule and the random-list benchmark. Season width class as in WP8.
- **Harmonised population H:** single-team profiles with **≥300 lower-bound regulation minutes in every
  part of every arm (E0, E1, E1\*, E2, E3; section 3)**. Eligibility depends on the seeded E2 assignment. One population, **one pool mask built once on H and used in
  every arm**. Report n by role and the overlap with the WP8 C1 and gap populations.
- Team-cluster bootstrap: the WP6 count matrix (B = 2,000), **paired**. One resample is applied to every
  arm, so contrasts are per-query paired differences. Full-deletion leave-one-team-out jackknife SE for each
  contrast (WP8 showed the bootstrap is about 1.8 times too narrow).

## 3. Arms for Q1 (all on H, same pools)

| Arm | Parts | Rows used | Role |
|---|---|---|---|
| **E0** | odd/even by date, per player | all matches | Anchor to WP8 C1 (not identical: population H) |
| **E1** | early+late-third rows, alternated by date per player (`wp7.matched_control_labels`) | same rows as E3 | Interleaved, exposure matched to E3 |
| **E2** | early+late-third rows, each **match** assigned globally to one part (seeded random by `match_id`) | same rows as E3 | Interleaved; removes the WP8 B.2 crossing (one match entering the two parts through different players) |
| **E1\*** | E2's labels permuted **within each player** (seeded) | same rows as E3 | Same per-player part sizes as E2, but per-player rather than global; control for E2's imbalance |
| **E3** | early third against late third (`wp7.gap_labels`) | early+late thirds | Temporally separated (the WP8 gap design) |

Reported for every arm:
- per-part minutes and match counts, plus the per-player imbalance (smaller part's share);
- the **home share per part**, since date-alternated splits (E0, E1) may track home/away alternation;
- **metadata-only match-sharing exposure**: the share of non-teammate pool pairs with (a) a match crossing
  parts (B.2) and (b) meetings inside both parts.

E2 removes (a) but not (b). Under a double round robin, (b) can persist in every arm, including E3. The
direction of either effect on reproducibility is not established. Because the pools are identical, the
random-list benchmark is identical across arms, so the S5 values are directly comparable. That was not true
of WP8's C1 against its gap split.

**Exposure curve (A, cleanest exposure handle).** Use `validation.disjoint_minute_samples`: two disjoint
random match sets of exactly 300, 450 and 600 minutes per part, 5 seeded repeats per target. The fixed
sub-population is the H profiles with ≥1,200 minutes in total, so all targets are feasible. The pools are
fixed on that sub-population. Report S5 against minutes, overall and by role. The repeats are summarised as
mean and range, and never pooled as independent observations.

## 4. Contrasts (exact list; descriptive, with paired 95% intervals and jackknife SE)

| Label | Contrast | Reading | What stays confounded |
|---|---|---|---|
| Δ_exp | E0 − E1 | Less exposure per part, middle third removed (both interleaved, date-alternated) | Which matches remain; middle-season matches dropped |
| Δ_time | E1 − E3 | Temporal separation at identical rows (WP7 ADD-1 design) | **Player change, coach/role change, opponent schedule, season phase, form, injuries; also any difference in match-sharing exposure (reported)** |
| Δ_match | E1\* − E2 | Global against per-player assignment at identical per-player part sizes: an informative design contrast targeting the B.2 crossing | **Not a causally identified effect of shared-match dependence:** the two assignment procedures may differ in other properties (match mix, home share, temporal spread); meetings in both parts are not removed; direction unknown |
| Total | E0 − E3 | Harmonised version of WP8's 0.988 → 0.513 | — |
| Curve | S5(600) − S5(300) | Exposure dose-response at fixed population, random match samples | Random samples are not date-ordered; curve population (≥1,200 min) differs from H |

These are separate paired contrasts, not an additive decomposition. "Associated with", never "caused by".
Δ_time is a **temporal-separation contrast**, as in WP7, not a drift estimate: it cannot separate player
change from changes in team context, opposition, playing time or season phase. The E1 − E1\* difference is
reported only as a check of date alternation against random assignment.

**Reporting rule:** every arm, contrast, role and table in this protocol is reported, whatever its
direction. No subset, role or k is singled out after seeing results. No p-values.

## 5. Defender diagnostics (Q2; descriptive, no outcome-driven feature changes)

- **D1 Feature reliability by role:** for each of the 23 columns, the Spearman correlation between parts
  within role (DF, MD, FW), under E1 and E3. Reuse `validation.within_strata` per role.
- **D2 Block contributions by role:** S5 under E1 and E3 with each of the 4 blocks left out (weights
  renormalised, built with the WP6 `make_configs` pattern), reported as the change from the full model by
  role.
- **D3 Exposure:** per-role exposure curve (section 3), per-part minutes and on-ball action counts by role.
- **D4 Team and deployment dependence:** by role, the Z_team and Z_loc alignment (WP8 `alignment_values`),
  the width-class change rate between parts, and S5 by role × width cell (central against wide defenders).

These can motivate a *future, separately preregistered* representation question, never a WP9 change.

## 6. Practical usefulness (Q3; aggregates committed, examples private)

- k ∈ {5, 10, 20} under E0, E1 and E3: mean shared neighbours, share with ≥1 and ≥3 shared, and λ, overall
  and by role.
- **Consensus shortlist:** candidates in the top-10 in both parts. Report the distribution of shortlist size
  per query and the share of queries with ≥3 consensus candidates, under E1 and E3.
- **Flags:** a per-query stability band (c10 under E3) and the exposure band. Block-level explanation via the
  existing `decompose`.
- **Caveat:** a real shortlist would use all of a player's matches. Part-level overlap measures the stability
  of lists built from about a third to a half of the season, so it **understates** full-season stability. The
  exposure curve indicates by how much, without extrapolating beyond 600 minutes.
- Player-level lists and any examples stay in ignored `data/interim/wp9/`. No team labels, even
  pseudonymous, in committed outputs. Famous-player or intuitive
  examples are **not** evidence.

## 7. Stop conditions and interpretation guidance (fixed before running)

**Stop** if:
- the noise dry run gives any S5 or contrast outside ±0.05 of 0;
- H has fewer than 1,000 profiles or fewer than 100 per role;
- any pool has fewer than 20 candidates;
- the E2 per-part home share leaves [0.4, 0.6] on average;
- the protocol blob or config hash mismatches;
- no recorded authorisation exists.

Guidance (descriptive, not verdicts; |Δ| < 0.10 is treated as small):
- **Exposure-limited:** a steep curve with small Δ_time. More minutes or wider windows are the lever, and
  human evaluation should focus on high-exposure players.
- **Time-local:** Δ_time stays large at matched exposure. Similarity must be time-stamped (same period), and
  multi-season data becomes the priority.
- **Shared-match inflation:** a large Δ_match means every odd/even estimate (WP6-WP8) is optimistic. Record
  this as a limitation; it changes no verdict.

## 8. Implementation (only after approval)

- **Reuse:** `run_wp8.Scenario` (pools, embeddings, distances), `run_wp6.build_halves`, `qualifying`,
  `make_configs`, `wp7.gap_labels`, `matched_control_labels`, `validation.disjoint_minute_samples`,
  `within_strata`, `similarity.reproducibility`, `overlap_descriptives`, `alignment_values`,
  `loto_full_deletion`, `jackknife_se`, `decompose`, `inference.ClusterBootstrap`, the blob and
  authorisation guard pattern, and the `--check` / `--dryrun` / `--execute` modes.
- **New:** `scripts/run_wp9.py` (about 300 lines). Small functions:
  - global random match labels and the within-player permutation for E1\* (about 20 lines);
  - metadata match-sharing exposure per arm (about 25);
  - harmonised population (about 20);
  - paired contrast bootstrap (about 15);
  - per-role reliability (about 20);
  - block-drop configs (about 15).
  - Also `configs/wp9_config.json` with `execution_authorised: false`.
- **Tests:** about 12 new synthetic tests:
  - E2 match-disjointness;
  - E1/E3 identical rows;
  - harmonised eligibility;
  - paired bootstrap toy;
  - block-drop weights;
  - noise dry run near 0.
- **Cost:** about 30 embeddings or distance pairs of 1.3k × 1.3k plus 15 sample builds. Estimated under
  15 min and under 2 GB, against WP8's 43 s and 1.33 GB peak.
- **Outputs:**
  - `reports/wp9/wp9_results.json` (aggregates);
  - `reports/wp9/wp9_exploratory.md`;
  - tables: arms × role; contrasts; curve × role; D1 23 × 3 × 2; D2 4 × 3 × 2; k-usability; shortlist sizes.

## 9. Decision point after WP9 (approved)

The decision combines the **pattern** with the **usability floor** below:
- **Exposure-dominated** (steep curve, small Δ_time): draft a human-evaluation feasibility protocol restricted
  to high-exposure players, using full-season consensus shortlists.
- **Time-dominated** (Δ_time large at matched rows): any evaluation must compare players within the same
  period; multi-season data comes before human evaluation.
- **Neither** (flat curve, small Δ_time, low E1): the representation's discriminating power is the limit;
  stop optimising internal metrics and decide between a new representation question and a different data
  source.
- **Usability floor (set by Diogo, 2026-11-22): X = 20%.** Under the temporally separated gap split (E3),
  at k = 10, a broad role meets the floor if **at least 20% of its eligible queries** have weighted overlap
  c10 ≥ 3 between the two independently constructed lists (registered WP8 weighted-overlap tie convention,
  so c10 can be fractional). Report the numerator and denominator (eligible queries in H) for DF, MD and FW.
- **Operational trigger:** at least **two of the three** broad roles meet the floor. Only then is a separate
  expert-evaluation feasibility pilot *considered*.
- **Status of the floor:** an exploratory practical-usability convention. It is **not** a confirmatory
  statistical threshold, **not** an independent validation result, and **not** a condition for declaring
  WP9 scientifically successful. No interval is required to meet it; the point share is reported with its
  team-bootstrap interval for information.
- **If the floor is not met,** every registered diagnostic (sections 3-6) is still reported and interpreted.
- **Selection bias:** if a pilot is later designed, choosing only stable queries or stable roles would bias
  any model-expert agreement upward. That pilot must sample or stratify queries explicitly and acknowledge it.
- WP8's odd/even k = 10 mean was 2.98 of 10 (context only); the WP8 verdict is not reinterpreted.

This is a planning rule, not a claim about style.

## 10. Later, separate studies (not authorised; outlines only)

- **Human-evaluation feasibility pilot** (own protocol, consent, data handling and gate; G4.11's condition
  was not met):
  - 3-5 raters who know a 2017/18 league.
  - About 30 blinded triplets per rater: query A, a consensus neighbour B, and an exposure-matched,
    same-role, same-width non-neighbour C.
  - The judgement is "which plays more like A", from the raters' own football knowledge or short match
    video. Raters never see features or model scores.
  - Outcomes: recruitment and time feasibility, **inter-rater agreement first**, then model agreement
    against 50%.
  - Known biases: familiarity, club prestige, name cues, and selection bias if only stable queries are used.
  - Requires its own protocol and authorisation, whatever the section 9 trigger shows.
- **Cross-provider (StatsBomb 2015/16):** a methodological **replication** with a redesigned
  common-subset representation. It is **not** validation of the frozen Wyscout representation, and not
  validation of style similarity. Licence and coverage need checking first (`docs/wp8_0_feasibility_memo.md`).

## 11. Proposed gate items

| Item | Decision | Status |
|---|---|---|
| W9.1 | WP9 is exploratory; no verdicts; WP8 unchanged | Approved 2026-11-20 |
| W9.2 | Harmonised population H and single pool mask | Approved 2026-11-20 |
| W9.3 | Arms E0, E1, E1\*, E2, E3 and the exposure curve (300/450/600, 5 repeats) | Approved 2026-11-20 |
| W9.4 | Contrast list (section 4) and paired bootstrap + jackknife | Approved 2026-11-20 |
| W9.5 | Defender diagnostics D1-D4 only | Approved 2026-11-20 |
| W9.6 | Usability outputs and privacy rule | Approved 2026-11-20 |
| W9.7 | Stop conditions and the section 9 decision rule | Approved 2026-11-20; floor X = 20% (two of three roles) approved 2026-11-22 |
| W9.8a | Implementation and synthetic technical testing (new session) | **Authorised 2026-11-22** |
| W9.8b | Real WP9 exploratory run | **Not authorised** |
