# WP10 expert pilot: status report (aggregate only; results withheld pending authorisation)

**Status: the three evaluator response files were analysed privately. No outcome figure is published here.
The model has no published human validation.** Aggregate results will be added only after the study
coordinator authorises them.

## Question
Do three independent football evaluators judge the model's nearest neighbour more similar in playing style
to a query player than three kinds of comparator? Registered as an exploratory pilot, not validation.

## Data, model and method
Wyscout 2017/18 public event data (CC BY 4.0), five European leagues; the frozen primary representation on
the full season; 1,117 outfield single-club profiles. Registered design
(`docs/wp10_pilot_final_design.md`): 18 seeded queries, 54 items, three comparator conditions, three
evaluators, independently randomised offline questionnaires, answers left / right / cannot judge. The
method, thresholds, items and comparators were not changed after the responses arrived.

One registration inconsistency was found at analysis time: the design document states at least 2 judgeable
ratings per item for model agreement, while `configs/wp10_config.json` states 3. The configuration was not
changed; every item has three ratings, so no result depends on it.

## Response files and provenance
Three files were received. All passed the technical checks (schema, design version, package identity, item
set and order, checksum, displayed players, value ranges, correspondence with the private key).

- **Provenance record.** On 2026-12-01 the study coordinator stated explicitly that the three files were
  completed by three different real football experts, individually and independently, and not by generated
  or scripted means. An earlier answer given on 2026-11-27 ("demonstration or generated") conflicts with
  this and is superseded by it; the conflict is kept in the record.
- **What can be established technically.** The files are well formed and consistent with the private key.
  They cannot show who completed them or whether the evaluators consulted one another: the checksum is
  public and non-cryptographic.
- **Unusual similarity, reported openly.** Several answers that are personal to an evaluator, in
  particular familiarity with each individual player, coincide across the three files to a degree that
  independent judgement would not normally produce. No questionnaire default, export artefact or shared
  widget explains it, and other fields differ between the files, so simple copying of one file is not
  indicated. Fabrication is not alleged and no evidence of it was found. The pattern could reflect shared
  knowledge, a shared source or joint completion; if so, the effective number of independent evaluators is
  smaller than three and the results do not generalise to other evaluators. This limitation stays attached
  to any later result. Input fingerprints and the detailed examination are kept locally.

## Engineering changes made at analysis time
- The analysis marks its status according to the provenance the coordinator attests, raises a flag when
  familiarity is identical player by player across all evaluators, records input fingerprints, and refuses
  to write public aggregates while a flag is raised. This was added after the files arrived and changes no
  registered estimate or threshold. Raising no flag would not prove provenance.
- A defect that left the leave-one-rater-out preference share empty was fixed, with a regression test.

## Limitations
Exploratory by design: three evaluators, 18 queries, a repeated model neighbour within each query, no
team-strength or reputation control, one season, one provider. Even with fully independent evaluators it
could not validate the model.

## Conclusions so far
- The instrument, packaging, validation and analysis pipeline work end to end on the real response files.
- No result is published. The WP8 verdict (inconclusive) is unchanged; WP9 remains exploratory.

## Reproducibility
`scripts/wp10_build.py`, `scripts/wp10_make_packages.py`, `scripts/wp10_analyse.py` (see
`docs/wp10_pilot_operations.md`). Items, the key, packages, responses and detailed results are private and
ignored by Git; nothing player-level or participant-level is in the repository.
