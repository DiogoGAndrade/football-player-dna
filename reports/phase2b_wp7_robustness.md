# Phase 2b (WP7): robustness of identity retrieval: results

**Run:** 2026-11-17, branch `wp7/execution-r1-r4`, code head `406d707`. **Protocol:**
[`docs/phase2b_robustness_protocol.md`](../docs/phase2b_robustness_protocol.md) (Gate 3, blob `389b513`,
verified at start), deviations DEV-1 and DEV-2, additions ADD-1, ADD-2 and the reporting additions
ADD-3 ([notes](../docs/phase2b_implementation_notes.md)). **Aggregates:**
[`phase2b/wp7_results.json`](phase2b/wp7_results.json). No per-query data is stored. R5 and the World
Cup build were **not** run. **The R1/R2 questions were chosen after seeing WP6; WP7 was designed to
challenge it.**

```bash
FPDNA_MAX_COMMIT_MB=4000 python -u scripts/run_wp7.py --execute
```

## 1. Execution

| Item | Value |
|---|---|
| Authorisation | G3.7 for R1-R4, 2026-11-17; flag changed false to true in its own commit (`configs/wp7_config.json`: only `execution_authorised` and a note field) |
| Tests | 154 passed before any change; **159 passed** at the end; ruff clean |
| Seeds | bootstrap 20261121 (98 teams, B = 2,000); R4 splits 20261200 + k; R4 samples 20261300 + k |
| Resources | `STAGE execute DONE`, Python exit 0, 103 s, peak committed memory 1.03 GB (ceiling 4 GB) |
| Provenance | code and configuration blobs, library versions and command are inside `wp7_results.json` |

**Order of work and one defect.** Noise dry run, then a first `--execute`. In that first run the ADD-2
zero-filled variant had 1,311 profiles instead of the 1,259 registered at Stage 0: **multi-team
profiles (empty mask) were wrongly zero-filled** (implementation notes 3b). It was fixed, tested and
the experiment re-run once. All other values were **bit-identical** between the two runs (checked);
only the descriptive ADD-2 line changed (ν 0.591 to 0.647). R1's primary analysis, R2 and the verdicts
never depended on it. The first output is kept outside Git. No scientific parameter changed after
seeing results.

## 2. Preregistered verdicts (Holm on {R1, R2}, δ_min = 0.10)

| Module | Verdict | ν (95% CI) | One-sided lower bound | Raw p | Holm-adjusted p |
|---|---|---|---|---|---|
| **R1** deployment-matched | **Robust** | **0.792** (0.765 to 0.820) | 0.769 | 0.0005 | 0.001 (rejected) |
| **R2** gap split | **Robust** | **0.636** (0.606 to 0.664) | 0.611 | 0.0005 | 0.001 (rejected) |

H0: ν ≤ 0; H1: ν > 0 (one-sided), team-cluster bootstrap (98 teams, B = 2,000). The raw p = 0.0005
(1/2,001) is the bootstrap's floor (no resample at or below zero), not an exact probability; the
Holm-adjusted value is the raw p times 2. Both reject at α/2 = 0.025 and both one-sided lower bounds
exceed 0.10.

**How to read ν across this report.** ν is normalised by each analysis's own null, so values are
comparable only when population, gallery, representation and null all match. R1 (0.792) uses the
non-location representation in team × role × width cells (null H(m)/m). Do **not** read differences
between R1/R2 and WP6's ν (0.859, whole-team gallery, team-and-role-informed null W0) as losses of
individual signal; such comparisons are descriptive only.

## 3. R1: within team, same role, same width class, non-location features (X3)

Primary definition (DEV-1, reference-half widths): **1,151 queries, 98 teams** (DF 551, MD 443, FW 157).
**Estimand: players whose width class is stable across halves.**

| | Primary (DEV-1) | Season definition (registered; sensitivity) | ADD-2 zero-filled (descriptive) |
|---|---|---|---|
| Queries | 1,151 | 1,266 | 1,259 (108 zero-filled) |
| MRR / null | 0.920 / 0.617 | 0.922 / 0.617 | 0.847 / 0.567 |
| Top-1 / null | 85.3% / 35.0% | 85.7% / 35.0% | not computed |
| Top-5 / null | 100% / 99.9% | 100% / 99.8% | not computed |
| Δ (95% CI) | 0.304 (0.291, 0.316) | 0.306 (0.294, 0.317) | 0.280 |
| **ν (95% CI)** | **0.792** (0.765, 0.820) | 0.797 (0.773, 0.822) | **0.647** (0.618, 0.678) |

