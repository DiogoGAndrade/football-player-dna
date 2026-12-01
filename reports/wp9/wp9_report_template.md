# WP9 exploratory reliability diagnostics: results report (TEMPLATE; no results yet)

**Status:** template only. It is filled from `reports/wp9/wp9_results.json` after the separately authorised
run (gate item W9.8b, **not authorised**), without changing the method. Every number below comes from that
file; none exists yet. **Protocol:** `docs/wp9_exploratory_protocol_draft.md` v0.2 (blob `4eaacce`).

**Exploratory and hypothesis-generating.** The Wyscout 2017/18 data, the WP7 R2 results and the WP8 results
have all informed these questions, so nothing here is confirmatory. **Nothing here can change, rescue or
replace the frozen WP8 verdict (C1 INCONCLUSIVE, S5 = 0.988, threshold S5 > 1.0).** One season, one provider,
style not quality.

## Language rules (fixed before running)
- Never "significant", "confirms", "proves", "p-value", "causes", "explains", "decomposition" or "validated".
  Use "associated with", "differs by", "is consistent with", "interval". Intervals are descriptive.
- Contrasts are **separate paired contrasts**, not an additive decomposition. E1\* against E2 is a **design
  contrast**, not a causally isolated estimate of shared-match dependence.
- |Δ| < 0.10 is called "small" (protocol section 7). It is a reading aid, not a test.
- Every arm, contrast, role, k and table below is reported, whatever its direction. No subset is singled out
  after seeing results. Roles that fail the usability floor are reported in full.
- Committed outputs contain aggregates only: no player, profile, match or team identifiers, and no neighbour
  lists. Player-level files stay in ignored `data/interim/wp9/`.

## 0. Run record
Git head, branch, file blobs, seeds, command, runtime, peak memory (from the results file); protocol blob and
scientific-configuration hash; stop-condition table (all clear / which fired); the harmonised population H
(n, by role, teams), eligibility by arm alone, overlap with the WP8 C1 population (1,375) and the WP8 gap
population (1,350); pool sizes (one mask for every arm), identity checks (self, same person, teammate: none).

## A. Temporal-separation contrasts
Table **arms × role** (E0, E1, E1\*, E2, E3): S5 with 95% team-bootstrap interval, jackknife SE, mean shared
neighbours c5, share with c5 ≥ 1 and ≥ 2 against the hypergeometric values; the random-list benchmark is
identical across arms (same pools).

Table **contrasts** (overall and by role; estimate, 95% paired interval, jackknife SE):

| Label | Contrast | Reading (never causal) | What stays confounded |
|---|---|---|---|
| Δ_time | E1 − E3 | Temporal separation at identical rows (WP7 ADD-1 design) | Player change, coach or role change, opposition schedule, season phase, form, injuries; **and any difference in match-sharing exposure (see C)** |
| Δ_exp | E0 − E1 | Less exposure per part, middle third removed | Which matches remain |
| Total | E0 − E3 | Harmonised version of the WP8 0.988 → 0.513 | all of the above |

*Date-alternation check:* E1 − E1\* (reported only as a check of date alternation against random assignment).

## B. Exposure-related measurement reliability
Exposure curve (300, 450, 600 minutes per part; 5 repeats): S5 mean and range of repeats overall and by role
(never pooled as independent); the repeat-averaged interval; curve contrast S5(600) − S5(300) with paired
interval and jackknife SE. Denominators: curve population n by role, profiles dropped for an infeasible
sample, pool sizes. Per-arm per-part minutes and match counts, and per-player imbalance. Limits: curve
population (≥ 1,200 minutes) differs from H; random samples are not date-ordered; no extrapolation beyond
600 minutes per part.

## C. Shared-match design contrasts
Metadata exposure per arm (share of non-teammate pool pairs with a match crossing parts, with meetings inside
both parts, that met at all) and the home share per part for every arm. Contrast Δ_match = E1\* − E2 with
interval and jackknife SE. Reading: E2 removes the crossing (exactly 0 by construction) but **not** meetings
inside both parts; assignment procedures may differ in other properties (match mix, home share, temporal
spread); direction unknown. **Not** a causally identified effect of shared-match dependence.

## D. Defender-specific descriptive diagnostics
- **D1** feature reliability across parts, 23 columns × 3 roles × {E1, E3} (Spearman, raw half-level values).
- **D2** S5 with each of the 4 blocks left out (weights renormalised), as change from the full model by role,
  {E1, E3}.
- **D3** per-role exposure curve (section B), per-part minutes and on-ball action counts by role.
- **D4** Z_loc and Z_team alignment by role, width-class change rate between parts by role, S5 by role × width
  cell (central against wide defenders), {E1, E3}.
Descriptive only; no new representation; no feature is selected or removed. These can motivate a future,
separately preregistered representation question, never a WP9 change.

## E. Candidate shortlist stability (practical usability)
- k ∈ {5, 10, 20} under E0, E1, E3: mean shared neighbours, share with ≥ 1 and ≥ 3 shared, λ, overall and by
  role.
- Consensus shortlist (top-10 in both parts) size distribution under E1 and E3, share with ≥ 3.
- Stability band (c10 under E3: low < 1, moderate 1 to < 3, stable ≥ 3) by exposure band (tertiles of the
  smaller part's minutes), counts by role; block-level explanation of E3 top-10 neighbours (aggregate).
- **Usability floor (approved X = 20%, exploratory convention, not a confirmatory test and not proof that
  neighbours have similar playing styles):**

| Role | Eligible queries in H | c10 ≥ 3 (E3) | Share [95% interval] | Meets floor (≥ 20%) |
|---|---|---|---|---|
| DF | | | | |
| MD | | | | |
| FW | | | | |

Operational trigger: at least two of the three roles meet the floor → a separate expert-evaluation
feasibility pilot is only *considered*. If not met, every diagnostic is still reported and interpreted.
Caveat: a real shortlist would use all of a player's matches; part-level overlap understates full-season
stability.

## F. Remaining confounding and statistical uncertainty
- The team-cluster bootstrap ignores candidate-side and shared-match dependence, so its coverage is
  uncalibrated and intervals are descriptive. Report the jackknife SE next to every interval and read it as
  a conservative marker: under synthetic noise it was about twice the empirical SD of S5 while the bootstrap
  SE matched it (`docs/wp9_implementation_notes.md`, section 5). No WP8 result is reinterpreted.
- Temporal contrasts are confounded with player change, coaching, deployment, opposition, form, injuries and
  season phase. The harmonised population H depends on the seeded E2 assignment.
- Role-level and cell-level values are post hoc, unadjusted for multiplicity, with small strata.
- Which interpretation pattern applies (protocol sections 7 and 9: exposure-dominated, time-dominated,
  neither) is stated as **guidance for the next planning decision**, not as a verdict.

## G. What cannot be concluded about genuine playing-style similarity
Reproducibility of a neighbourhood across parts of one season is not evidence that neighbours play alike as
experts mean it. Nothing here concerns quality, other seasons, other providers, other leagues or prospective
use. Whether neighbours are recognisably similar is untested (a human-evaluation pilot would need its own
protocol, consent, data handling, authorisation and explicit query sampling to avoid selection bias).
