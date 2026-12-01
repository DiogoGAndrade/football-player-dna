# Phase 1.3: Context evaluation (descriptive)

**Scope:** [`docs/phase1_3_scope.md`](../docs/phase1_3_scope.md), approved 2026-11-13. Work packages
WP1–WP4. **Nothing here is adopted.** Every variant is computed in memory; the feature table is
unchanged. No similarity, distances between players, clustering, embeddings or rankings.

**Run:**

```bash
python -u scripts/analyze_phase1_3.py
```

- Output: [`phase1_3/report.json`](phase1_3/report.json) (aggregates only). Seed 20261113.
- Inputs: Phase 1.2b tables only (`data/processed/profile_features.parquet`,
  `data/interim/phase1_2b/`); events are never loaded.
- Runtime 3.4 minutes, peak committed memory 0.9 GB. Success marked by `STAGE analyze DONE` and a
  logged Python exit code of 0.
- **Reproduction check:** the script first recomputes the Phase 1.2b team ICCs (raw and
  possession-scaled, for A1, A5, B8, D1, B1, B3, D2, D3) and stops if any differs by more than
  0.001. All reproduced.

**Declared settings:** conservative eligibility at 900 regulation minutes (1,492 profiles; 1,436
single-team), regulation basis, coarse role (DF/MD/FW). The permissive scenario and the actual basis
are reported as checks.

**Deviations from the scope draft (recorded, not hidden):**
1. **Leave-one-out team means use teammates of any role**, on role-centred values, not teammates of
   the same role. Team × role groups are too small: a minimum of 5 same-role teammates would drop
   most forwards. With all roles, every profile has 11 to 18 teammates (median 14, 98 teams), so the proposed
   minimum of 5 is never binding.
2. **Possession is weighted by each profile's own minutes in each team-match**, not the team's season
   mean used in Phase 1.2b. The Phase 1.2b version is reproduced exactly as a check; the two give
   similar results (D1 on-ball scaling: ICC 0.067 against 0.06).
