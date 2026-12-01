# Phase 3 (WP8-1): player-to-player similarity protocol, version 1.0 (Tier 1 FROZEN)

**Status: Tier 1 FROZEN.** Gate 4 decisions G4.1-G4.10 were **approved by Diogo Andrade on 2026-11-19**
(section N). **Tier 2 is conditional and not authorised** (no recruitment, data use or execution).
**G4.12, implementation and scientific execution of Tier 1, is NOT authorised** and needs a separate
decision. StatsBomb acquisition, the mover pilot and R5 are not authorised. No similarity distance, neighbour
list, ranking or embedding has been computed at the time of freezing. The frozen file's Git blob hash is
recorded in `docs/research_log.md` and must be checked by the WP8-2 run script.

**Fixed inputs (frozen, inherited):** the Gate 1 representation (23 primary columns in four blocks, folded
3 × 2 grid, equal 25% block weights), within-role rank standardisation, regulation basis, raw D1,
block-weighted Euclidean distance, 900-minute conservative eligibility, the WP6 qualifying rule (at least
450 lower-bound minutes in each half), the WP6 team-cluster bootstrap matrix (98 teams, B = 2,000, seed
20261121). WP6/WP7 protocols, code and results are untouched.

## Version history

| Version | Where | Summary |
|---|---|---|
| v0.1 | commit `333271b` (`docs/phase3_similarity_protocol_draft.md`) | First draft |
| v0.2 | commit `8011edf` (same path) | Review of v0.1 (its section R); season-level identical pools; G-ctx; S_5 criterion; metadata audit |
| v0.3 | not committed; reasons in [`phase3_protocol_review_v0_2.md`](phase3_protocol_review_v0_2.md) | Independent review of v0.2; change log below |
| v0.4 | commit `c0eada8` (same path) | Diogo's four corrections; change log below |
| **v1.0** | this file | Three technical clarifications (X1-X3); Gate 4 ratified; Tier 1 frozen |

**v0.2 → v0.3 (independent review):** V1 within-half lists replace cross-half lists; V2 primary gallery G-rw
(role × width), G-ctx and G-role become sensitivities; V3 one confirmatory hypothesis (H0: S_5 ≤ 1.0), Holm
removed, non-location representation an ablation; V4 v0.2 rule comparing reproducibility across
representations withdrawn; V5 comparators location, team-mean profile, exposure; V6 hub-adjusted baseline;
V7 delete-one-team jackknife; V8 verdict labels and reporting ladder; V9 fractional ties, one candidate
profile per person; V10 Tier 2 same-league triplets with proportion scores; V11 optional analyses trimmed.

