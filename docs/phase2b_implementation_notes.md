# WP7 implementation notes: prerequisites, clarifications and proposed deviations

**Written:** 2026-11-16, **before any WP7 retrieval result** (only Stage 0 counts and a noise dry run
exist). **Frozen protocol:** `docs/phase2b_robustness_protocol.md`, blob `389b513` (merged in
`c4d008d`). `configs/wp7_config.json` transcribes it, records the blob, and holds
`"execution_authorised": false`; `scripts/run_wp7.py --execute` refuses to run while it is false.

## 1. WP6 prerequisites (verified)

| Check | Result |
|---|---|
| PR #10 merged | Yes, `e8f8cd6`; WP6 code is on `main` and on this branch |
| WP6 verdict on `main` | Supported: H1 Δ₁ 0.464 (0.452–0.475), ν 0.859 (lower bound 0.843), H2 0.576, H3 0.436; Holm rejections |
| Independent re-implementation | A separate implementation (own rank-score, distance, tie-ranking, masking and W0 code; only the feature builder shared) reproduces **every** stored reciprocal rank of the 1,427 WP6 queries in both directions, full and within-team, and every W0 value: maximum absolute difference **0.0** |
| B3f | Methodological limitation in one descriptive diagnostic (report section 9). Not used by H1–H3, the verdict, or WP7. WP7's R3 replaces its interpretation. **Not a blocker.** |
| Unresolved WP6 defect affecting WP7 | **None found.** WP7 reuses `embed`, `distances`, `ranks`, `baselines`, `evaluate`, `config_stats` and the bootstrap unchanged |

## 2. Deviation DEV-1 (decided)

**DEV-1: R1 width-class definition.** The registered definition uses each profile's **season** C4
(both halves) against the role median of season C4. Diogo's safeguard asks to avoid full-season
information.
- *Why the registered definition is still statistically valid:* the cell never uses the X3 features
  or identity labels; under the null (no identity information in X3), the rank inside any fixed
  cell is uniform, so H(m)/m stays exact.
- *What it does use:* each candidate's query-half location, to decide gallery membership, and it
  guarantees that the true candidate shares the query's cell.
- *Proposed alternative (implemented, `half_width`):* thresholds and gallery classes from the
  **reference half only**; the query's class from its **own query half**. No cross-partition
  information. Queries whose class differs between halves cannot be scored (97 / 104 per direction;
  1,151 valid in both, against 1,266 registered). These exclusions remove players with changing
  deployment, which is itself informative.
- **Options:** (a) keep the registered definition as primary, with the reference-half version as a
  registered sensitivity; (b) adopt the reference-half version as primary (a documented deviation),
  with the registered one as sensitivity. **Recommendation: (b)**, because it matches retrieval
  logic and the safeguard; the cost is 115 fewer queries.
- **Decision (Diogo, 2026-11-16, before any WP7 result): option (b).** The reference-half definition
  is the **primary** R1 definition (1,151 valid queries in both directions) and the confirmatory R1
  test uses it. The registered season definition is reported as a **sensitivity analysis**
  (1,266 queries). Implemented in `configs/wp7_config.json` (`width_definition_primary`) and
  `scripts/run_wp7.py` (`experiments`). The protocol file is not edited; this note and the research
  log record the deviation. Real-data mask counts (no distances) reproduce Stage 0: 1,151 and
  1,266.

## 2a. DEV-1 audit and the two refinements approved on 2026-11-16 (before any WP7 result)

**Why DEV-1 has 115 fewer queries** (counts only): 116 lost and 1 gained. Of the 116 lost:
- **96** have a width class that differs between halves, so the correct candidate (classified on
  its reference half) is outside the query's cell;
- **20** have a stable class but a reference-half cell with fewer than 2 profiles.

The 1 gained profile is a singleton by season but has a cell of 2 or more in the reference half.
There are no exposure or eligibility differences: both definitions use the same 1,375 single-team
queries. **Class changes are mostly threshold noise:** 62% of the mismatched profiles lie within 2
units of the role median of C4 (median distance 1.6), against 7% of stable profiles (median 8.7).

**ADD-2 (R1, descriptive).**
- **The primary R1 estimand is stated explicitly:** players whose width class is the same in both
  halves (1,151 queries). The null stays exact for them.
- **Zero-filled lower bound (descriptive).** A direction whose correct candidate is absent from the
  cell scores RR = 0, and so does its null, since no ranking can retrieve an absent candidate.
  Directions excluded for small cells stay excluded. Population: **1,259 profiles** (1,151 + 108
  with a zero-filled direction).
- Such queries add exactly 0 to Δ, so the variant can only lower ν. It mixes threshold noise into a
  test of style, so it is **not** a substitute for the primary.
- Implemented in `wp7.zero_fill`; reported as `X3_zero_filled_lower_bound_ADD2`.

**DEV-2 (R4).**
- In each team split, profiles with player-matches at teams in **both** groups are **excluded from
  selection and evaluation** in that split (`wp7.cross_group_profiles`). This removes 25–34
  conservative profiles per split (33–43 profiles of any eligibility), all players who changed team
  within a league.
- After exclusion: qualifying profiles per group 686–712; profiles eligible for the reliability
  screen in group A 410–434.
- **Residual dependency, not removed:** C3 (team-relative depth) is computed from all outfield
  players' positions in a match, by definition. A team's C3 can therefore reflect players who also
  appear in the other group. This is a feature definition, not a fitted step.

## 3. Registered addendum (descriptive, requested before execution)

