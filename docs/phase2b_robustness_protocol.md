# Phase 2b protocol: robustness of identity retrieval (WP7)

**Status:** **approved by Diogo at Gate 3 on 2026-11-16 (decisions G3.1–G3.5); R5 not approved
(G3.6); execution not yet authorised (G3.7). Nothing in it has been run.** No new distance, retrieval
score or similarity has been computed for this protocol. From this point the protocol is frozen; any
change is a documented deviation.
**Written:** 2026-11-16, after WP6 (`reports/phase2_wp6_identity_retrieval.md`, verdict
*supported*, merged in `e8f8cd6`).
**Fixed inputs:** the WP6 representation, preprocessing, distance and inference code, unchanged
(`configs/wp6_config.json`; protocol blob `f7c5880`). **WP7 changes the test conditions, never the
representation.** No feature, weight, threshold or distance is tuned.

---

## A. Why this phase, and an honest caveat

WP6 showed strong within-season identity retrieval, and also four threats to its meaning:

| # | Threat seen in WP6 | WP6 evidence |
|---|---|---|
| T1 | **Deployment, not style:** within-team recognition may reflect *where* a player is used, which the coach partly decides | Location alone: within-team MRR 0.845 |
| T2 | **Time:** the alternating odd/even split interleaves adjacent matches | Temporal split: full-gallery MRR 0.447 against 0.590 |
| T3 | **Team context:** no clean team-only feature diagnostic exists (B3f carries individual identity) | Post-run review, report section 9 |
| T4 | **Selection optimism:** features were chosen by reliability on the same players | Untestable in WP6 |

**Caveat:** these questions were chosen **after** seeing the WP6 results. WP7 is therefore designed to
**challenge** WP6, not to confirm it. Comparisons whose results are already known from WP6 (for
example, the primary against the location-only variant within team) are **not** re-registered as
tests; every confirmatory statistic below was **not computed in WP6**.

**Same data:** WP7 uses the same 2017/18 profiles. Except for module C, it cannot address
generalisation to new seasons or players.

---

## B. Modules

| Module | Threat | Role |
|---|---|---|
| **R1** Deployment-matched retrieval | T1 | **Confirmatory** |
| **R2** Gap split (early third against late third) | T2 | **Confirmatory** |
| R3 Team-only feature diagnostic | T3 | Descriptive |
| R4 Selection stability | T4 | Descriptive |
| R5 International context (World Cup 2018) | T1, T2, partly T4 | Exploratory, **conditional** on a separate data-build approval |

---

## C. R1: deployment-matched retrieval (confirmatory)

**Question:** among teammates **deployed alike**, do the **non-location** features still identify the
player?

- **Population:** WP6 primary: single-team qualifying profiles, odd/even split, both directions.
- **Deployment cell (Gate 3):** team × coarse role × **width class**, where width class is *central*
  if the profile's season C4 (lateral offset) is below the median C4 of its coarse role among the
  1,492 conservative profiles, and *wide* otherwise.
  - Season C4 is used only to define the cell. It makes the task harder (distinctly deployed
    teammates are removed) and never enters the representation.
  - Side (left/right) is deliberately **not** in the cell; it is also absent from the representation
    below, so a left-back and a right-back can only be told apart by non-location behaviour.
- **Gallery G1d:** the query's own reference half plus the reference halves of single-team
  teammates in the same cell. Cells with fewer than **2** profiles are excluded and counted.
- **Representation:** WP6 variant **X3** (action mix, passing, volume; 1/3 each; no location
  features at all). Preprocessing fitted on the full reference partition, as in WP6.
- **Null:** uniform random order within G1d: E[RR] = H(m)/m.
- **Statistic:** ν_d = mean(s − H(m)/m) / (1 − mean H(m)/m) over R1 queries, with s averaged over the
  two directions per profile.

**Secondary (descriptive):** the same gallery with the primary WP6 representation (location
included); side-blind variant of the primary (C5 removed; the folded grid is already side-blind).

## D. R2: gap split (confirmatory)

**Question:** does identity persist across a gap (the middle third of each player's season, roughly
three months for a regular starter)?

- **Split (Gate 3):** each profile's player-match rows are sorted by date; cumulative lower-bound
  regulation minutes define thirds. **Early** = rows starting before one third of the profile's
  minutes; **late** = rows starting at or after two thirds; the middle third is **not used**.
- **Minimum:** ≥ 300 lower-bound regulation minutes in **each** of the early and late parts (900 / 3).
- **Population:** conservative profiles meeting the minimum; reported against the WP6 population.
- **Representation and everything else:** WP6 primary, both directions (early → late, late → early).
- **Statistic:** ν_gap = WP6's ν (within-team, against the team-and-role-informed null W0) on this
  split.

**Secondary (descriptive):** full-gallery MRR and top-1; H2's Δ₂; results by league.

## E. R3: team-only feature diagnostic (descriptive)

Replaces the interpretation of WP6's B3f. In each half, every profile of a team gets the **identical**
vector: the mean of all its team's qualifying profiles' standardised primary vectors (self included).
Ranks use the WP6 primary distance; teammates tie and get average ranks.
- **Bound:** its MRR cannot exceed the team oracle B3 (0.225). It measures how often the features
  find the right team.
- Also reported: **team top-1 accuracy**, the share of queries whose nearest team vector is their
  own team's.