**v0.3 → v0.4 (Diogo's corrections):** W1 the team-cluster bootstrap is the only registered interval;
leave-one-team-out becomes an influence diagnostic; W2 estimand and limitations written out; W3 context
dominance (ρ_Z ≥ 0.5) withdrawn, replaced by descriptive context alignment; W4 interpretation groups of
features; W5 hub-adjusted baseline withdrawn, hubness descriptive; W6 exact decision procedure, tie rule
proof; W7 Tier 2 raters use their own knowledge, familiarity screen, triplet as unit; W8 transductive
framing of season-level pools; W9 noise-ceiling simulation removed.

**v0.4 → v1.0 (technical clarifications, no design change):**
- **X1** the primary decision uses the **one-sided 95% percentile bootstrap lower bound**; the v0.4
  "bootstrap p" is renamed a **bootstrap tail proportion** and is descriptive only (G.3).
- **X2** match separation verified from metadata: halves are disjoint **within each player** and at the
  **player-match row** level, **not globally** by match ID; v0.4's sentence "the two lists share no match" is
  corrected (B.2).
- **X3** exact weighted-overlap definition written out and checked synthetically; the k²/m random-list
  benchmark is separated from real candidate popularity (B.3, F.2).

---

## A. Research question, claims and non-claims

**Primary question.** In the 2017/18 Wyscout data, are the frozen representation's top-5 nearest
neighbours among *different* players of the same broad role and width class **reproducible at a practically
meaningful level** when computed from the two halves of each player's matches?

| Rung | Question | Evidence in Phase 3 |
|---|---|---|
| A | Neighbourhood reproducibility | **C1** (the one confirmatory decision) |
| B | Individual-feature stability | Already shown (WP6, WP7, feature reliability); not retested |
| C | Contextual confounding | **Descriptive** context alignment and hubness diagnostics |
| D | Independently validated style similarity | Tier 2 only (conditional pilot) |

A and B are **not** evidence for D, and C is descriptive: alignment with a context-only representation shows
that neighbourhoods *coincide* with context neighbourhoods, not that context *causes* them.

**If C1 is supported:** top-5 neighbourhoods reproduce across the two halves beyond a pre-declared
practical minimum, within a transductive evaluation context (E.2). **Not shown:** that neighbours play alike
as experts mean it; that the result holds for other seasons, providers or a prospective setting; anything
about quality. All conclusions are **provisional and not externally validated**.

## B. Representation, lists, separation and ties

### B.1 Lists
Representation: `make_configs()["primary"]` in `scripts/run_wp6.py`. For split label h ∈ {0, 1}: build the
half-h feature matrix of all population profiles (`build_halves`), fit the within-role rank standardisation
on half h, and compute block-weighted Euclidean distances among half-h vectors only (existing
`embed(pop, cfg, ref_half=h, qry_half=h)` and `C.distances`). List N_h(i) = the k = 5 nearest candidates in
query i's pool P(i).

### B.2 Match separation (verified, metadata only) [X2]
The WP6 odd/even split (`wp6_feasibility.odd_even`) assigns each **player-match row** by the parity of that
player's own chronological match sequence. Verified on the 1,375 population profiles (37,100 player-match
rows, 1,826 matches; counts only, no features or distances):

| Level | Disjoint? | Evidence |
|---|---|---|
| Within each player: half-0 and half-1 matches | **Yes** | 0 (profile, match) pairs in both halves |
| Player-match feature inputs | **Yes** | each row has exactly one label |
| Globally by match ID | **No** | 97.0% of matches have rows in half 0 (some players) and half 1 (others) |
| Non-teammate pairs in the same G-rw pool | **Partly** | 13,643 of 169,374 pairs (8.05%) played each other in a match that is in opposite halves for the two players |

