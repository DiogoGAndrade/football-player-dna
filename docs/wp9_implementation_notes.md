# WP9 (W9.8a): implementation notes

**Written:** 2026-11-22, on branch `feature/wp9-implementation` (from `main` = `76458e4`), **before any real
similarity result.** Scope authorised by Diogo: implementation, synthetic tests, metadata-only checks and
noise-only dry runs. **W9.8b, the real WP9 run, is NOT authorised. No real player-to-player distance,
neighbour list, ranking or similarity result was computed, inspected or written.** WP8 was not rerun; the
frozen WP6, WP7 and WP8 protocols, configs, code and results are unchanged (`git diff main` on them is
empty). PR #2 is untouched.

**Protocol:** `docs/wp9_exploratory_protocol_draft.md` v0.2 (APPROVED), Git blob
`4eaacce1a686a2411a7b10dc9438ae8a9798d294`, pinned in `configs/wp9_config.json`, which holds
`"execution_authorised": false`. WP9 is **exploratory and hypothesis-generating**: it cannot change, rescue or
replace the frozen WP8 verdict (C1 inconclusive, S5 = 0.988).

## 1. Files

| File | Purpose |
|---|---|
| `src/fpdna/retrieval/wp9.py` | Pure functions: arm labels (E2 global, E1\* within-player permutation), per-part tables, harmonised eligibility, per-part descriptives and home share, metadata match-sharing exposure, paired contrast, leave-one-team-out by group, jackknife of a difference, feature reliability by role, block-drop configs, overlap summaries, usability floor, bands, consensus shortlist |
| `scripts/run_wp9.py` | Runner: `--check` (metadata only), `--dryrun` (every half-level feature replaced by noise), `--execute` (guarded). Reuses `run_wp8.Scenario`, `context`, `population`, `interval_of`, `group_effects`, `explanation_block`, `clean`, `check_protocols`; `run_wp6.build_halves`, `odd_even`, `make_configs`, `column_name`, `NOISE`; `run_wp7.Ctx`, `half_width`; `wp7.gap_labels`, `matched_control_labels`; `validation.disjoint_minute_samples`, `within_strata`; `similarity.*`; `inference.ClusterBootstrap` **unchanged** |
| `configs/wp9_config.json` | Transcription of the protocol; protocol blob; scientific-configuration SHA-256; `execution_authorised: false` |
| `tests/test_wp9.py` | 50 synthetic tests (no dataset) |
| `scripts/wp9_noise_calibration.py` | Synthetic-only study of bootstrap and jackknife SE calibration under pure noise (section 5); writes to ignored `data/interim/wp9/` |
| `reports/wp9/wp9_report_template.md` | Reporting structure A-G (aggregate only) |
| `docs/wp9_implementation_notes.md` | This file |
| `docs/SESSION_HANDOFF.md`, `docs/research_log.md` | Proposed updates, **uncommitted**, for review |

No WP6/WP7/WP8 code, config, protocol or result was modified.

## 2. Fidelity to the approved protocol