Top-5 is uninformative: galleries have at most 6 members, so chance is already 99.9%.

**By candidate-gallery size** (each stratum against its own exact null):

| Gallery | n | MRR | null | ν (95% CI) |
|---|---|---|---|---|
| 2 | 360 | 0.961 | 0.730 | 0.855 (0.809, 0.896) |
| 3 | 399 | 0.901 | 0.612 | 0.744 (0.691, 0.796) |
| 4 | 321 | 0.902 | 0.531 | 0.790 (0.734, 0.844) |
| 5+ | 71 | 0.909 | 0.452 | 0.833 (0.738, 0.923) |

There is no monotone gradient, so the result is not an artefact of small galleries. **By role:**
DF 551, ν 0.657 (0.607, 0.706); MD 443, 0.923; FW 157, 0.909. **Defenders are clearly the weakest**;
forwards and midfielders are near ceiling (forward galleries are mostly pairs).

**Other representations in the same cells (descriptive; same 1,151 queries, same galleries, same
null, so only the representation differs).** The WP6 representation *with location* (called
`primary` in the JSON; not to be confused with "R1 primary", which is the DEV-1 definition) gives ν
0.876 (0.853, 0.899); the same without C5 (side-blind) 0.838 (0.813, 0.863). Relative to the
non-location 0.792: the location block adds 0.084, location without side 0.046, so side (C5) adds
about 0.038. These contrasts are unregistered and have no interval of their own.

**Selection check (ADD-3, post hoc, descriptive).** Does keeping only stable-width players favour easy
cases? This uses a **different setting**: the WP6 representation with location, the WP6 whole-team
gallery (median 14 candidates) and WP6's team-and-role-informed null W0 (mean 0.44), so its ν is **not
comparable** with R1's 0.792 or 0.876. Inside the R1 population ν is 0.862 (0.840, 0.883), n 1,151;
single-team queries outside it 0.843 (0.783, 0.895), n 224. There is no sign that the selection
flatters WP6's result, though the excluded group is small and its interval wide. The ADD-2 lower bound
(0.647) is the more conservative reading for R1 and also exceeds 0.10 comfortably.

## 4. R2: early third against late third (middle excluded)

**1,402 profiles, 1,350 single-team queries, 98 teams** (overlap with WP6: 1,383; median minutes
early/late 718/629).

| | Gap (confirmatory) | Matched-exposure control (ADD-1) | WP6 primary (odd/even) |
|---|---|---|---|
| Within-team MRR / W0 | 0.805 / 0.465 | 0.864 / 0.465 | 0.924 / 0.460 |
| Within-team top-1 / top-5 | 69.3% / 95.6% | 78.1% / 97.8% | 87.2% / 99.4% |
| Δ₁ (95% CI) | 0.340 (0.324, 0.356) | 0.399 (0.384, 0.414) | 0.464 |
| **ν (95% CI)** | **0.636** (0.606, 0.664) | 0.746 (0.718, 0.774) | 0.859 |
| Full-gallery MRR | 0.294 | 0.436 | 0.590 |
| Full top-1 / top-5 | 20.2% / 38.3% | 33.3% / 55.2% | 48.4% / 71.9% |
| Δ₂ (95% CI) | 0.280 (0.249, 0.311) | 0.422 (0.392, 0.451) | 0.576 |

**What the matched-exposure comparison identifies.** The control uses the same early and late matches,
re-assigned alternately, so exposure is matched (not exactly per part) and only the temporal
arrangement differs. The paired difference gap minus control in Δ₁ is **−0.059 (−0.073, −0.045)**: a
**temporal-separation contrast**, the penalty for having the two parts separated by months instead of
interleaved. It bundles real changes in a player's behaviour with changes in context over the season
(coach, form, fixtures, role, squad), so it is **not** an estimate of player drift and supports no
causal claim. The step from WP6 to the control (about −0.065 in Δ₁; full-gallery MRR 0.590 to 0.436)
reflects fewer matches per part but also a different population (300 against 450 minutes), threshold
and split, so it is indicative only. Full-gallery MRR then falls to 0.294 with the gap. Both steps are
of comparable magnitude (descriptive); reduced per-part reliability is a substantial part of the
drop, as the protocol warned.