**Consequence.** For a pair (i, j), d_0(i, j) and d_1(i, j) use no common player-match row, but for about
8% of pool pairs a match in which they were opponents enters one list through i and the other through j.
Shared match context (score, possession, the opponent's actions) is therefore a source of positive
dependence between the two lists. In addition, the rank standardisation of each half is fitted on rows from
almost every match. This is a **stated limitation**; the frozen split is not changed. The gap split (D) has
the same per-player construction.

### B.3 Tie rule and weighted overlap [X3]
For query i and half h, with distances d_h(i, j), j ∈ P(i), let δ be the k-th smallest distance,
r = #{j : d_h(i, j) < δ} and t = #{j : d_h(i, j) = δ}. Then
- w_h(i, j) = 1 if d_h(i, j) < δ; w_h(i, j) = (k − r)/t if d_h(i, j) = δ; w_h(i, j) = 0 otherwise.
- Σ_j w_h(i, j) = r + t · (k − r)/t = **k** (and 0 ≤ (k − r)/t ≤ 1 because r < k ≤ r + t).
- **Weighted overlap count:** c_k(i) = Σ_{j∈P(i)} w_0(i, j) · w_1(i, j). Without ties it equals
  |N_0(i) ∩ N_1(i)|. w_h(i, j) is the probability that j enters the list under uniformly random tie-breaking,
  so c_k(i) is the expected overlap over independent random tie-breaks.

**Random-list benchmark.** If each list's weight vector is exchangeable over the m_i candidates
(its distribution unchanged by relabelling candidates) and the two lists are independent, then
E[w_h(i, j)] = k/m_i for every j, and E[c_k(i)] = Σ_j (k/m_i)² = **k²/m_i**, with or without ties.

**Synthetic verification (no real data):** weights sum to k in hand examples with ties; exact enumeration
over all permutations of tied distance patterns (m = 6, k = 2) gives E[c] = 2/3 = k²/m; Monte Carlo with heavy
ties (m = 265, k = 5, 20,000 draws) gives 0.0949 ± 0.0008 against k²/m = 0.0943.

**The benchmark is not a popularity null.** It assumes exchangeability, so it ignores real candidate
popularity. In a synthetic example where one candidate is nearest to the query in both halves and the rest is
random, E[c] = 1 + (k − 1)²/(m − 1) = 1.06 at m = 265, against k²/m = 0.094, with no query-specific
structure beyond that candidate. Hubness is therefore reported separately (H.3), and k²/m is described as the
**random-list benchmark**, not as a model of real candidate popularity.

## C. Population and exclusions

- **Queries:** the 1,375 single-team WP6 qualifying profiles (multi-team: 52, excluded and reported).
- **Candidates:** the same profiles, **one profile per person** (for the 2 persons with two profiles, the one
  with more regulation minutes; both stay queries).
- **Excluded from every pool:** the query, every profile of the same person, all teammates. Re-applied after
  any deletion or restriction. Unit test required.
- All eligible profiles are queries; none is selected by outcome.
- **Case files (illustration only):** seeded 60 queries, 20 per role (seed 20261400), plus the 10 highest and
  10 lowest c_5 queries by rule. **Player-level outputs and names stay out of Git** (local, ignored paths);
  committed outputs are aggregates with pseudonymous ids, role and league only.

## D. Splits

- **Primary:** WP6 chronological odd/even labels (per player, B.2).
- **Registered sensitivity:** WP7 early/late gap split (`gap_labels`; middle third excluded); population =
  single-team profiles with at least 300 lower-bound minutes in each part; pools rebuilt on that population
  with the same season-level classes.
- **Descriptive:** 20 random splits (WP6 seeds 20261120 + 1..20), C1 statistic only, spread reported,
  **never pooled**.

## E. Galleries and interpretation groups

### E.1 Pools

| Pool | Status | Size min / median / max | Mean random-list count, k = 5 |
|---|---|---|---|
| **G-rw: role × season width** | **Primary** | **129 / 265 / 287** | **0.11** |
| G-ctx: role × width × minutes tertile | Registered sensitivity (exposure controlled) | 39 / 87 / 105 | 0.34 |
| G-role: role only | Registered sensitivity (no feature-based selection) | 262 / 526 / 572 | 0.06 |

Role = coarse role (DF, MD, FW). Width = season `C4__regulation` against the role median over the 1,492
conservative profiles (`run_wp7.season_width`). Minutes tertile = season mid-point regulation minutes within
role over the 1,375. Each query has **the same pool in both lists**.

### E.2 Transductive evaluation context
Pools are fixed from **full-season** metadata: role, season width (C4 from both halves, a representation
column) and, for G-ctx, season minutes. They decide who may be compared, never a distance, and are identical
for both lists. This is a **transductive evaluation context**, **not** a prospective deployment scenario.
7.5% of players change width class between halves; G-role is the check that width selection does not drive
the result.

### E.3 Interpretation groups of the 23 columns (explanation only; the representation is unchanged)

| Group | Columns | Basis |
|---|---|---|
| **Deployment** | C1f grid (6 cells), C3 depth, C4 lateral offset, C5 side | Where the player acts; the grid and C3 also reflect team territory |
| **Team-context-sensitive** | A1, A5, B8, D1, D2 | Team ICC 0.32-0.44 for A1, A5, B8, D1 (`reports/phase1_3_decision_memo.md`); D2 depends on opponent possession |
| **Mainly style** | A2, A3, B1, B2, B6 | Choices on the ball, normalised by the player's own actions |
| **Mixed** | A6, B3, B4, B7 | Also reflect deployment (B4, B7), team directness (B3) or physique (A6) |

## F. Definitions and estimand

**F.1 Overlap.** c_k(i) as in B.3; O_k(i) = c_k(i)/k.

**F.2 Random-list benchmark.** E0_i = k²/m_i, m_i = |P(i)| (B.3). It is a mathematical reference for
exchangeable independent lists, not a model of candidate popularity.

**F.3 Excess.** e_k(i) = c_k(i) − k²/m_i; **S_k = (1/n) Σ_i e_k(i)**. Also reported: λ_k =
(Ō − Ē0)/(1 − Ē0); shares of queries with c_5 ≥ 1 and ≥ 2 against their hypergeometric values.

**F.4 Primary estimand.** **S_5** for the frozen representation, G-rw pools, within-half lists on the
odd/even split, averaged over the n = 1,375 queries; conditional on (i) the realised candidate population and
its half-level measurements, (ii) the season-level pool classes, (iii) the odd/even split. The bootstrap
treats query **teams** as the sampling unit, evaluated against this fixed candidate set.

## G. Confirmatory decision

**G.1 Question and threshold.** Does S_5 exceed **1.0**, the pre-registered minimum practically meaningful
excess (on average at least one more of five neighbours recurs than the random-list benchmark gives; mean
overlap about 0.22 in G-rw)? Fixed now; not calibrated on any result. One decision, no multiplicity
adjustment, one-sided 95% level. Formally: H0: S_5 ≤ 1.0 against H1: S_5 > 1.0, decided by the bootstrap
confidence bound in G.3 (no separately calibrated p-value is claimed).

**G.2 Bootstrap.** e_5(i) is computed once per query on fixed pools and lists. For each of the B = 2,000
rows of the WP6 team-count matrix K, S*_b = Σ_c K_bc E_c / Σ_c K_bc n_c, where E_c and n_c are the sum of
e_5 and the number of queries in team c (`ClusterBootstrap.means`). Pools and lists are **not** rebuilt.
Percentiles use `numpy.percentile` with its default linear interpolation (as `summarise`).

**G.3 Decision rule [X1] (mutually exclusive, exhaustive).** Let L = 5th percentile and U = 97.5th
percentile of S*.
- **Supported:** **L > 1.0** (the one-sided 95% percentile bootstrap lower bound exceeds the threshold).
- **Below the practical threshold:** **U < 1.0** (WP6 convention for failure bounds, notes 2.1).
- **Inconclusive:** otherwise.
- Consistency: L ≤ U always, so L > 1.0 and U < 1.0 cannot both hold; the third case covers the rest.
- **Chance check (descriptive):** if the result is below the threshold or inconclusive, it is described as
  **"above the random-list benchmark but below the practical threshold"** when the 5th percentile of S* is
  > 0, and **"not distinguishable from the random-list benchmark"** otherwise.
- **Bootstrap tail proportions** #{S*_b ≤ 1.0}/B and #{S*_b ≤ 0}/B are reported, labelled as such; they
  are **not** presented as calibrated p-values.
- **Reported intervals:** percentile 90% (5th, 95th) and 95% (2.5th, 97.5th).
- **Reporting ladder** (point estimate, with interval; wording only): < 0.5 negligible; 0.5-1.0 weak;
  1.0-2.0 moderate; ≥ 2.0 strong.

**G.4 Inference limitations (stated in the report).**
- The percentile bootstrap over query teams covers variability from which teams' players are queries,
  including dependence among teammates' queries.
- It does **not** cover: candidate-side dependence (each candidate enters up to about 290 lists); the
  shared-match dependence of B.2; split variability; season, league-sampling and provider variability. The
  interval is therefore **probably too narrow**, to an unknown degree, and its coverage is not calibrated.
- Five leagues are too few to cluster on. No new method is introduced to correct these; the
  leave-one-team-out diagnostic (H.2) and the random splits show sensitivity.

## H. Registered sensitivities and descriptive diagnostics

**H.1 Registered sensitivities and ablation** (same statistic and decision rule, reported beside C1; none
can replace it): G-ctx; G-role; gap split; **X3 non-location ablation** (WP6 X3 configuration). Secondary
descriptive: k = 10.

**H.2 Leave-one-team-out influence (descriptive).** (a) Query-side: S_5 without team t's queries, nothing
rebuilt. (b) Full deletion: team t removed from queries and from every pool, lists re-taken from the
precomputed distance matrices, m_i and E0_i recomputed, exclusions re-applied. Reported: the 98 values, range,
largest change and the team; for (b) the jackknife standard error and its ratio to the bootstrap standard
error, with the sentence "the bootstrap interval is probably too narrow because of candidate-side
dependence" if the ratio exceeds 1.25. **Never changes the decision.**

**H.3 Hubness (descriptive).** No popularity-preserving null is used: an exact randomisation would need
query × candidate 0/1 matrices with fixed row sums (k), fixed column sums and structural zeros (pools,
self, same person, teammates); swap samplers are not guaranteed to reach all such matrices, their mixing is
unvalidated, and fractional ties break integrality. Per half h: k-occurrence N_h(j) = Σ_i w_h(i, j);
opportunity O(j) = number of pools containing j; rate N_h(j)/O(j) against its uniform value; quantiles,
maximum, skewness; share of list slots held by the top 5% of candidates (flag at 25%); number never listed;
Spearman correlation of N_0 and N_1; share of Σ_i c_5(i) contributed by the top 5% by N_0 + N_1; a
hub-removed rerun (those candidates removed from all pools, lists rebuilt, S_5 with its own k²/m;
descriptive only, since hubs are defined from the lists).

**H.4 Context alignment (descriptive).** Same pools, halves and tie rule: **Z_loc** (WP6 X2, deployment),
**Z_team** (WP7 `team_only_vectors`, team's qualifying single-team profiles in that half, self included;
same-team candidates tie), **Z_exp** (half-level `minutes_lo` and `matches`, rank-standardised within role).
Reported with bootstrap 95% intervals: AG_Z = mean_i [ ½(c(N_0^full, N_1^Z) + c(N_1^full, N_0^Z)) − k²/m_i ]
(opposite halves; benchmark 0); S_5^Z (Z's own reproducibility); ρ_Z = AG_Z / S_5 (ratio of means,
resampled jointly), reported only if the 5th percentile of S_5 is > 0. Language: **alignment**, never
"explained by" or "dominated by"; no threshold, no verdict.

**H.5 Composition (descriptive).** Same-league share of list members against the pool base rate, by league;
minutes-tertile concordance against the pool base rate; S_5 by role and by league.

**H.6 Explanation.** Exact block decomposition d²(i, j) = Σ_b w_b Σ_{c∈b} (z_ic − z_jc)² (unit test), also
summed by the E.3 groups; for case-file neighbours the columns with the smallest and largest differences
against random pool pairs; rank in both halves and across 20 random splits. **Display rule:** never a single
similarity score; always rank range, stability, exposure and the scope line (one season, one provider, style
not quality, PROVISIONAL: internal reproducibility only).

## I. Tier 2: blinded expert triplet pilot (conditional; NOT authorised)

Design approved in principle only if and when G4.11 is decided; recruitment, data use and execution are
**not authorised**. Conditions: C1 **supported**; at least 3 raters who know the chosen league(s) in 2017/18;
an approved consent and data-handling procedure. Tier 1 does not wait for Tier 2.

- **Independent evidence:** raters judge from their own football knowledge (matches watched, footage they
  can lawfully access themselves). The study provides only name, club, season and coarse role, and **no
  Wyscout-derived statistic, heat map, feature value or model output**; no video or images. Raters record
  their evidence source per judgement.
- **Familiarity screen** (before any item is generated, no model output shown): familiarity 0-3 for every
  qualifying player of the chosen league(s); items use only players rated at least 2 by at least 3 raters
  (selects better-known players; stated).
- **Leagues:** one or two the panel knows best, declared before item generation; triplets within one league.
- **Items (crossed design, about 114 judgements):** 60 median-foil (primary) and 30 near-foil (secondary)
  triplets with distinct queries; X = highest-ranked candidate present in both halves' top-5 in the
  role × width × league pool; foil from the same pool, different team, matched to X on team-strength tertile
  (points per match) and minutes tertile; median foils at distance-rank percentiles 40-60, near foils at ranks
  11-20; each X and F used once; order and side randomised. Plus 12 decoys, 6 catch, 6 repeats (repeats only
  for intra-rater consistency, excluded from primary statistics).
- **Task:** "Which of the two plays more like the query player in 2017/18? Judge style, not ability." X, F or
  cannot judge; sub-position recorded.
- **Unit and inference:** the **triplet**; ratings of one triplet by different raters are not independent.
  y_t = share of judging raters choosing X (1-1 gives 0.5); at least 2 judging raters. Estimand: mean y_t,
  conditional on the panel; percentile bootstrap over triplets; leave-one-rater-out estimates. Sensitivities:
  cannot-judge as 0.5; sub-position-matched triplets; by familiarity.
- **Agreement:** Krippendorff's α (nominal, bootstrap over triplets) and raw pairwise agreement. **α ≥ 0.40
  is a project convention for a pilot, not a validated standard** (Krippendorff suggests 0.667 for tentative
  conclusions).
- **Categories (5th / 97.5th percentiles):** encouraging: lower bound > 0.60 and α ≥ 0.40; weak positive:
  lower bound > 0.50, not encouraging; negative: upper bound < 0.55; inconclusive otherwise;
  "rater-dependent" if dropping one rater moves the estimate to 0.50 or below.
- **Power (arithmetic, binary approximation):** n = 60, probability the lower bound exceeds 0.60 for a true
  share of 0.65 / 0.70 / 0.75 / 0.80: 0.17 / 0.45 / 0.78 / 0.96.
- **Licensing:** CC BY 4.0 Wyscout identities with citation; no StatsBomb material; ratings pseudonymised
  outside Git; aggregates only committed.

## J. Stop, failure and inconclusive conditions

| Condition | Result |
|---|---|
| Any synthetic test or the shuffled-label dry run fails (S_5 not near 0) | **Stop**; fix before any real run |
| Protocol blob or config hash mismatch; missing feature value; pool < 20; < 100 queries in a role; memory above ceiling; no recorded authorisation (G4.12) | **Stop** |
| C1 below the threshold or inconclusive | Reported with the chance check; no display of neighbour lists; Tier 2 not run |
| C1 supported | Reported with all H diagnostics; "reproducible neighbourhood structure (provisional)" |

## K. Language

| Evidence | Name used | Never called |
|---|---|---|
| C1 supported | "reproducible neighbourhood structure (provisional, not externally validated)", with alignment and hubness | "validated similarity", unqualified "plays like" |
| C1 supported + Tier 2 encouraging | "partly supported by a small blinded expert pilot" | "generally valid", "scouting-ready" |
| Otherwise | "unvalidated" | any similarity claim |

A StatsBomb study (2015/16, redesigned common-subset representation; `docs/wp8_0_feasibility_memo.md`) is a
separate cross-provider study, **not** a validation of the frozen Wyscout representation, not a
prerequisite, and not authorised.

## L. Implementation scope (WP8-2; requires G4.12)

**Code:** `src/fpdna/retrieval/similarity.py` (pools, tie-weighted top-k, overlap, excess, comparators,
alignment, hubness, leave-one-team-out, block decomposition) and `scripts/run_wp8.py`. Reused unchanged:
`Ctx`, `build_halves`, `odd_even`, `random_split`, `gap_labels`, `Population`, `embed`, `make_configs`
(primary, X2, X3), `C.distances`, `season_width`, `team_only_vectors`, `ClusterBootstrap`, `summarise`, the
protocol-hash guard and the memory logger. `configs/wp8_config.json` transcribes this protocol, records its
blob hash, and has `execution_authorised: false` until G4.12.

**Synthetic tests:** planted neighbourhoods recovered; uniform random lists give S_5 ≈ 0; tie weights sum to
k and preserve E[c] = k²/m; exclusions hold after deletion; pools identical in both lists; bootstrap matches a
hand-computed toy; decision rule on constructed bootstrap vectors (supported / below / inconclusive);
block shares sum to the distance; shuffled labels give S_5 ≈ 0; seed reproducibility.

**Order:** tests → shuffled-label dry run → one authorised execution. Player-level outputs to ignored local
paths; committed results are aggregates only. Estimate a few minutes and about 1-1.2 GB peak.

## M. Known limitations

One season, one provider; features selected on these players; transductive season-level pools using C4 from
both halves; coarse role and model-derived width; halves disjoint per player but not globally by match
(B.2); the bootstrap ignores candidate-side and shared-match dependence and split variability, and its
coverage is uncalibrated; no hub null; alignment is not causation; no ground truth; Tier 2 relies on memory,
names and better-known players, conditional on a small panel.

## N. Gate 4 decision register

| # | Decision | Category | Status |
|---|---|---|---|
| G4.1 | Population 1,375 single-team profiles; one candidate profile per person; self, same-person and teammate exclusion | Tier 1 design | **Approved 2026-11-19** |
| G4.2 | Frozen Gate 1 representation; primary pool G-rw; transductive framing (E.2) | Tier 1 design | **Approved 2026-11-19** |
| G4.3 | Two within-half top-5 neighbourhoods; weighted overlap c_5; S_5; random-list benchmark k²/m; fractional ties | Tier 1 design | **Approved 2026-11-19** |
| G4.4 | Practical threshold S_5 > 1.0; decision by one-sided 95% bootstrap lower bound (G.3); chance check; ladder | Tier 1 design | **Approved 2026-11-19** |
| G4.5 | One primary confirmatory decision (C1) | Tier 1 design | **Approved 2026-11-19** |
| G4.6 | Team-cluster bootstrap with fixed galleries; candidate-side and shared-match dependence stated (G.4) | Tier 1 design | **Approved 2026-11-19** |
| G4.7 | Registered sensitivities G-ctx, G-role, gap split; X3 non-location ablation | Registered sensitivities | **Approved 2026-11-19** |
| G4.8 | Descriptive diagnostics: leave-one-team-out, hubness, context alignment (no causal claims), composition, k = 10, random splits, explanation | Descriptive | **Approved 2026-11-19** |
| G4.9 | Case files (seeded 60 + extremes); player-level outputs and names out of Git | Tier 1 design | **Approved 2026-11-19** |
| G4.10 | Provisional, not externally validated, language rules (K) | Tier 1 design | **Approved 2026-11-19** |
| G4.11 | Tier 2 pilot (section I) | Conditional; needs a panel and consent | **Not authorised** (recruitment, data use, execution) |
| G4.12 | Implementation and one scientific execution of Tier 1 | Separate authorisation | **Not authorised** |
| G4.13 | StatsBomb registration, permission, separate protocol | Diogo's action | **Not authorised / not started** |
| G4.14 | Mover pilot and R5 | Optional side tracks | **Not authorised** |

## Appendix: metadata audit summary (counts only; no distances)

Source: `reports/phase3_gallery_audit/gallery_audit.json` (deterministic). Population 1,375; 2 same-person
pairs; self and teammates excluded; season-level pools symmetric. G-rw 129-287 (median 265); G-ctx 39-105
(median 87); G-role 262-572. Class changes between halves: width 7.5%, tertile 18.8%. Hypergeometric
arithmetic (k = 5): m = 265: random-list count 0.094, P(≥ 1) 0.092, P(≥ 2) 0.003; m = 87: 0.287, 0.262, 0.025.
Match separation (B.2): 37,100 player-match rows, 0 in both halves of a player; 97.0% of 1,826 matches in both
global halves; 8.05% of non-teammate G-rw pool pairs met in opposite halves.