## F. R4: selection stability (descriptive)

**Question:** how much of WP6's result depends on having chosen features using all the players?

- 20 random splits of the 98 teams into two groups of 49, **stratified by league** (seed
  20261200 + *k*).
- **Selection** on group A only, by the **quantitative** Gate 1 screen: keep a candidate style
  feature if its within-role disjoint 900-minute reliability (Phase 1.2b method, 5 repeats) is
  ≥ 0.7. (The Gate 1 judgement rules, such as dropping per-90 duplicates and C2, are applied
  unchanged.) The block structure and 25% weights are kept.
- **Evaluation** on group B only: gallery, queries and preprocessing all from group B, with
  (i) the Gate 1 representation and (ii) the group-A-selected one.
- **Reported:** how often each feature is selected; the agreement with Gate 1; MRR and ν on group B
  against the same statistics on group A.
- **Limitation:** Gate 1 already saw every team, so this measures the stability of the *screen*, not
  the optimism of Gate 1 itself.

## G. R5: international context (exploratory, conditional)

**Question:** does a domestic 2017/18 profile identify the same player at the World Cup 2018 (new
team, new context, data never used for selection)?

- **Requires a separate approval** to build World Cup player tables with the Phase 1.1–1.2b
  pipeline. Phase 0 found a **different tagging scheme** (no unattributed duels, no interruptions)
  and at most 7 matches per team.
- **Design:** query = World Cup profile (≥ 270 regulation minutes); gallery = the 1,427 WP6 domestic
  profiles (full season); preprocessing fitted on the domestic gallery only.
- **Representation:** WP6 variant **S5** (duel-free A5, D2), to limit the tagging difference.
- **Reported:** MRR, top-1, top-5 against B0 and B1 with 95% intervals; no test, no verdict.
- Euro 2016 (a different season) is **not** included: its domestic counterpart season is not in the
  data.

---

## H. Stage 0 (before any distance)

Counts only, reported before Stage 1:
- R1: profiles in cells with ≥ 2 members, by role and league; cell-size distribution.
- R2: profiles meeting ≥ 300 minutes in each third, by role and league; missing values per part.
- R4: group sizes per split.
- R5 (only if the data build is approved): players with ≥ 270 World Cup minutes and a qualifying
  domestic profile.

**Feasibility rule:** a module is **infeasible** only if it has no valid query. Small samples are
handled by interval width and the *inconclusive* verdict, as in WP6.

---

## I. Inference

- **Unit of resampling:** team (98 clusters; for R5, national team), 2,000 resamples, seed 20261121
  (the WP6 matrix), percentile intervals. Galleries and ranks are never resampled.
- **Confirmatory family:** {R1: ν_d > 0, R2: ν_gap > 0}, one-sided, **Holm** at familywise α = 0.05.
- **Everything else** is an estimate with a 95% interval, labelled descriptive or exploratory.
- **All** results are reported. No module or variant can replace another.

## J. Verdicts (per confirmatory module; Gate 3)

δ_min = 0.10, the WP6 value (not re-chosen).

| Verdict | Condition |
|---|---|
| **Robust** | Holm-adjusted rejection, and the one-sided 95% lower bound of ν ≥ 0.10 |
| **Not robust** | Upper end of the two-sided 95% interval of ν < 0.10 |
| **Inconclusive** | Anything else |

**Reading:**

| R1 | R2 | Meaning for WP6 |
|---|---|---|
| Robust | Robust | Within-team identity is not only deployment and persists across months |
| Not robust | — | WP6's within-team result is largely explained by deployment |
| — | Not robust | Within-season identity does not persist across a gap; WP6 holds only for interleaved matches |

## K. Leakage and reproducibility

- WP6 rules apply unchanged: fitted steps on the reference partition only; label-shuffle control;
  frozen configuration (`configs/wp7_config.json`, transcribing this protocol) checked against its
  blob hash at run time.
- R4: selection uses group A only; group B never enters selection.
- R5: no World Cup data enters preprocessing.
- Outputs: aggregates committed; per-query data in `data/interim/phase2b/` (ignored by Git).

## L. Limitations known in advance

1. Same season and players (except R5); no claim of generalisation.
2. Deployment cells are coarse (width class only); finer cells would be too small.
3. R2's thirds have about 300 minutes, where median feature reliability is about 0.6 (Phase 1.3),
   so lower values are expected even without real drift.
4. R5 confounds context with a different tagging scheme and has very few minutes.
5. No result here validates similarity between different players.

---

## Gate 3 decisions (Diogo, 2026-11-16)

| # | Decision | Status |
|---|---|---|
| G3.1 | This protocol: modules R1–R4, R5 conditional | **Approved** |
| G3.2 | R1 deployment cell (team × role × width class at the role median of season C4; cells ≥ 2) and the X3 representation | **Approved** |
| G3.3 | R2 gap split (early and late thirds; ≥ 300 minutes each) | **Approved** |
| G3.4 | Confirmatory family {R1, R2} with Holm; δ_min = 0.10 reused | **Approved** |
| G3.5 | R4 selection rule (quantitative screen only) and 20 league-stratified team splits | **Approved** |
| G3.6 | World Cup data build for R5 | **Not approved now**: stays conditional on a separate approval, as drafted |
| G3.7 | Writing the code (Stage 0 first), then running it | **Not yet authorised**: needs explicit authorisation |