**ADD-1: R2 matched-exposure control.** Requested by Diogo on 2026-11-16, before any WP7 result. The
same early and late matches are re-assigned alternately by date, so the two parts have comparable
exposure but are interleaved in time. Reported beside the gap split with the paired difference of
Δ₁ (gap − control). **Purely descriptive; the confirmatory R2 test is unchanged.** Reading: a gap
result much lower than the control points to drift over time; similar values point to lower
per-part reliability.


## 3a. ADD-3: reporting completions (decided 2026-11-17, before any WP7 result)

Written in the G3.7 execution session, after the authorisation message and **before `--execute`**
(only the noise dry run had been run with this code). **Reporting only: no estimate, population,
null, test, threshold or verdict rule of R1-R4 changes.** All items are descriptive.
- **R1:** top-1 and top-5 with their exact chance values (m = cell size: 1/m and min(5,m)/m);
  strata by candidate-gallery size (cell size averaged over directions and rounded: 2, 3, 4, 5+) and
  by role, each with its own exact null; and a post hoc **selection check**: the WP6 primary
  representation in the WP6 within-team gallery for single-team queries inside and outside the R1
  primary population (does the stable-width selection favour easy players?).
- **R2:** results by league (protocol D, secondary) and the number of teams.
- **Provenance** recorded in `reports/phase2b/wp7_results.json`: git head, blobs of the code and
  configuration files, library versions, command, seeds.
- **Tests added** (`tests/test_wp7.py`): the reweighting bootstrap equals explicit team resampling;
  Holm for the two-module family; strata; provenance. `test_config_guard_is_off` became a
  boolean-type check because the flag is set to true in the G3.7 commit.

## 3b. Defect found in the first execution (2026-11-17) and its correction

**What:** in the first `--execute` run (git head `7d1df1f`), the ADD-2
zero-filled variant had n = 1,311 (160 profiles with a zero-filled direction) instead of the 1,259
(108) registered in Stage 0. The 52 extra are the **multi-team profiles**: they have an empty
deployment mask, so they were treated as "correct candidate absent" and scored 0 for both the
representation and the null. They are not R1 queries (R1 is single-team), so this was an
implementation error. It affected only the descriptive ADD-2 variant (ν 0.591 reported by the first
run); the R1 primary, the verdicts and every other quantity are unaffected by construction.
**Correction:** `mismatch` now requires a single-team query (`masked_ranks`); a regression test was
added. The first run's file is kept outside Git (`data/interim/phase2b/wp7_results_run1_with_add2_defect.json`)
and the experiment was re-run once; the comparison is in the report. The correction restores the
Stage 0 definition and was triggered by the count discrepancy (1,311 against 1,259), but it was made
after the first result was visible, and it raises the descriptive bound (ν 0.591 to 0.647). Every other
value is bit-identical between the two runs (verified path by path); only the ADD-2 block differs.

## 4. Clarifications (no change to the protocol)

1. **R2 thirds** use cumulative **lower-bound regulation** minutes; the per-part minimum (300) is on
   lower-bound minutes, as in WP6.
2. **R2 parts are asymmetric by construction:** the early part contains the row crossing one third,
   so late parts are shorter (median 629 against 718 minutes). Both directions are run.
3. **R1 null and statistic:** for each query, m = profiles in its cell (self included); null
   H(m)/m; queries must be valid in both directions; cluster = team; ν_d = mean(s − null) /
   (1 − mean null).
4. **R1 coverage:** forwards are under-represented (81 of 109 singletons are forwards; 187 valid FW
   queries out of 268 single-team forwards).
5. **R1 secondary representations:** WP6 primary, and WP6 primary without C5 (side-blind), both in
   the same cells.
6. **R3 team vector:** the mean of all qualifying profiles of the same half-team (self included),
   identical for every teammate. Unit tests show teammates are equidistant and that swapping
   teammates' data changes nothing. Team top-1 accuracy is measured against the query's own
   half-team.
7. **R4 candidate pool:** the 23 primary columns plus the three features the Gate 1 screen excluded
   (A4 → action mix, B5 → passing, D4 → volume). Per-90 duplicates and C2 stay out (Gate 1
   judgement rules). Reliability: Phase 1.2b method (within-role Spearman of two disjoint
   900-minute samples, mean of 5), on group A's conservative profiles only, sample seed
   20261300 + *k*. Empty blocks are dropped and the remaining blocks share the weight equally.
8. **R4 evaluation** uses the WP6 qualifying rule within group B; preprocessing is fitted on group B's
   reference halves only. Point estimates only (descriptive), with group A reported beside them.
9. **Holm family {R1, R2}** uses the one-sided bootstrap p of ν (equivalent to that of Δ, since the
   denominator is positive).

## 5. Tests and technical runs

- `tests/test_wp7.py`: 18 synthetic tests (gap and control labels, disjointness, width classes,
  deployment masks, R1 null and singleton exclusion, unscorable queries under DEV-1, the DEV-1 configuration, zero-filling (ADD-2), cross-group exclusion (DEV-2), team-only vectors and their tie and bound
  properties, reproducible league-stratified splits, screen, block restriction, module verdicts
  with Holm, cluster statistics, the execution guard).
- Stage 0: `reports/phase2b_stage0.md`.
- Noise dry run of R1–R4: every statistic at chance; peak committed memory 1.04 GB.

## 6. Readiness

*(Status before execution.)* Technically ready, with DEV-1 decided. **Executed on 2026-11-17** after
explicit G3.7 authorisation (flag set in its own commit); results in
`reports/phase2b_wp7_robustness.md`. R5 remains unauthorised.