| Protocol | Implementation |
|---|---|
| s2 population H | Single-team WP6 conservative profiles with >= 300 lower-bound regulation minutes in **every part of every arm** (`eligible_in_all` over the five `part_table`s; same rule as `W.qualifying`). One pool mask built once on H (`G_rw`: role x season width class, one candidate per person, self / same-person / teammate excluded) and used in every arm. Contrasts assert identical pool sizes and identical random-list benchmarks |
| s2 inference | The WP6/WP7/WP8 count matrix (98 teams, B = 2,000, seed 20261121); one set of resamples for every arm, so contrasts are per-query paired differences; full-deletion leave-one-team-out jackknife SE for every arm and contrast (overall and by role) |
| s3 E0 | `run_wp6.odd_even` (all matches) |
| s3 E1 | `wp7.matched_control_labels(gap)` (asserted to use exactly the E3 rows) |
| s3 E2 | Each **match** assigned globally to one part: a seeded draw over the sorted unique match ids (seed 20262001), applied to the E3 rows. Every match is in one part for every player (tested; metadata crossing = 0 exactly) |
| s3 E1\* | E2's labels permuted **within each player** over the E3 rows (seed 20262002), visiting rows in (profile, match) order so the result does not depend on row order. Per-player part sizes (in matches) equal E2's exactly (tested and checked on the metadata) |
| s3 E3 | `wp7.gap_labels` |
| s3 per-arm reporting | per-part minutes and matches, per-player imbalance (smaller part's share), home share per part, metadata match-sharing exposure (crossing B.2; meetings inside both parts; met at all) |
| s3 curve | `validation.disjoint_minute_samples`, 300 / 450 / 600 minutes per part, 5 seeded repeats each (seed `20262100 + target + repeat`), fixed sub-population of H with >= 1,200 mid-point minutes; pools fixed on it; repeats summarised as mean and range, never pooled; interval from the repeat-averaged per-query excess and the team bootstrap |
| s4 contrasts | Delta_exp E0-E1, Delta_time E1-E3, Delta_match E1\*-E2, Total E0-E3, Curve S5(600)-S5(300), plus the E1-E1\* date-alternation check; paired 95% intervals and jackknife SE, overall and by role; **no p-values** (`interval_summary`); wording "associated with" in the template |
| s5 D1 | per-column Spearman between parts within role (`within_strata`, >= 20 pairs), 23 columns x 3 roles x {E1, E3}, on the raw half-level values |
| s5 D2 | each of the 4 blocks left out (weights renormalised proportionally; equals WP6's X3 pattern for the location block, tested); change from the full model by role with paired intervals |
| s5 D3 | per-role exposure curve; per-part minutes, matches and on-ball action counts by role |
| s5 D4 | Z_loc and Z_team alignment (`alignment_values`), width-class change rate by role, S5 by role x season-width cell, {E1, E3} |
| s6 | k in {5, 10, 20} under E0, E1, E3 (mean c, share c >= 1 and >= 3, lambda; overall and by role); consensus shortlist under E1 and E3; stability and exposure bands; aggregate block-level explanation of E3 top-10 neighbours; player-level lists only in ignored `data/interim/wp9/` |
| s7 stop conditions | noise bound +-0.05 (dry run), H < 1,000 or a role < 100, pool < 20, E2 home share outside [0.4, 0.6], protocol blob or config hash mismatch, no recorded authorisation: all implemented |
| s9 usability floor | `usability_floor`: under E3, k = 10, a role meets the floor if >= 20% of its eligible queries have weighted c10 >= 3 (registered tie convention, tolerance 1e-9); numerator, denominator, share with team-bootstrap interval for every role, failing roles included; trigger = at least two of three roles; labelled an exploratory convention |

## 3. Safeguards

- **Authorisation guard first.** `main()` calls `guard_execute()` before `check_protocols()` and before any
  feature table is read; it refuses unless `execution_authorised` is true, an authorisation text naming
  `W9.8b` is recorded, the working tree is clean and no noise generator is active (tested, including that no
  data function is called before the guard).
- **Frozen configuration protected.** `check_protocols()` (all modes) verifies the WP9 protocol blob, the
  scientific-config SHA-256 (every key except the authorisation fields, so recording an authorisation later
  changes neither the transcription nor the hash), the frozen WP6/WP7/WP8 protocol blobs, the consistency of
  the inherited settings, and that the frozen WP8 guard is still closed (WP9 cannot be a back door to rerun
  WP8).
- **Noise mode.** `--check` and `--dryrun` put a seeded noise generator in `run_wp6.NOISE` before any
  half-level feature is built and assert that the half tables look like noise (`assert_noise_features`).
  Season-level metadata (role, team, league, minutes, season width class, match dates and home/away side) is
  real, as in WP8; nothing in the preparation is a real feature distance.
- **No identifiers in aggregates.** Before an aggregate is written, every key and string value is compared with
  the set of profile, player, team and match identifiers (`assert_no_identifiers`, tested). Player-level files
  (`dryrun_local.json`, `wp9_player_level_LOCAL_ONLY.json`) go to ignored `data/interim/wp9/`; the aggregate
  path `reports/wp9/wp9_results.json` is not ignored (tested with `git check-ignore`).
- **Bounded memory.** The largest dense objects are 1,117 x 1,117 matrices; scenario caches are released
  after use (block-drop embeddings are popped, curve scenarios are built one draw at a time); the runner
  logs memory at every step and stops above `FPDNA_MAX_COMMIT_MB`.
- **Provenance.** Git head and branch, clean-tree flag, blobs of every code, config and protocol file used,
  seeds, versions, command, a SHA-256 digest of the aggregate results, memory log and runtime.

## 4. Metadata-only check (`--check`; no distance computed)

Population H = **1,117** single-team profiles (DF 470, MD 433, FW 214; 98 teams): every H profile is also in
the WP8 C1 population (1,375) and in the WP8 gap population (1,350, recomputed exactly). Eligible alone: E0
1,436, E1 1,355, E1\* 1,175, E2 1,179, E3 1,350, so the global E2 assignment and its within-player
permutation drive the loss (1,350 to 1,117). All stop conditions clear (H >= 1,000, every role >= 100).
`G_rw` pools: 100-238 candidates (median 217; 1,116 candidates after dedup); no self, same-person or
teammate entry; every bootstrap resample non-empty. Per-arm exposure (metadata):

| Arm | Median min part 0 / 1 | Median smaller-part share (minutes) | Home share part 0 / 1 | Pool pairs that met | Crossing a part (B.2) | Meeting in both parts |
|---|---|---|---|---|---|---|
| E0 | 1,118 / 1,068 | 0.484 | 0.499 / 0.506 | 15.7% | 8.86% | 1.03% |
| E1 | 739 / 716 | 0.475 | 0.497 / 0.514 | 10.8% | 5.01% | 0.26% |
| E1\* | 765 / 630 | 0.415 | 0.501 / 0.510 | 10.8% | 5.83% | 0.22% |
| E2 | 769 / 630 | 0.417 | 0.507 / 0.501 | 10.8% | **0.00%** | 0.90% |
| E3 | 772 / 691 | 0.471 | 0.504 / 0.507 | 10.8% | 0.12% | 1.71% |

Two things the protocol asked to be **reported** and that matter for reading the future result: (1) E2 removes
the crossing exactly (0.00%) but not meetings inside both parts (0.90%); (2) the **match-sharing exposure of
E1 (5.0% crossing) and of E3 (0.12%) differ**, so Delta_time = E1 - E3 is also a contrast in crossing
exposure, as the protocol warned. E3's early and late thirds are nearly date-consistent across players, so
few matches cross. Exposure-curve feasibility: 1,085 H profiles have >= 1,200 mid-point minutes; 1,065
(DF 444, MD 417, FW 204) have a feasible pair of disjoint samples at every target and repeat.

## 5. Noise-only dry runs, synthetic expectations and what they showed

Two complete `--dryrun` executions of the final code (every half-level feature replaced by seeded
standard-normal noise; season-level metadata real): both `STAGE dryrun DONE`, exit 0, **identical result
digest** (`78bdd62a...`, final code), **190 s and 166 s** on the final code (about 6 minutes in the first pair, which ran alongside the test suite), **peak committed memory 1.46 GB**
(working set peak 0.85 GB; the protocol estimated under 15 min and under 2 GB).
An earlier pair of runs gave equal values but different digests: a wall-clock runtime had been placed
inside the hashed results (a **defect**, found by the comparison and fixed: runtime now lives only outside
the digest).

**Registered hard checks (stop conditions): all 14 pass.** Overall S5 of every arm is within 0.016 of 0
(E0 +0.002, E1 -0.016, E1\* +0.005, E2 +0.007, E3 +0.011); every overall contrast within 0.026 of 0
(Delta_exp +0.018, Delta_time -0.026, Delta_match -0.002, Total -0.008, E1-E1\* -0.021); exposure curve S5
-0.008 (300), -0.002 (450), -0.006 (600), curve contrast +0.001. The stop bound is +-0.05.

**Synthetic expectations per statistic (191 soft checks, 4 outside their expectation, all role-level interval checks):** each statistic was
given the value it should have under independent noise, not "zero" by default:

| Statistic | Expected under noise | Observed |
|---|---|---|
| S5, contrasts (overall) | 0, SD about 0.01 (arm) to 0.02 (contrast) | within +-0.026 |
| role-level S5, contrasts | consistent with 0 inside their own interval (about 5% miss) | 4 of the 30 role-level interval checks miss 0 (`S5` E2 DF, Delta_time FW, Total DF, Total MD) |
| D1 reliability | about 0, |rho| <= 4/sqrt(n_role - 1) | -0.15 to +0.15 over 138 values (n 214-470): all within bound |
| D2 block-drop change | about 0 | within the interval of 0 for all 8 |
| D4 Z_loc | AG about 0, S5^Z about 0 | AG +0.002 / -0.012, S5^Z -0.001 |
| D4 Z_team | AG about 0; S5^Z consistent with 0 with a **wide** interval (about 98 independent team vectors per half; bootstrap SE about 0.05) | AG +0.007, S5^Z +0.050 (E1, interval -0.05 to 0.16) and +0.004 (E3) |
| width-class change rate | about 0.5 (C4 is independent noise per part) | 0.48-0.52 |
| E2 crossing | exactly 0 (metadata) | 0.000 |
| usability share (c10 >= 3, E3) | the **role-specific** random-list share (hypergeometric; small pools give a larger share) | DF 1.9% (reference 0.6%), MD 0.7% (0.8%), FW 5.6% (5.3%); no role meets 20%; trigger false |

Two expectations were **wrong in my first draft and corrected before this record** (not hidden): (i) the
usability reference was computed over all roles, so forwards (smaller pools, random-list share about 5%)
looked 4 SD high; the reference is now per role and is also written to the results for the real run; (ii)
Z_team S5^Z was expected to be "structurally positive" (identical team vectors tie lists), but under
`G_rw` pools the excess is negligible and its sampling noise is large, so the check is "interval contains 0".
These corrections changed a check, not any registered statistic.

**Technical finding: the full-deletion jackknife SE is about twice the bootstrap SE under pure noise.**
Per arm the jackknife/bootstrap SE ratio is 1.9-2.3 on the dry run. `scripts/wp9_noise_calibration.py`
(synthetic features on the real pool structure; 60 replicates) shows which is calibrated: empirical SD of S5
across replicates 0.0116; mean bootstrap SE 0.0106 (**0.92 times** the SD); mean jackknife SE 0.0233 (6
replicates; **2.0 times** the SD). So the team bootstrap is calibrated for the query-side sampling noise
here, and the delete-one-team jackknife of a non-smooth top-k overlap overstates it by about a factor of two
even when nothing but noise is present. Consequence: the jackknife SE is read in WP9 as a conservative
marker, not a calibrated interval. This is a **synthetic, technical** observation about the diagnostic only.
Noise features have no hubness, team structure or shared-match dependence, so it says nothing about real
coverage. **No WP8 result, text or interpretation is reinterpreted or changed**; whether the WP8 ratio
means anything is not addressed here and would need its own review.

## 6. Methodological ambiguities and decisions NOT in the protocol (flagged; none changes a registered statistic)

**Audit classification of the five decisions flagged for review (2026-11-22). None is a material deviation;
none is promoted to a protocol requirement.**

| | Decision | Class | Reasoning and limitation |
|---|---|---|---|
| A | Samples reach *at least* 300/450/600 minutes | Faithful implementation detail | The protocol prescribes `validation.disjoint_minute_samples`, which reaches the target at the last match. "Exactly" cannot be met with whole matches. Limitation: realised minutes per part are a little above target (up to about one match), so the curve x-axis is nominal. |
| B | 20 of 1,085 profiles (1.8%) leave the curve population | Descriptive addition, disclosed (not material) | The protocol says the >= 1,200-minute sub-population makes all targets feasible; with the registered sampler 20 profiles are infeasible for some seeded draw. Keeping them would make the 15 sample sets cover different profiles, breaking the fixed population. The rule uses only the registered seeds and minutes, never outcomes. Limitation: the population depends on the seeds; it is reported with the dropped count. If you prefer another rule (for example profiles feasible at 600 only), it is a one-line change before the run. |
| C | D4 under E1 and E3; Z_exp omitted | Arms: descriptive addition. Z_exp: faithful | The protocol's D4 names Z_team and Z_loc only, and D1/D2 name E1 and E3; D4's arms are unspecified. Z_exp (WP8 comparator) is simply not listed. |
| D | Stability bands (c10 < 1, 1 to < 3, >= 3) and exposure tertile bands | Descriptive addition | The protocol requires "a per-query stability band" and "the exposure band" without definitions. Bands feed only aggregate count tables; they do not enter the usability floor, any contrast or any decision. The cut at 3 mirrors the floor. |
| E | Shortlist reported as weighted c10 and as a plain count | Descriptive addition | The floor and its trigger use only the registered weighted c10 (>= 3, tolerance 1e-9). The plain count (boundary-tied candidates count whole) is an extra description. |

`scripts/wp9_noise_calibration.py` is a **technical validation** tool, not a scientific experiment: it uses
only synthetic standard-normal features on the real pool metadata, tests no hypothesis about players, is
not part of `--execute`, is not referenced by any decision rule, and writes only to ignored
`data/interim/wp9/`. Its single output (SE calibration under noise) informs how the jackknife SE is labelled.

Other decisions:

1. **"Exactly 300/450/600 minutes" per sample.** `disjoint_minute_samples` returns match sets that *reach* the
   target (the last match overshoots). Also, a profile with >= 1,200 minutes can fail to fill the second
   sample when the first overshoots (20 of 1,085 here). The curve population is therefore the H profiles with
   >= 1,200 mid-point minutes **and** a feasible pair of samples at every target and repeat (1,065);
   the 20 are reported as dropped. The protocol's phrase "so all targets are feasible" does not hold exactly.
2. **Minutes column for the curve.** The sampler and the >= 1,200 rule use `minutes_mid__regulation` (the
   sampler's own column); H eligibility uses lower-bound minutes as registered.
3. **Arms for D4.** The protocol names {E1, E3} for D1 and D2 but not for D4; D4 is run under {E1, E3}.
   D4 omits Z_exp (WP8's third comparator): the protocol lists only Z_team and Z_loc, and Z_exp would
   compute distances between real players on real exposure metadata even in a dry run.
4. **On-ball action counts** use `act__regulation` (the registered action count of the feature set).
5. **Consensus shortlist size.** "Candidates in the top-10 in both parts" is reported twice: the weighted
   c10 (registered tie convention, fractional at boundary ties; this is what the usability floor uses) and
   the count of candidates with positive weight in both lists (boundary ties count whole).
6. **Stability and exposure bands** are not defined in the protocol: stability = c10 < 1 (low), 1 to < 3
   (moderate), >= 3 (stable; 3 is the floor); exposure = tertile of the smaller E3 part's lower-bound
   minutes over H. Aggregate counts only; the per-query labels stay local.
7. **Block-level explanation.** The aggregate version uses the existing `neighbour_contrast` on the E3 top-10
   lists (it sums per-column contributions with `decompose`'s logic); per-query `decompose` output is not
   written (it would be player-level; the protocol keeps examples private).
8. **Role-level contrasts and jackknife.** The protocol lists contrasts "per-query paired" and by role in the
   reporting rule; contrasts and their jackknife SE are computed overall and for each role (the role
   jackknife deletes a team from the queries and from every pool, then averages the role's queries).
9. **`C1`-like E0 vs WP8.** E0 on H is not identical to WP8's C1: H adds the >= 300 minutes rule to every other
   arm's parts; here H is a subset of the C1 population (1,117 of 1,375), so E0's S5 is a different number.
10. **Noise tolerance by level.** The +-0.05 stop bound is applied to overall arm S5, overall contrasts, the
    overall curve S5 and the curve contrast. Role-level values have larger sampling noise (about 0.04 for
    forwards) so they are checked against their own interval, as soft, reported checks.
11. **Jackknife versus bootstrap standard error (technical finding, section 5).** The full-deletion
    jackknife SE is about twice the empirical SD of S5 under pure noise, while the bootstrap SE matches it.
    The protocol requires both to be reported; the template says how to read them
    (jackknife = conservative marker). Synthetic and technical only; no WP8 result is reinterpreted.
12. **Home/away side** comes from the raw match files (`team_matches.side`, metadata); the player-match table
    has no home flag.

## 7. What a noise dry run cannot show

Noise features have no candidate popularity, no real team structure, no shared-match dependence, no real
role differences in reliability and no real width-class behaviour. The dry run checks code paths,
determinism, null behaviour (each statistic against its own synthetic expectation), identifier hygiene and
resources, **not** any hypothesis. The match-sharing exposure, home shares, part sizes and curve feasibility
are real metadata and are the same in every mode.

## 8. Technical validation summary

- **Tests:** 50 new synthetic tests in `tests/test_wp9.py` (no dataset): E0-E3 labels, E2 global match
  assignment and match-disjointness, E1\* per-player part-size preservation and row-order independence, E1/E3
  identical rows, five-arm determinism and seed sensitivity, per-part tables by hand, harmonised eligibility
  (every part of every arm, inclusive boundary, absent profiles, empty input), identical gallery membership
  (shared pool mask, identical random-list benchmark asserted in the contrasts), identity and teammate
  exclusions (inherited, asserted in the pool report), match-sharing diagnostics by hand and by construction
  (E2 crossing 0), paired contrasts and the bootstrap toy, jackknife of a difference, leave-one-team-out by
  role against a manual loop and WP8's `loto_full_deletion`, feature reliability by role, block-drop weights
  (equal to WP6's X3 pattern), weighted c10 and the usability-floor denominators (exact 20% boundary, 2.9999999999
  tolerance, empty and failing roles, one-of-three trigger), bands, consensus sizes with fractional ties,
  random-list references, noise expectations (pure noise S5 about 0; team-mean vectors), the synthetic-
  expectation stop logic, the exposure-curve sampler (disjoint, reaches target, seeded), execution guard
  (not authorised, text must name W9.8b, clean tree, no noise, no data loaded before the guard), pinned
  protocol blob and scientific hash (changes are caught), stop conditions, identifier-free aggregates,
  ignored player-level paths.
- **Full suite:** 272 passed (222 existing + 50 new), about 9 minutes locally; the new tests alone take about 6 seconds.
- **Lint:** `ruff check .` clean.
- **Frozen files:** `git diff main` on `run_wp6.py`, `run_wp7.py`, `run_wp8.py`, `similarity.py`, `wp7.py`,
  the three configs, the Phase 3 protocol, the WP9 protocol and `reports/phase3` is empty.
- **Resources:** `--check` 41-48 s, peak committed 0.92 GB; `--dryrun` about 6 minutes, peak committed 1.46 GB.

## 9. Real-run steps (separate authorisation, W9.8b)

1. Diogo reviews this implementation, authorises a commit, push and PR (separately), and gives the W9.8b
   authorisation in chat. Optionally resolves section 6.
2. In its own commit, set `"execution_authorised": true`, fill `"execution_authorisation"` with the
   authorisation text (it must name `W9.8b`) and the date; change no other field (the scientific hash covers
   everything else). Commit everything else first: the tree must be clean.
3. `$env:FPDNA_MAX_COMMIT_MB = "4000"` then `python -u scripts/run_wp9.py --execute`.
4. Success = `STAGE execute DONE` plus a logged Python exit code 0. Aggregates go to
   `reports/wp9/wp9_results.json`; player-level files to `data/interim/wp9/` (ignored). Expected: about 6-7
   minutes and about 1.5 GB committed memory.
5. After the run, restore `execution_authorised` to false in a commit that records the run (as for WP8), then
   fill `reports/wp9/wp9_report_template.md` into `reports/wp9/wp9_exploratory.md` from the JSON without
   changing the method. Do not rerun without separate approval.