3. **The positional-uncertainty measure was changed before the report was written.** The first
   version (location outside the role's central 90%) flags about 10% per dimension by construction,
   so it carried no information. It was replaced by the nearest-role measure in section 5.

## 1. Team context (WP1)

**Variants** (all within coarse role):
- **V0 raw**: as in Phase 1.2b.
- **V1 possession-scaled** (family D only): rate × (0.5 / p)^k, or (0.5 / (1 − p))^k for defensive
  rates, k = 1 (proposed T23) or 0.5 (dampened). Section 2.
- **V2 team-centred**: role-centred value minus the leave-one-out mean of teammates.
- **V3 team-centred, location-adjusted**: as V2, after regressing on team-relative depth and width
  (C3, C4 and their squares).

**Columns:**
- **Team ICC**: share of variance explained by the team, within role (single-team profiles).
- **Reliability**: the disjoint 900-minute sample reliability within role (mean of 5 repeats), the
  most direct stability measure from Phase 1.2b.
- **Rank kept**: within-role Spearman of the variant with the raw value.
- **Variance removed**: share of the within-role variance the variant takes out.
- **Removed, explained by**: R² of the removed component on the profile's team possession, and on
  its role and location (C3, C4, squares).

| Feature | Variant | Team ICC | Reliability | Rank kept | Variance removed | Removed explained by: possession / role + location |
|---|---|---|---|---|---|---|
| **A1 pass share** | raw | **0.32** | 0.87 | — | — | — |
| | V2 | (−0.07)* | 0.82 | 0.76 | 27% | **0.76** / 0.02 |
| | V3 | (−0.07)* | 0.79 | 0.59 | 48% | 0.38 / 0.61 |
| **A5 defensive share** | raw | **0.44** | 0.80 | — | — | — |
| | V2 | (−0.07)* | **0.67** | 0.72 | 40% | **0.82** / 0.03 |
| | V3 | (−0.07)* | **0.64** | 0.67 | 48% | 0.75 / 0.04 |
| **B8 head-pass share** | raw | **0.34** | 0.79 | — | — | — |
| | V2 | (−0.07)* | 0.70 | 0.63 | 29% | 0.53 / 0.02 |
| | V3 | (−0.07)* | 0.69 | 0.53 | 34% | 0.39 / 0.33 |
| **D1 actions per 90** | raw | **0.43** | 0.85 | — | — | — |
| | V1 on-ball, k = 1 | **0.07** | **0.83** | **0.90** | — | 0.74 / 0.01 |
| | V1 pass share, k = 1 | 0.04 | 0.79 | 0.62 | — | 0.88 / 0.00 |
| | V2 | (−0.07)* | 0.76 | 0.74 | 39% | **0.86** / 0.02 |
| | V3 | (−0.07)* | 0.75 | 0.68 | 40% | 0.71 / 0.27 |
| B1 forward share | raw | 0.11 | 0.79 | — | — | — |
| | V2 | (−0.07)* | 0.79 | 0.89 | 4% | 0.57 / 0.03 |
| | V3 | (−0.07)* | 0.68 | 0.65 | 45% | 0.18 / 0.63 |
| B3 high-pass share | raw | 0.20 | 0.81 | — | — | — |
| | V2 | (−0.07)* | 0.80 | 0.82 | 14% | 0.66 / 0.02 |
| | V3 | (−0.07)* | 0.77 | 0.71 | 33% | 0.43 / 0.30 |
| D2 defensive actions per 90 (control) | raw | 0.07 | 0.76 | — | — | — |
| | V1 on-ball, k = 1 | 0.03 | 0.75 | 0.87 | — | 0.94 / 0.02 |
| | V1 pass share, k = 1 | **0.22** | 0.76 | 0.70 | — | 0.92 / 0.01 |
| | V2 | (−0.07)* | 0.75 | 0.91 | 1% | 0.46 / 0.03 |

\* After leave-one-out centring the ICC is about −1/(number of teammates) **by construction**. It is
not evidence that the team effect has gone and is shown in brackets only for completeness.

**What this shows:**
- **The team effect is mostly a possession effect.** For A1, A5 and D1, 76% to 86% of what
  team-centring removes is explained by the team's possession share. Role and location explain
  almost none of it (R² ≤ 0.03).
- **Team-centring is costly.** It removes 27% to 40% of the within-role variance of A1, A5, B8 and D1
  and lowers reliability. **A5 falls from 0.80 to 0.67, below 0.7.** B8 falls to 0.70.
- **For D1, possession scaling does better than team-centring:** on-ball scaling lowers the team ICC
  from 0.43 to 0.07, keeps reliability (0.85 to 0.83) and keeps 90% of the ranking. Team-centring
  keeps only 74% of the ranking and drops reliability to 0.76.
- **Location adjustment (V3) mostly removes position, not team.** For A1 and B1 most of what V3
  removes is explained by role and location (R² 0.61 and 0.63). B1's Phase 1.2b location-view team
  ICC (0.26) therefore reflects how location residuals behave, not a large team effect in the raw
  feature: raw team-centring removes only 4% of B1's variance.
- **Team-centring is also an implicit league correction.** Because every team belongs to one league,
  centring on teammates removes league differences entirely: the league mean range falls from
  0.12–0.53 SD to ≤ 0.003 SD (V2) or ≤ 0.03 SD (V3) for every feature. That would make the cross-league question
  (research plan, question 3) unanswerable for these features. Possession scaling does **not** do this
  (D1 league range 0.23 SD raw, 0.30 scaled).
- **Checks:** under the permissive scenario and on the actual basis, every raw ICC changes by ≤ 0.008.

**Team movers (exploratory, not inferential).** 56 conservative profiles played for two teams in
the same league. For players with enough minutes at each, the change in the player's value was
compared with the change in the two teams' means:

| Minutes at each team | Players | A1 | A5 | B8 | D1 | B1 | B3 | D2 |
|---|---|---|---|---|---|---|---|---|
| ≥ 300 | 30 | +0.30 | **+0.58** | +0.34 | +0.46 | −0.23 | +0.44 | +0.47 |
| ≥ 450 | 21 | +0.48 | **+0.73** | +0.42 | +0.42 | −0.35 | +0.34 | +0.52 |
| ≥ 600 | 14 | +0.61 | **+0.73** | +0.24 | +0.23 | −0.12 | +0.50 | +0.54 |

(Spearman of the player's change against the team-mean change.)

The direction is consistent: players who move to a team with a higher defensive share tend to do
more defending. That fits "the team shapes the player" more than "players were selected for fit",
but with 14 to 30 non-random moves it is **a hint, not evidence**. B1 moves the other way, and has no
team effect to explain.

## 2. Possession estimate (WP2)

**The two estimates differ mainly in spread.** At team-season level, pass share has SD 0.073 (range
0.39–0.73); on-ball share has SD 0.043 (range 0.44–0.65). They rank teams the same (Spearman 0.998).
So the implied scaling factors differ by a factor of about two:

| Estimate | Own-possession factor (team-season) | Opponent-possession factor |
|---|---|---|
| Pass share | 0.68 – 1.29 | 0.81 – **1.88** |
| On-ball share | 0.77 – 1.15 | 0.89 – 1.43 |

**Proposed criteria** (not approved): scaling is unacceptable for a feature if it **raises** the team
ICC or lowers odd/even reliability by more than 0.02.

| Feature | Raw ICC | Pass share k = 1 | Pass share k = 0.5 | On-ball k = 1 | On-ball k = 0.5 |
|---|---|---|---|---|---|
| D1 actions | 0.43 | 0.04 ✗ (reliability −0.05) | 0.13 ✓ | **0.07 ✓** | 0.25 ✓ |
| D2 defensive actions | 0.07 | **0.22 ✗** | 0.02 ✓ | 0.03 ✓ | 0.01 ✓ |
| D3 aerial duels | 0.07 | 0.02 ✗ (reliability −0.02) | 0.03 ✓ | 0.03 ✓ | 0.05 ✓ |
| D4 shots | 0.08 | 0.02 ✓ | 0.03 ✓ | 0.02 ✓ | 0.05 ✓ |
| D5 take-ons | −0.01 | 0.01 ✗ | −0.02 ✓ | −0.02 ✓ | −0.02 ✓ |
| D6 crosses | −0.02 | −0.03 ✓ | −0.03 ✓ | −0.03 ✓ | −0.03 ✓ |
| D2 duel-free | 0.05 | 0.07 ✗ | −0.01 ✓ | −0.01 ✓ | 0.00 ✓ |

- **On-ball share at k = 1 meets the proposed criteria for every family-D feature. Pass share at
  k = 1 fails for five of seven.**
- **The D2 over-correction is a scale effect:** dampening pass-share scaling to k = 0.5 removes it
  (0.22 → 0.02), which is close to what on-ball scaling does at k = 1.
- Only **D1** has a team effect worth treating (0.43). Every other family-D feature is ≤ 0.08 raw.

## 3. Redundancy (WP3)

Within-role feature-to-feature Spearman, conservative profiles. **This compares features, never
players.** Pairs at |ρ| ≥ 0.8 (proposed flag):

| Pair | ρ (regulation) | ρ (actual) | Note |
|---|---|---|---|
| B4 cross share ~ D6 crosses per 90 | **0.95** | 0.95 | share and rate of the same action |
| A6 aerial share ~ D3 aerial duels per 90 | **0.94** | 0.94 | same |
| A2 take-on share ~ D5 take-ons per 90 | **0.93** | 0.93 | same |
| A4 shot share ~ D4 shots per 90 | **0.93** | 0.92 | same; both already unstable |
| B2 long share ~ B3 high-pass share | 0.83 | 0.83 | different definitions (distance against trajectory) |

- No other pair reaches 0.8. A5 ~ D2 is 0.71 and A1 ~ D1 0.53, so the share and the volume
  carry different information there.
- Duel definition (Phase 1.2b, confirmed): D2 against its duel-free version 0.65; A5 0.86; A1 0.82.
- The four share/rate pairs would double-weight the same behaviour in any later representation.

## 4. Minutes threshold without survivorship (WP4)

Phase 1.2b's reliability curve used whichever players could fill two samples at each level, so the
longer samples contained only high-minute players. Here the curve is recomputed on **one fixed set**:
the 359 outfield profiles with ≥ 2,500 minutes (DF 161, MD 132, FW 66), at every level. Disjoint
samples, within role, mean of 5 repeats.

| Sample | Median reliability (22 features) | 95% interval of the median | ≥ 0.7 | ≥ 0.8 | Phase 1.2b median (unfixed) |
|---|---|---|---|---|---|
| 300 min | 0.61 | 0.57–0.64 | 6 | 1 | 0.60 |
| 450 min | 0.66 | 0.63–0.70 | 9 | 5 | 0.68 |
| 600 min | 0.72 | 0.71–0.76 | 14 | 6 | 0.735 |
| **900 min** | **0.79** | **0.77–0.82** | **19** | **11** | 0.80 |
| 1,200 min | 0.82 | 0.81–0.85 | 19 | 16 | 0.83 |

(The interval is a bootstrap over profiles on the first repeat.)

- **Survivorship did not drive the Phase 1.2b curve:** the fixed-set medians are within 0.02 of the
  unfixed ones at every level.
- **900 minutes stays the defensible reference:** going to 1,200 adds no feature to the ≥ 0.7 group;
  600 loses five.
- Below 0.7 at 900 on the fixed set: **A4 0.59, D4 0.55, B5 0.62.** Borderline: B7 0.70, B6 0.72.
- Caveat: the fixed set is high-minute players only, so it says how fast reliability grows, not
  how reliable a 900-minute player is. Phase 1.2b's figure (0.80) remains the estimate for that.

## 5. Positional uncertainty (WP4)

How well does the static coarse role describe where a player actually plays? For each conservative
profile, the coarse role whose **median team-relative depth (C3)** is closest to the player's own
depth was found. This is a descriptive count, **not** a new label. Role medians: DF −14.0, MD +2.6,
FW +16.9.

| Listed role | Nearest by depth: DF | MD | FW | Share nearer another role |
|---|---|---|---|---|
| DF (598) | 433 | **164** | 1 | 27.6% |
| MD (581) | 53 | 367 | **161** | 36.8% |
| FW (313) | 0 | 14 | 299 | 4.5% |

- **26% of profiles (393) sit nearer another role's typical depth.** The main groups are defenders
  who play as high as midfielders (164, presumably full-backs and wing-backs) and midfielders who
  play as high as forwards (161, presumably wide and attacking midfielders).
- By league: 18% in Italy, 27% to 30% elsewhere.
- Depth alone is used here; width would separate full-backs from centre-backs but cannot fix a
  wrong role label.
- **Implication:** within-role statistics mix different positions. That is acceptable for
  stability measures (Phase 1.2b showed the location-residual view gives similar results), but the
  coarse role should not be used as a hard boundary for comparisons. This repeats the Phase 1.2b
  conclusion with a number attached; it does not justify a taxonomy.

## 6. Limitations

1. **One season.** Team effects cannot be split into "team shapes player" and "team signs player".
   The movers analysis is a hint only.
2. **Possession estimates are event-share proxies**, not time in possession.
3. **Team-centring and league effects are confounded** (section 1): any team-relative view also
   removes league differences.
4. **Single-team profiles only** in the ICC and team-centring (1,436 of 1,492).
5. **The fixed-set curve** describes high-minute players.
6. **Coarse role** remains the only categorical stratification; 26% of profiles sit nearer another
   role's depth.
7. **Every threshold used here** (the leave-one-out minimum of 5, the 0.8 redundancy flag, the
   possession criteria) is a proposal, not an approved value.

**Decisions are not made here.** The options and recommendations are in
[`phase1_3_decision_memo.md`](phase1_3_decision_memo.md).
