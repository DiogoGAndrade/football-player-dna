# WP7 Stage 0: feasibility (descriptive)

**Run:** 2026-11-16. **Protocol:** [`docs/phase2b_robustness_protocol.md`](../docs/phase2b_robustness_protocol.md)
(Gate 3; blob `389b513`). **Counts, exposures, cell sizes and missingness only: no distance,
retrieval score or similarity was computed.** Aggregates:
[`phase2b_stage0/stage0.json`](phase2b_stage0/stage0.json) (no player, profile or team identifiers).

```bash
python -u scripts/run_wp7.py --stage0
```

`STAGE stage0 DONE`, logged Python exit code 0, 4 s, peak committed memory 0.93 GB.

## R1: deployment cells (team × coarse role × width class)

**Season definition** (registered in the protocol; a **sensitivity analysis** after DEV-1): season C4
against the role median over the 1,492 conservative profiles, on the 1,375 single-team WP6 profiles:

| | Value |
|---|---|
| Cells | 552 |
| Cell sizes | 1: **109**, 2: 174, 3: 179, 4: 71, 5: 17, 6: 2 |
| Valid queries (cell ≥ 2) | **1,266** (DF 575, MD 504, FW 187), in 98 teams |
| Excluded (singletons) | 109: **FW 81**, MD 27, DF 1 |
| Gallery size per valid query | median 3 (range 2–6) |
| By role × width | DF 289 / 286, MD 258 / 246, FW 94 / 93 (central / wide) |
| By league | England 268, France 256, Germany 222, Italy 251, Spain 269 |

The size of every cell, by league × role × width, is in the JSON.

**Reference-half definition** (**primary after DEV-1**, decided 2026-11-16 before any result):
thresholds and gallery classes from the reference half only; the query's class from its query half:

| | 0 → 1 | 1 → 0 |
|---|---|---|
| Queries whose width class differs between halves (unscorable) | 97 | 104 |
| Valid queries | 1,176 | 1,180 |
| Valid in both directions | **1,151** (DF 551, MD 443, FW 157) | |

Season and half classes agree for 96.5% / 95.6% of profiles.

**Why the populations differ (audit, counts only):** 116 lost and 1 gained. 96 profiles change width
class between halves (mostly near the threshold: 62% within 2 units of the role median of C4,
against 7% of stable profiles); 20 have a stable class but a reference-half cell below 2.
**R1's primary estimand is therefore players with a stable width class.** The ADD-2 zero-filled
lower bound covers 1,259 profiles (1,151 + 108 with a zero-filled direction).

**What conditioning on width class means:** the null already knows team, coarse role and whether
the player plays centrally or wide. Retrieval must then separate teammates of the same role and
width (for example two centre-backs, or a left-back and a right-back) using only action mix,
passing and volume. Depth and side are **not** controlled. Small galleries (median 3) give high
chance values (H(2)/2 = 0.75), which ν normalises.

## R2: gap split (early third against late third)

| | Value |
|---|---|
| Qualifying (≥ 300 lower-bound minutes in each part) | **1,402** of 1,492 (DF 569, MD 549, FW 284) |
| Excluded / uncertain (fail on the lower bound, pass on the upper) | 90 / 22 |
| Single-team (within-team test) | 1,350 |
| Overlap with the WP6 population | 1,383 |
| Rows: early / late / middle (excluded) | 14,152 / 12,597 / 12,816 |
| Early minutes: median (5th percentile) | 718 (409) |
| Late minutes: median (5th percentile) | 629 (333) |
| Matches per part: median early / late | 10 / 9 (minimum 4 / 4) |
| Missing primary feature values | **0** (gap and control) |

- **Disjointness verified:** each row has one label; middle rows never enter either part or the
  control.
- **Late parts are shorter by construction** (late share of minutes 0.39–0.50, median 0.47): the
  early part includes the row that crosses one third.
- **Matched-exposure control** (same early and late matches, re-assigned alternately by date):
  part minutes median 683 / 644 against the gap's 718 / 629. 18 profiles have a control part below
  300 minutes (exposure is matched on the same matches, not exactly per part).

## R3: team-only diagnostic

98 teams in each half; 12–19 qualifying profiles per half-team (median 14.5).

## R4: selection stability

- 20 league-stratified splits, **reproducible** (same assignment on regeneration; SHA-1 of the
  assignment in the JSON).
- Each split: 49 / 49 teams (England, France, Italy, Spain 10 each in group A; Germany 9).
- **DEV-2:** profiles with matches at teams in both groups are excluded from that split: 25–34
  conservative profiles per split.
- After exclusion: qualifying profiles 686–710 in group A and 692–712 in group B.
- **Profiles eligible for the reliability screen in group A** (≥ 1,800 minutes): **410–434**, about
  half the 825 used in Phase 1.2b. The screen will be noisier than Gate 1's.

## Technical dry run (noise features)

The full R1–R4 pipeline was run once with every feature replaced by noise (output in
`data/interim/phase2b/dryrun.json`, not committed): R1 ν = −0.01 (95% CI −0.04 to 0.02), R2
within-team MRR 0.227 against within-team chance 0.235, R3 team accuracy 1.2% (chance about 1%) with
the team-oracle bound respected, R4 selected no feature. Peak committed memory 1.04 GB; 104 s.
