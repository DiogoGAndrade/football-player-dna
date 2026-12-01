# Research plan

**Project:** Football Player DNA (working title)
**Question:** Which players play alike, and does that hold across leagues?
**Framing:** "Plays like" never means "is as good as". This is a style study on historical data
(2017/18), not a current scouting assessment.

The full proposal is in the portfolio repository, at `docs/proposals/football-player-dna.md`
(branch `docs/football-player-dna-proposal`, commit `56a9357`). This page summarises it, with the
changes Phase 0 evidence calls for.

## Phases

| Phase | Goal | Status |
|---|---|---|
| 0 | Data feasibility and integrity audit | **Done**, see [`reports/phase0_data_audit.md`](../reports/phase0_data_audit.md) |
| 1 | Canonical tables, cleaning rules, a pre-registered feature specification, descriptive features and their validation | **1.1, 1.2a, 1.2b done** (see the reports in [`reports/`](../reports/)). **1.3 context evaluation implemented**, decisions pending ([`phase1_3_decision_memo.md`](../reports/phase1_3_decision_memo.md)). Thresholds not listed as approved in [`research_log.md`](research_log.md) remain proposals. |
| 2 | Split-half identity-retrieval validation (features were built in Phase 1.2b) | Gate 1 decided and ratified (2026-11-13). Protocol [`phase2_identity_retrieval_protocol.md`](phase2_identity_retrieval_protocol.md) (revision 2) approved at Gate 2 (2026-11-15). **WP6 run 2026-11-15: internal consistency supported** ([`phase2_wp6_identity_retrieval.md`](../reports/phase2_wp6_identity_retrieval.md)); this does not validate similarity between different players. WP7 robustness protocol ([`phase2b_robustness_protocol.md`](phase2b_robustness_protocol.md)) approved at Gate 3 (2026-11-16); not yet run. |
| 3 | Similarity with uncertainty, team-adjusted view, league-signal test | Not started |
| 4 | Explainability and visual outputs | Not started |

No phase after 0 starts without the author's approval.

## Scope adopted from Phase 0 evidence

- **Similarity population:** the five domestic leagues of 2017/18. The World Cup 2018 and Euro 2016
  differ in season, team type and tagging scheme (see the audit), so they stay out of the similarity
  space.
- **Unit:** player × league × season. Minutes are summed across teams within a league. A player who
  appears in two leagues gives two separate profiles, which are never pooled.
- **Outfield players only.** Goalkeeper event locations are placeholders in this data.
- **Minutes:** nominal minutes (periods capped at 45 or 15) for per-90 rates. Actual minutes, which
  include stoppage time, are kept for sensitivity checks.
- **Position groups:** the static `role` label (GK/DF/MD/FW) is too coarse to use alone. Groups will
  be refined from event locations, as the proposal planned.

## Questions (no results assumed)

1. Can a player be recognised from half a season of their own actions, and how many minutes does
   that take?
2. How much of a player's profile is really their team's style?
3. Do the leagues have detectable stylistic signatures within a position?
4. How often is a player's closest match in another league, compared with chance?

## Pre-registration rule

Minute thresholds, feature lists, the share of variance kept and the validation metrics are fixed
and written down before any similarity result is looked at.
