# Phase 2 protocol: split-half identity retrieval (WP6)

**Status:** **revision 2, approved by Diogo at Gate 2 on 2026-11-15 (decisions G1–G7 below).
Execution is NOT yet authorised (G8): nothing in it has been run.** No distance, retrieval score,
similarity, nearest neighbour, clustering, embedding or ranking has been computed. From this point
the protocol is frozen; any change is a documented deviation (research log), never a silent edit.
**Written:** revision 1 on 2026-11-13 (commit `cd5bf81`, PR #9); revision 2 on 2026-11-15 after the
Gate 2 methodological review. Both were written **before any identity-retrieval or player-similarity
result was observed.**
**Binding inputs:** Gate 1 decisions D1–D8 (`reports/phase1_3_decision_memo.md`), ratified
2026-11-13. This protocol applies them; it does not reopen them.
**Values marked "Gate 2"** are new proposals in this document. They become binding only when Gate 2
approves this protocol.
**Stage 0 evidence:** [`reports/phase2_feasibility.md`](../reports/phase2_feasibility.md), produced
by `scripts/wp6_feasibility.py`: counts, minutes, missingness and feature variances only.

### Changes in revision 2 (against `cd5bf81`)

| # | Section | Change | Reason |
|---|---|---|---|
| R1 | B.6 (new) | Retrieval target defined as the **profile**; the same person's other profile is **masked** from that query's candidates | Two players have two qualifying profiles; revision 1 would have scored them as unrelated negatives |
| R2 | B.3 | Per-half rule is **≥ 450 lower-bound minutes only**; the ≥ 4-match rule is dropped | The match rule never binds (smallest half has ≥ 5 matches) |
| R3 | B.3, J.5 | The fixed **1,200 stop rule is removed**. Replaced by a representativeness check and a distinction between *infeasible* and *underpowered* | 1,200 had no power justification; Stage 0 shows 1,427 qualify and every league × role cell keeps ≥ 90.8% |
| R4 | B.5 | Random splits: per-repeat populations, plus the fixed set qualifying in all 20 repeats | Populations differ between repeats (1,409–1,425; 1,296 in all) |
| R5 | C, E.3 | **Median imputation removed.** No primary feature is missing in any half. The specification's shrinkage stays the specified method and is not triggered. | Stage 0: 0 missing cells, smallest denominators 60 and 191 |
| R6 | C.2 (new) | Rules for ties, zero variance and values outside the reference range | Review request; A3, B4 have 7.6–10.7% exact zeros |
| R7 | D.3 | S17 (D_min = 30) removed | Vacuous: no denominator below 30 in any primary half |
| R8 | E.1 | Block weighting verified numerically | Review request |
| R9 | A.2, F, G, K, L | **Hypotheses restructured.** The primary test is now **within-team** against a **team-and-role-informed** null. The team oracle becomes a required **diagnostic**, not a pass/fail gate. New oracle B5 (team + role). | Beating the team oracle can be achieved by team identification plus position, without player-specific signal (section F.3) |
| R10 | F | Exact ranking algorithm, tie rule, gallery and handling of team changes for every baseline | Review request |
| R11 | K | Estimand, unit of independence (**team clusters**), paired comparison, direction averaging, fixed-sequence + Holm family, bootstrap construction | Review request; teammates share matches, so queries are not independent |
| R12 | L | Acceptance criteria rewritten with a minimum meaningful effect and an explicit underpowered category; the "twice chance" bar removed | The earlier bars were not justified |
| R13 | M (new) | Recommendations for T03, T08, T20, T21 | Review request |

---

## A. Hypotheses, and what identity retrieval can and cannot show

### A.1 The test

Each eligible profile's matches are split into two disjoint halves. For one half of every profile
(the **reference half**) a gallery is formed. Each profile's other half is a **query**. Candidates
are ranked by distance in the frozen representation, and the test asks where the query's own
reference half lands.

### A.2 Hypotheses

Notation (section K): *s_q* is profile *q*'s reciprocal rank averaged over the two split directions;
*b_q* is the expected reciprocal rank of the relevant null baseline for the same query.

| # | Hypothesis | Gallery | Null baseline | Role |
|---|---|---|---|---|
| **H1** | Among the player's own teammates, the representation ranks the player's own profile higher than a ranking that knows the team **and** the coarse role. | G1 teammates-only (single-team profiles) | W0 role-informed within-team random | **Primary, confirmatory** |
| H2 | In the full gallery, the representation ranks the player's own profile higher than a ranking that knows the coarse role. | Full | B1 role-matched random | Confirmatory secondary (gated, Holm) |
| H3 | H1 still holds with A1, A5, B8 and D1 removed (X1). | G1 | W0 | Confirmatory secondary (gated, Holm) |
| D-T | How far team identity, league and playing time go on their own in the full gallery | Full | B2, B3, B3f, B4, B5 | **Required diagnostics**, no pass/fail |

H1 tests **individual internal consistency net of team context and coarse position**: shared team
style, shared matches and coarse role cannot help, because every candidate shares the team and the
null already uses the role. Cross-role candidates stay in the gallery.

### A.3 Five claims that must be kept apart

| Claim | Does WP6 test it? |
|---|---|
| **1. Individual internal consistency:** the representation recognises the same player from disjoint matches of one season. | **Yes**: H1, H2, H3 |
| **2. Team and positional confounding:** how much of that recognition is team identity or coarse position. | **Yes**: H1's null, the D-T diagnostics, X1, G1r, section H |
| **3. Generalisation to unseen players or seasons.** | **No.** The features were chosen on the same profiles (section K.6); no other season or provider is available. |
| **4. Cross-league transfer.** | **No.** League, tagging, refereeing and style are confounded in one provider-season. Section I is descriptive. |
| **5. Similarity between different players.** | **No.** Retrieving the *same* player is necessary but not sufficient. Needs its own validation (Phase 3). |

**Reporting rule:** results are described only as claims 1 and 2. "Validated similarity",
"generalises" and "cross-league comparable" are not used on the basis of WP6.

---

## B. Population, identity and splitting

### B.1 Population

- **Profiles:** player × league × season, outfield, five domestic leagues 2017/18 (approved).
- **Eligibility (D6):** conservative at **900 regulation minutes**: **1,492** profiles. Permissive is
  a sensitivity analysis.
- **Basis (D5):** regulation. Profiles with `any_unreliable_exposure` are kept and flagged (44 of
  the 1,427 qualifying profiles).

### B.2 Primary split: chronological odd/even

For each profile, its rows in the Phase 1.2b primary rate table are sorted by `dateutc` (ties by
`match_id`) and assigned alternately to **half 0** and **half 1**, as in Phase 1.2b. Deterministic;
no seed. Every feature is recomputed from each half's matches only.

### B.3 Minimum coverage per half (Gate 2)

A profile enters the odd/even split if **each half has ≥ 450 regulation minutes on the lower
exposure bound** (`minutes_lo__regulation`).

| Stage 0 result (odd/even) | Value |
|---|---|
| Qualifying | **1,427** of 1,492 (95.6%) |
| Excluded | 65 (MD 28, FW 24, DF 13; 4 multi-team); all fail on minutes, none on matches |
| Uncertain (fail on the lower bound, pass on the upper) | 25, counted as excluded |
| By league | England 296/305, France 291/303, Germany 256/267, Italy 284/301, Spain 300/316 |
| By role | DF 585/598, MD 553/581, FW 289/313 |
| Smallest league × role retention | 90.8% |
| Alternatives | 300 or fewer: 1,492; 360: 1,484; 400: 1,477; **450: 1,427**; 500: 1,352; 600: 1,205 |
| Smallest half | ≥ 5 matches for every profile; median 923 lower-bound minutes |

- **Why 450:** half the 900-minute eligibility threshold, so it is the natural level for an even
  split. It was fixed before Stage 0 and is kept independently of any retrieval result.
- **Excluded profiles** are counted and described, and enter only the distractor sensitivity run
  (S16).
- **Representativeness check:** if any league × role cell kept less than 75% of its profiles, the
  imbalance would be reported and every result stratified by that cell. Stage 0: not triggered.
- **Infeasible or underpowered:** the analysis is **technically infeasible** only if a hypothesis
  has no valid query (for H1: no team with at least two qualifying single-team profiles). A small
  sample is **not** a failure. It is handled through interval width and the *inconclusive* verdict
  (section L). The fixed 1,200 stop rule of revision 1 is withdrawn.

### B.4 Directions

Both directions are run: reference = half 0, query = half 1, and the reverse. Each direction fits its
own preprocessing on its own reference half.

### B.5 Secondary splits (descriptive)

| Split | Definition | Population (Stage 0) |
|---|---|---|
| **R20** | For *r* = 1…20, the profile's rows are ordered by a uniform random key (seed 20261120 + *r*) and assigned alternately | Per repeat: profiles meeting B.3 in that repeat (1,409–1,425). Also reported on the **1,296** profiles qualifying in all 20 repeats. |
| **T** temporal | Rows sorted by date; half 0 holds the rows that start before half of the profile's lower-bound minutes; the rest are half 1 | 1,435 meet B.3 |

The odd/even split interleaves adjacent matches, which favours retrieval when behaviour drifts over
a season; the temporal split is reported beside it for that reason.

### B.6 Identity: profile as the target, same-person masking (Gate 2)

- **Target:** the **profile** (player × league × season), the approved unit. The correct match for
  a query is the reference half of the **same profile**.
- **Each profile appears once in a gallery.** A person appears more than once only if they have
  two qualifying profiles.
- **Affected cases (Stage 0):** 50 outfield players have two profiles (100 profiles), but only
  **2 players have two conservative profiles (4 profiles; England + Spain, England + Germany)**,
  and the same 4 are the only such profiles in the qualifying set. For 21 other conservative
  profiles, the same person's second profile is ineligible and therefore never in a gallery.
- **Masking:** for a query, the reference halves of the **same person's other profiles are removed
  from its candidate list**. They are neither credited as correct nor counted as incorrect
  negatives. Candidate counts per query are reported.
- **Sensitivity:** person-level scoring, where the other profile counts as correct.
- **Team and league controls:** the two profiles of one person are in different leagues and teams,
  so they never meet in a within-team (G1) or within-league (G4) gallery; masking only affects the
  full gallery and the B3/B4/B5 diagnostics. For clustering in the bootstrap, each profile keeps its
  own team (section K.2).

---

## C. Preprocessing: fitted on the reference half only

### C.1 Fitted transforms

**Rule:** every quantity estimated from more than one profile uses **only the reference halves of
the gallery profiles**, separately per direction and per split. Query halves are transformed with
those fitted quantities and never contribute to them.

| Step | Fitted from | Applied to a query value *x* |
|---|---|---|
| **Rank normal score within coarse role (D4)** | Reference values of the feature in role *r* (*n_r* values) | *u* = (#{ref < *x*} + 0.5 · #{ref = *x*} + 0.5) / (*n_r* + 1); *z* = Φ⁻¹(*u*). Reference values get the same formula, which equals their mid-rank / (*n_r* + 1). |
| Global rank normal score (S10) | All reference values | As above, without role |
| Location-residual standardisation (S9) | Within-role least squares of each feature on C3, C4, C3², C4² in the reference half; residuals then rank-scored | Reference coefficients, then the reference residual distribution |
| Effective-dimension block weights (S3) | Participation ratio of each block's correlation matrix in the reference half | Applied unchanged |
| Within-block whitening (S15) | Ledoit–Wolf shrinkage covariance of each block in the reference half | Reference whitening matrix |

**Computed per profile from its own half only:** every feature value; on-ball possession for the
scaled-D1 variant (S7).

**Same-half context from other profiles, declared:**
- **C3** uses teammates' positions in the same matches. That is part of the feature definition.
- **V2 team-relative view (S8):** value minus the leave-one-out mean of teammates' values in the
  same partition. Query vectors therefore depend on other queries' feature values, though never on
  identity labels (transductive).

### C.2 Ties, zero variance and out-of-range values (Gate 2)

- **Ties:** mid-ranks, as in the formula. Stage 0 exact-zero shares: A3 10.7%, B4 7.6%, every other
  primary feature ≤ 0.7%.
- **Out-of-range query values:** a value below or above every reference value maps to *u* =
  0.5 / (*n_r* + 1) or (*n_r* + 0.5) / (*n_r* + 1), so |*z*| ≤ about 3.1 for *n_r* ≈ 550. No
  clipping and no extrapolation.
- **Zero variance:** if a feature is constant within a role in a reference half, it is set to 0 for
  that role and direction and the event is reported. Stage 0: never occurs (smallest within-role SD
  of every primary feature is positive in both halves).

---

## D. Representation

### D.1 Primary representation (D1, fixed at Gate 1)

| Block | Features | Columns |
|---|---|---|
| Action mix | A1, A2, A3, A5, A6 (A5 duel-inclusive) | 5 |
| Passing | B1, B2, B3, B4, B6, B7, B8 | 7 |
| Location | folded grid C1f (3 depth bands × {central, wide}), C3, C4, C5 | 9 |
| Volume | D1 (raw), D2 (duel-inclusive) | 2 |

Per-90 values use the half's **midpoint exposure**; lower and upper bounds are S13.

### D.2 Distances

With *z* the standardised values, *n_b* the number of columns in block *b* and *W_b* = 0.25:

- **Primary:** d²(q, g) = Σ_b (W_b / n_b) Σ_{c ∈ b} (z_qc − z_gc)², i.e. block-weighted Euclidean.
- **Alternative:** Σ_b (W_b / n_b) Σ_c |z_qc − z_gc|, i.e. block-weighted Manhattan.

### D.3 Registered sensitivity analyses (one change each)

| # | Variant | # | Variant |
|---|---|---|---|
| S1 | 3 × 3 grid | S9 | Location-residual standardisation |
| S2 | Location = C3, C4, C5 only | S10 | Global (no-role) standardisation |
| S3 | Effective-dimension block weights, refitted per reference half | S11 | Actual time basis |
| S4 | Equal column weights | S12 | Permissive eligibility |
| S5 | Duel-free A5, D2 | S13 | Per-90 at lower / upper exposure bounds |
| S6 | D3, D5, D6 in place of A6, A2, B4 | S14 | 600-minute eligibility, ≥ 300 minutes per half |
| S7 | On-ball-scaled D1 (possession per half) | S15 | Within-block whitening |
| S8 | V2 team-relative A1, A5, B8 | S16 | Excluded profiles as gallery-only distractors |

Splits R20 and T, the person-level scoring of B.6, and the alternative distance are also run.
**No variant can replace the primary configuration** (section K.5).

---

## E. Weights, correlated features and missing data

### E.1 Block weights: verified

- With unit-variance columns, the weight *W_b* / *n_b* gives each block an expected contribution to
  d² of exactly *W_b*, whatever its column count. The same holds for the Manhattan alternative.
- **Stage 0 check** on reference half 0 (variances only): share of the weighted total variance
  **24.9% / 25.0% / 25.1% / 25.1%** (action mix / passing / location / volume). Without block weights
  it would be 21.6% / 30.4% / **39.3%** / 8.7%. The small deviations from 25% come from rank-score
  variances of 0.93–0.98 caused by ties; they are accepted, not re-normalised.
- The folded grid's six cells sum to one, so one cell is redundant; it is kept and stated.

### E.2 Correlated features

Within-role correlations of B2 ~ B3 (0.83) sit inside one block; across blocks A5 ~ D2 (0.71) and
A1 ~ D1 (0.53). Block weights cap any block at 25%; correlations across blocks are not removed in the
primary run. S15 and S4 show the alternatives.

### E.3 Missing values

- **Stage 0: no primary or sensitivity feature is missing in any half of any qualifying profile.**
  The smallest denominators are 60 passes (B features) and 191 actions (A, C features); none is below
  30. Every half has at least 4 location-qualifying matches (T03), so C3 and C4 always exist.
- **No imputation is used.** Revision 1's median imputation is withdrawn.
- **The feature specification is unchanged.** Its rule (shares below a minimum denominator are
  missing and shrunk) remains the specified method. It is not triggered here.
- **If a missing value appears in a variant** (only conceivable in S14 or S16), the affected profile
  is excluded from that variant and counted. Median imputation would pull a profile to its role's
  centre and make it look like many candidates. Shrinkage (beta-binomial, fitted on the reference)
  would pull it only in proportion to its imprecision. Neither is needed while missingness is zero.

---

## F. Baselines and their gallery, ranking and meaning

### F.1 General rules

- **Rank:** the position of the correct candidate among the query's candidates (1 = closest).
  Distance ties: the correct candidate gets the **average rank** over the tied block, which is its
  expected rank under random tie-breaking. Continuous features make ties unlikely.
- **Random-order baselines** are scored by their **exact expected reciprocal rank**, not by
  simulation. If the correct candidate lies in a block of *m* candidates that follows *a* earlier
  candidates, E[RR] = (1/*m*) Σ_{k=1..m} 1/(*a* + *k*).
- **Team of a half:** the team with the most regulation minutes in that half. Single-team profiles
  have the same team in both halves.
- **Masking (B.6)** applies to every baseline on the full gallery.

### F.2 Baselines

| Baseline | Gallery | Ranking | What beating it tests |
|---|---|---|---|
| **W0** role-informed within-team random | G1 | Same-role teammates (self included, *m_q* of them) first in random order, then the rest | **H1 null:** player-specific signal beyond team and coarse role |
| W-chance | G1 | Uniform random | Any signal within a team (reported) |
| B0 random | Full | Uniform random | Any signal |
| **B1** role-matched random | Full | Same coarse role first, random within blocks | **H2 null:** signal beyond coarse role |
| B2 playing time only | Full | Primary distance on rank scores of (half's midpoint minutes, half's matches), fitted on the reference | Whether exposure alone identifies a profile |
| **B3** team oracle | Full | Candidates whose reference-half team = query-half team first, random within; then the rest at random | **Diagnostic:** what perfect team identification achieves |
| B3f team-mean features | Full | Primary distance on each profile's leave-one-out teammate mean in its own half | **Diagnostic:** what feature-based team identification achieves |
| B4 league oracle | Full | Same league first, random within | **Diagnostic:** league identification |
| **B5** team + role oracle | Full | Same team and role first; then same team, other roles; then the rest; random within each block | **Diagnostic:** team and coarse role together; the strongest metadata ranking |

**Team changes:** multi-team profiles (52 qualifying) are excluded from G1 (H1, H3), since "teammates"
is ambiguous for them. In the full gallery they are included; if a profile's two halves have
different majority teams, its correct candidate falls outside the first B3/B5 block, and the exact
formula accounts for that.

### F.3 Why the team oracle is a diagnostic, not a pass/fail condition

Revision 1 required the full-gallery result to beat B3. That condition is not a test of
player-specific signal:
- A representation with **no** individual signal could beat B3: if it identifies the team (A1, A5,
  D1 carry team effects) and the position within the team (C3, C4, C5), it ranks the right
  centre-back of the right team first, while B3 randomises within the team.
- A representation with real individual signal could fail it if team information is weak, because
  every other team's players then compete.

H1 asks the right question directly: within a team, does the representation beat a ranking that
already knows the role? That null is **stricter** about confounding than revision 1's, not weaker.
B3 and B5 are still computed and reported for every configuration, with the interpretation in
section G.

---

## G. Team-confounding controls (D2, mandatory)

| Control | Design | Reading |
|---|---|---|
| **G1** teammates-only gallery | Single-team queries; candidates = the single-team qualifying profiles of the same team (11–19 per team, median 14; 1,375 profiles in 98 teams) | **H1, H3** |
| G1r same team and role | Candidates of the same team and coarse role; teams × roles with ≥ 3 profiles (253 of 293 cells; 1,301 profiles) | Descriptive: retrieval with role removed from the gallery |
| **X1** ablation | A1, A5, B8, D1 removed; blocks stay at 25% (action mix A2, A3, A6; volume D2) | **H3**, plus full-gallery diagnostics |
| X2 / X3 | Location block alone; non-location blocks alone (1/3 each) | Descriptive |
| B3, B3f, B5 | Section F.2 | Diagnostics |

**Pre-declared reading of the diagnostics** (full gallery, primary configuration):

| Result | Reading |
|---|---|
| MRR ≤ B3 | Full-gallery recognition is no better than knowing the team |
| B3 < MRR ≤ B5 | Better than the team, no better than team + coarse role |
| MRR > B5 | Better than team + coarse role metadata |
| X1 much lower than primary | Recognition leans on the team-shaped features |

Also reported: teammates' share of top-5 errors against their share of the gallery, and single-team
against multi-team profiles. Team-level results only as distributions, without team names.

---

## H. Positional controls (D4)

- The full gallery is **not** restricted by role; cross-role closeness stays possible.
- H1's null uses the role, so H1 is positional confounding control at coarse-role level.
- G3 role-matched gallery (descriptive); cross-role share of top-1 errors against the gallery share;
  results by role and for the 26% of profiles whose depth is nearer another role (Phase 1.3, WP4).

---

## I. League, team and playing-time influences (descriptive)

| Factor | Analysis | What cannot be concluded |
|---|---|---|
| League | G4 within-league gallery; results by league; B4; league share of top-1 errors | Style vs tagging vs refereeing (one provider, one season) |
| Team | Section G | "Team shapes player" vs "team selects player" |
| Playing time | B2; results by tertile of the query's half minutes; Spearman of percentile rank with half minutes; S13, S14 | Halves of ~450 minutes have median feature reliability ~0.66 (Phase 1.3), which limits retrieval |
| Split | Odd/even vs R20 vs temporal | — |

---

## J. Leakage prevention and reproducibility

### J.1 Rules

1. Fitted transforms follow section C. A unit test changes query values and checks that no fitted
   quantity changes.
2. Identity labels are used only to score ranks and to apply the masking of B.6.
3. Possession for S7 comes from the half's own matches.
4. No feature, weight, threshold, distance or split changes after any retrieval result (K.5).
5. No player names or identifiers in committed output.

### J.2 Negative and positive controls

- **Label shuffle:** scoring against a random permutation of gallery labels must give MRR within
  the B0 interval; otherwise the run stops.
- **Synthetic data:** planted identity at known strength must be recovered; no identity must give
  chance.

### J.3 Freezing

One configuration file (features, blocks, weights, splits, seeds, thresholds) is committed and
approved at Gate 2. Its Git commit is recorded in every output. Seeds: 20261120 + *r* (R20);
20261121 (bootstrap).

### J.4 Outputs

Committed: aggregate JSON and a Markdown report. **Never committed:** per-query ranks, distances,
neighbour lists, player, profile or team identifiers. They stay in `data/interim/phase2/` (ignored
by Git). Runs log `STAGE … DONE` and the Python exit code; a rerun reproduces every number.

### J.5 Stages

| Stage | Content | Distances? | State |
|---|---|---|---|
| 0 | Feasibility, missingness, variances, weight check | No | **Done** (`reports/phase2_feasibility.md`) |
| 1 | H1–H3, baselines, diagnostics | Yes | Protocol approved; execution needs separate authorisation (G8) |
| 2 | Secondary splits and S1–S16 | Yes | As Stage 1 |
| 3 | Report | — | — |

Any bug fixed after Stage 1 starts is logged, and every affected result is rerun and reported with
before and after values.

---

## K. Statistical inference

### K.1 Estimands

For profile *q* and direction *d* ∈ {0→1, 1→0}, RR_qd = 1 / rank. The profile score is
**s_q = (RR_q,0→1 + RR_q,1→0) / 2**, so the two directions are combined per profile before any
inference. Each direction is also reported separately.

| | Estimand | Queries |
|---|---|---|
| **H1** | Δ₁ = mean_q (s_q − w_q), where w_q = H(m_q) / m_q is W0's expected RR (*m_q* same-role single-team teammates, self included; H(m) is the m-th harmonic number) | Single-team qualifying profiles (1,375) |
| H2 | Δ₂ = mean_q (s_q − β_q), with β_q = B1's expected RR in the full gallery | All qualifying (1,427) |
| H3 | Δ₃ = as Δ₁ with the X1 representation | As H1 |
| Effect size | ν = Δ₁ / (1 − mean_q w_q), the share of the possible improvement over W0 that is achieved | As H1 |

Every comparison is **paired**: the representation and the baseline are scored on the same query.

### K.2 Unit of independence and confidence intervals

- Teammates share matches and team context, so queries are not independent. **The unit of
  resampling is the team** (98 clusters). A profile belongs to its team, or for multi-team profiles
  to the team with the most regulation minutes over the season.
- **Cluster bootstrap:** 2,000 resamples of teams with replacement (seed 20261121). In each resample,
  the per-query values s_q − baseline_q of the drawn teams are averaged.
- **The galleries and rankings are never resampled.** Each query's rank is computed once, on the
  fixed gallery; the bootstrap only resamples the already-computed per-query values. No duplicate
  candidates appear and no candidate set changes size.
- **Intervals:** percentile 95%. **One-sided p-value** for Δ > 0: (1 + #{Δ* ≤ 0}) / (B + 1).

### K.3 Testing order and multiplicity

1. **H1** is tested first, one-sided, α = 0.05.
2. **Only if H1 is rejected**, H2 and H3 are tested as one family with **Holm's method** at
   familywise α = 0.05 (fixed sequence, then Holm).
3. Nothing else is tested. Every other result is an estimate with a 95% interval, labelled
   descriptive, without a p-value.

### K.4 Random splits and sensitivity variants

- **R20:** Δ₁, Δ₂ and ν per repeat, reported as mean, SD and range across repeats. The 20 repeats
  share the same players and matches. **They are not independent experiments**, and their results
  are not pooled into a test or an interval.
- **Sensitivity variants S1–S16, the alternative distance, G1r, G3, G4, X2, X3:** each reports Δ₁
  and ν with cluster-bootstrap 95% intervals, and its paired difference from the primary
  configuration. No multiplicity adjustment, no p-values.

### K.5 Against post-hoc selection

- **Every** registered configuration is reported in one table, whatever its result.
- The primary configuration stays primary even if a variant does better. A better variant can only
  motivate a **new, separately registered** analysis on new data.
- Unlisted analyses are labelled **exploratory** and kept apart.

### K.6 Optimism from feature selection

The primary features were chosen using split-half reliability on the **same profiles** that will be
retrieved. Retrieval results will therefore be optimistic, even with every transform fitted on the
reference half. The bias cannot be estimated without an independent season or provider. Every
report states this next to H1. (A possible later exploratory check: World Cup 2018 profiles of
players in the domestic sample; needs its own approval.)

---

## L. Verdicts (Gate 2)

| Verdict | Conditions |
|---|---|
| **Individual internal consistency supported** | H1 rejected, **and** the one-sided 95% lower bound of ν is **≥ 0.10**, **and** H2 and H3 are rejected under K.3 |
| **Failure** | The 95% upper bound of ν is **< 0.10**: a meaningful player-specific effect beyond team and role is excluded |
| **Inconclusive** | Anything else, in particular: an interval for ν that spans 0.10 (underpowered or imprecise); H1 rejected but ν small; H1 supported but H2 or H3 not rejected |

**On δ_min = 0.10:** with about 1,375 queries in 98 teams, a trivially small Δ₁ could be
statistically significant. The bar requires the representation to achieve at least one tenth of the
possible improvement over a ranking that already knows team and role. **The value 0.10 is a
judgement, not derived from data.** It is fixed before any retrieval result and is a Gate 2
decision.

**After each verdict:**
- **Supported:** report claims 1 and 2 only (A.3), with K.6 and the diagnostics of section G.
  Phase 3 may then be proposed with its own protocol.
- **Inconclusive / Failure:** reported as such. Features and weights are not changed to rescue the
  result; a redesign needs a new protocol and approval.

---

## M. Thresholds the primary features depend on (Gate 2)

| | T03 | T08 | T20 | T21 |
|---|---|---|---|---|
| **Definition** | A player-match counts for location if ≥ 30 regulation minutes and ≥ 15 open-play actions | Second-phase window after a set piece: 0 s (only the set-piece action itself leaves open play) | Pitch 105 × 68 m for metric distances | Forward pass Δx ≥ 10 (pitch %); long pass ≥ 30 m; progressive: start x ≥ 40 and end ≤ 75% of the start distance to goal centre (metres); final-third entry: start x < 66.7, end x ≥ 66.7 |
| **Implementation** | `location_30min_15act`; Phase 1.2b | `counts_w0` default; 5 s and 10 s built | `counts.py` constants | `counts.py` constants |
| **Primary features depending on it** | **C3, C4** | All A, B, C, D features (open-play definition) | **B2, B6** (C2 is excluded) | **B1, B2, B6, B7** |
| **Evidence** | Season level: 20 min/10 actions and 45/20 agree at ρ ≥ 0.998. Half level: every half has ≥ 4 qualifying matches (median 11) | Lowest within-role ρ over primary features: **0.979** (5 s), **0.970** (10 s), both for D1. Folded cells, C3, C4 not measured. | Alternatives **not measured** (needs an event rebuild) | Alternatives **not measured** (needs an event rebuild) |
| **Recommendation** | **Approve, restricted to C3/C4.** Its PR #2 zone-labelling role is obsolete; its use as the minimum for a stable per-match median position is not. | **Approve 0 s.** Insensitive on primary features; matches established practice. | **Approve as a fixed convention.** A uniform rescaling acts like a slightly different 30 m threshold; no sensitivity run before Gate 2. | **Approve as fixed definitions.** Record that their sensitivity is unmeasured (a limitation, not a reason to rebuild now). |

---

## Gate 2 decisions (Diogo, 2026-11-15)

| # | Decision | Status |
|---|---|---|
| G1 | This protocol (revision 2), including H1–H3, the diagnostics and the verdict rules | **Approved** |
| G2 | Per-half rule (≥ 450 lower-bound minutes); the 1,200 stop rule withdrawn | **Approved** |
| G3 | Profile-level target with same-person masking (B.6) | **Approved** |
| G4 | No imputation (E.3); tie, zero-variance and out-of-range rules (C.2) | **Approved** |
| G5 | Team-cluster bootstrap; fixed sequence, then Holm family {H2, H3} | **Approved** |
| G6 | δ_min = 0.10 (a judgement, fixed before any retrieval result) | **Approved** |
| G7 | T03 (C3/C4 only), T08 = 0 s, T20 = 105 × 68 m, T21 as defined (section M) | **Approved** |
| G8 | Writing the Stage 1–3 code and tests, then running them | **Not yet authorised**; needs separate authorisation |
