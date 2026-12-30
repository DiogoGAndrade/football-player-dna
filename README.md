# Football Player DNA

[![CI](https://github.com/DiogoGAndrade/football-player-dna/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/DiogoGAndrade/football-player-dna/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-5c5a54)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-5c5a54)

**[Synthetic demo](https://football-player-dna.pages.dev)** · [Case study](https://diogo-andrade-portfolio.dcsgandrade.workers.dev/projects/football-player-dna/) · [Method](docs/phase3_similarity_protocol.md)

| | |
|---|---|
| **Problem** | Similar-player lists are easy to produce and rarely tested. |
| **Solution** | A style representation frozen before any neighbour list was inspected, then tested for consistency and stability. |
| **Result** | Players were recognisable from the other half of the season (ν = 0.86, preregistered). The preregistered test of neighbour-list stability was **inconclusive**. |
| **Research data** | Real: public Wyscout event data for 2017/18, five leagues, 1,117 player profiles. |
| **Demo data** | **Synthetic: 60 invented players.** Nothing in the demo is a research result. |

**Which players play alike?** An exploratory data-science study of playing-style similarity in men's
football, built on public 2017/18 event data from five European leagues, with a small interactive
application that lets you search a player, see the players with the closest style, and inspect *why*.

It measures **how** players play, not how good they are. Output is a rank of stylistically close
players, never a single score and never "as good as". All data is historical (2017/18); nothing here is a
current scouting assessment.

![The app in demo mode: an invented player, their closest invented profiles and the breakdown by feature group](docs/img/app_demo.png)

*Demo mode (`--demo`). Every player, club and value in this screenshot is invented to illustrate the
interface; none of it is a result.* A narrow-screen view is in [`docs/img/app_demo_mobile.jpg`](docs/img/app_demo_mobile.jpg).

## Research question

Given a player's on-ball actions in a season, can we build a representation of playing **style** such that
(1) it is internally consistent (a player is recognised from other matches), (2) a player's nearest
neighbours are reproducible across halves of the season, and (3) the resulting similarities can be
explained in football terms? The programme was run as a sequence of work packages, each with its question,
protocol and report, and negative or inconclusive results are reported as such.

## Status: a completed exploratory research prototype

The engineering and the experiments are complete. The scientific claim is deliberately modest: the
representation is **internally consistent** and its neighbour lists are **clearly better than random but
only partly stable**. Whether players the model calls similar really play alike in an expert's judgement is
**not established**, and there is **no published human validation**.

| Stage | Question | Outcome | Report |
|---|---|---|---|
| Phases 0 to 1.3 | Data audit, exposure, style features, context | Implemented (descriptive) | [audit](reports/phase0_data_audit.md), [foundation](reports/phase1_1_data_foundation.md), [exposure](reports/phase1_2a_exposure_quality.md), [features](reports/phase1_2b_style_features.md), [context](reports/phase1_3_context_evaluation.md), [decisions](reports/phase1_3_decision_memo.md) |
| WP6 (preregistered) | Is a player recognised from the other half of the season? | Internal consistency **supported** (ν = 0.86) | [WP6](reports/phase2_wp6_identity_retrieval.md) |
| WP7 (questions chosen after WP6) | Does that survive stricter matching and a time gap? | **Robust** on both tests (ν = 0.79 and 0.64; not comparable like-for-like with WP6) | [WP7](reports/phase2b_wp7_robustness.md) |
| WP8 Tier 1 (preregistered) | Do a player's nearest neighbours recur across halves of the season? | **Inconclusive**: S₅ = 0.988 (95% interval 0.919 to 1.062) against a threshold of 1.0; clearly above random lists | [WP8](reports/phase3/wp8_tier1_results.md) |
| WP9 (exploratory) | How stable is a shortlist between the early and late third? | At least 3 of 10 candidates recur (weighted count) for 18.9% of defenders, 39.5% of midfielders and 62.1% of forwards | [WP9](reports/wp9/wp9_exploratory.md) |
| WP10 (exploratory expert pilot) | Do human evaluators prefer the model's neighbours to comparators? | **Not published.** Three evaluator response files were analysed privately; results are withheld and unresolved questions about the independence of the evaluators remain | [closure](docs/wp10_closure_report.md) |

**What this does not show:** that the similarities hold across leagues, seasons or data providers; that an
expert would agree they play alike; or anything about player quality. It is not a scouting tool, and the
model must not be described as independently validated.

## Data and coverage

**Wyscout public soccer match event dataset** (Pappalardo & Massucco, 2019), CC BY 4.0: all matches of the
2017/18 Premier League, La Liga, Bundesliga, Serie A and Ligue 1 (the dataset also contains the 2018 World Cup
and Euro 2016, which are not in the application's population).

- The model population is **1,117 outfield, single-club profiles** (470 defenders, 433 midfielders, 214
  forwards; 98 clubs; England 229, France 242, Germany 197, Italy 230, Spain 219) meeting the minutes rule of
  the final analyses. Goalkeepers and players who changed club in the season are excluded.
- Minutes are reconstructed from lineups and substitutions and carried as **intervals** (lower and upper
  bounds) rather than assumed exact; see the [audit](reports/phase0_data_audit.md).

## Method in brief

1. **Audit and foundation.** Event checksums and counts verified against the data paper; a rule register
   for every event rule; time-base guard; player-match and profile tables.
2. **Feature engineering** ([`docs/feature_spec.md`](docs/feature_spec.md)). Per-90 and share features from
   open-play actions in four blocks: **action mix**, **passing style** (computed among non-cross passes
   where a destination is required), **pitch location** (folded 3 × 2 grid) and **action volume**.
   Features are defined to describe style, not outcome: attempted actions are counted whether or not they
   succeeded, so accuracy (performance) does not leak into style.
3. **Frozen similarity representation.** 23 primary columns in four blocks with equal 25% block weights;
   within-role rank standardisation; block-weighted Euclidean distance; candidates restricted to the same
   position and width class, excluding teammates. Frozen before any neighbour list was inspected
   ([`docs/phase3_similarity_protocol.md`](docs/phase3_similarity_protocol.md)).
4. **Explainable comparison.** For any pair, the distance is split by feature block and compared with the
   typical distance between two same-position players: "more alike than usual" or "less" per block, with the
   block's share of the total distance.
5. **Reproducibility and reliability experiments.** WP6 and WP7 (identity retrieval and robustness), WP8
   (preregistered neighbourhood reproducibility across halves; inconclusive), WP9 (stability of shortlists
   across the season, by role). Each reported with intervals and with its limitations.

## The application

A single self-contained HTML page (no server, no network requests, no tracking, no external fonts or
libraries). It offers:

- player search with league and position filters (keyboard and screen-reader friendly);
- the 10 closest players under the frozen full-season model, shown as **ranks**, never a score;
- side-by-side comparison of any two same-position players, with the feature-block breakdown;
- the candidate pool stated per player (same position and width, other clubs);
- a per-player **reliability band** (stable, moderate, unstable) from the WP9 stability results;
- season and dataset context, an explicit "style is not quality" notice, and English and Portuguese text.

```bash
.venv/Scripts/python scripts/run_app.py --demo          # invented players; works on a fresh checkout
.venv/Scripts/python scripts/wp10_build.py --no-items   # real data: needs the local Wyscout data
.venv/Scripts/python scripts/run_app.py                 # serves http://127.0.0.1:8765/ (local only)
```

A static bundle for hosting (page plus security headers and a data notice) is built with
`scripts/build_site.py`; see [`docs/deployment.md`](docs/deployment.md).

## Install and reproduce

Requires Python 3.11 or later.

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python -m pip install -c constraints.txt -e ".[dev]"
```

```bash
.venv/Scripts/python scripts/download_data.py
```

```bash
.venv/Scripts/python scripts/run_audit.py
```

```bash
.venv/Scripts/python scripts/build_phase1_1.py
```

On macOS or Linux use `.venv/bin/python`. `constraints.txt` pins the versions the tests were last verified
with. The download is about 80 MB compressed and 960 MB extracted and is verified against the size and MD5
that Figshare publishes. Later phases have one script each (`scripts/run_wp6.py` to `scripts/run_wp9.py`).

## Tests and CI

| Tier | Needs the dataset? | Runs in CI? | Command |
|---|---|---|---|
| Unit and repository-hygiene tests (synthetic fixtures, ignore rules, static-site checks) | No | Yes | `pytest -m "not data"` |
| Data-integration checks (checksums, counts against the paper, referential integrity, minutes) | Yes, in `data/raw/` | No | `pytest -m data` |

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs `ruff` and the first tier on every push and
pull request, so the Wyscout files are never downloaded there.

## Limitations

- One season (2017/18), one provider, five leagues; no goalkeepers, no team or tactical context, no video.
- Style, not quality: there is no ability rating, and ranks should not be read as a measure of how good a
  player is or as a replacement recommendation.
- Neighbour lists are only partly stable across the season (WP8 inconclusive, WP9 lower for defenders), so
  fine rank differences should not be interpreted.
- Minutes are estimated from lineups and substitutions and carried as intervals.
- No published human validation. An exploratory expert pilot was run, but its results are withheld and are
  not used anywhere in this repository or the application.

## Data sources, licensing and attribution

- **Code:** [MIT](LICENSE), copyright 2026 Diogo Andrade.
- **Data:** the Wyscout public event dataset is **not** covered by the MIT licence. It is licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) by its authors; the licence was re-checked on
  the Figshare record on 2026-12-01. Raw data is never committed. Derived outputs state that the data has
  been transformed and that the figures are not Wyscout's. Details and the suggested credit line:
  [`docs/data_provenance.md`](docs/data_provenance.md).
- Pappalardo, L. & Massucco, E. (2019), *Soccer match event dataset*, Figshare,
  [doi:10.6084/m9.figshare.c.4415000](https://doi.org/10.6084/m9.figshare.c.4415000). Cite also: Pappalardo,
  L., Cintia, P., Rossi, A. et al., A public data set of spatio-temporal match events in soccer
  competitions, *Scientific Data* 6, 236 (2019), [doi:10.1038/s41597-019-0247-7](https://doi.org/10.1038/s41597-019-0247-7).
- No player photographs, club logos, videos or other third-party media are used.

## Repository layout

```
src/fpdna/data/        manifest, verified download, JSON loaders
src/fpdna/audit/       minutes reconstruction and the Phase 0 audit checks
src/fpdna/foundation/  rule register, event rules, time base, player-match and profile builders
src/fpdna/features/    feature definitions, counts, validation, team context
src/fpdna/app/         the single-page application and the static-site builder
src/fpdna/pilot/       WP10 pilot instrument and analysis (private data stays outside Git)
scripts/               one script per phase; run_app.py and build_site.py for the application
tests/                 unit, repository-hygiene and data-integration tests
docs/                  research plan, protocols, data provenance, deployment, release checklist
reports/               phase reports and aggregate results (no player-level rows)
```

## About this repository

This is the public release of a private research repository, which keeps the full working record. Commit hashes, branch names and pull-request numbers mentioned in `docs/` and `reports/` refer to that private history and do not resolve here. The public demo uses **60 invented players**; the research (WP6 to WP9) was run on the real 2017/18 data, which is not redistributed here.

## Author

Diogo Andrade