By league (descriptive): within-team ν 0.59 (Germany, Italy) to 0.71 (Spain); full MRR 0.25 to 0.32.
For orientation only, WP6's team-and-role oracle was 0.451 on another population; the gap result
(0.294) was not compared with an oracle computed on this population, so no conclusion about reliance
on team and role is drawn from it.

## 5. R3: team-mean diagnostic (descriptive)

Every teammate gets the identical full team vector. MRR **0.122**; **team top-1 accuracy 93.7%**
(chance about 1%). The team oracle B3 (0.2255) assumes teammates are ordered at random, which gives
H(n)/n. R3 ties all teammates and uses mid-ranks, so even perfect team identification yields only
2/(n + 1) per query: **0.128** on average (counted from the real team sizes, no distances). The
observed 0.122 is therefore about 95% of that ceiling, consistent with 93.7% team accuracy; the bound
0.2255 is respected but is not tight for this construction and must not be read as an efficiency.
Caveat: the same players sit in both halves' team means, so 93.7% mixes team style with squad
composition and is not an independent measure of team style.

## 6. R4: selection stability (descriptive; 20 league-stratified splits, DEV-2)

**Selection frequency over 20 splits (screen ≥ 0.7 on group A):** every Gate 1 feature except B6 and B7
was selected in all 20 splits; **B6 in 17, B7 in 8**; the three candidates Gate 1 excluded
(**A4, B5, D4) never**. The selected set equals Gate 1 in 7 of 20 splits; mean Jaccard 0.967.

| Group B (about 700 profiles) | Gate 1 representation | Group-A-selected | Group A (Gate 1) |
|---|---|---|---|
| ν mean (range) | 0.854 (0.836, 0.873) | 0.852 (0.839, 0.866) | 0.861 (0.843, 0.874) |
| Full MRR mean | 0.655 | 0.656 | 0.664 |
| Within-team MRR mean | 0.921 | 0.920 | 0.925 |

Selected minus Gate 1 on B: ν −0.002 (−0.011 to +0.003). B minus A: −0.007 (−0.034 to +0.030).
**The screen is stable, and selecting on half the teams costs nothing measurable on the other half.**
Limitations: Gate 1 already saw all teams (this tests the screen, not Gate 1's own optimism); the
screen had only 410 to 434 eligible players per group; the groups are separated by team but share
league, season and provider; C3 depends on all players in a match; DEV-2 removed players who changed
team across groups.

## 7. Evidence on team, positional and deployment confounding

- **Deployment:** with location removed, same role and width class, and galleries of 2 to 6, ν is still
  0.79. Adding the location block raises it to 0.88 and side (C5) alone accounts for about 0.04
  (descriptive contrasts). WP6's worry (location alone 0.845) is therefore not the whole story, but R1's
  null knows only width, not depth or side, and coach-assigned role is not separable.
- **Position:** defenders are the weakest in R1 (ν 0.66); forwards and midfielders are near ceiling.
- **Team:** the features find the team 94% of the time (R3), partly through squad composition. WP6
  showed that team and role carry much of full-gallery identification (B5 0.451 against 0.590).
- **Time and exposure:** both reduce retrieval by comparable amounts (R2, descriptive); the
  temporal-separation contrast is not a causal estimate of drift.
- "Team shapes player" and "team selects player" remain inseparable.

## 8. Strongest limitations

1. One season, one provider: no generalisation to new seasons or leagues.
2. R1's estimand is stable-width players (about 84% of single-team queries), and widths come from the
   same C4 data; the zero-filled bound (0.647) is the conservative view.
3. R1 galleries are tiny (median 3): high chance levels and wide intervals for rare sizes.
4. Features were selected on the same players; R4 tests only the stability of the screen.
5. R2's thirds have about 300 or more minutes; reliability falls with exposure, so gap results mix
   drift and noise.
6. The WP7 tests were chosen after WP6. The bar ν ≥ 0.10 is lenient and every analysis cleared it by
   a wide margin, so the verdicts say little about how *good* the representation is.
7. **Identity retrieval is not similarity between different players and says nothing about quality.**

## 9. Conclusion

Both preregistered modules are **robust**. Non-location features identify a player among same-role,
same-width teammates (R1), and identity persists across a multi-month gap with a penalty relative to
interleaved matches (R2). Differences in ν between WP6 and WP7 are **not** like-for-like (different
representation, gallery, null and population) and are descriptive, not measured losses of signal. The
result remains within one season and one provider: it supports stable individual identity
information, not generalisation across teams, leagues or seasons, and not similarity between different
players. WP6's conclusions remain credible **as stated** (internal consistency only).
