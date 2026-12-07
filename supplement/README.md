# Supplementary archive

Supplement for the demonstration paper. Every number reported in the
paper is traceable to a file here. No user turns from the evaluation artifact
are included, and no repository history, identifying URL, or local path is
included. No prompt text is included. The records identify each prompt by its
SHA-256 hash.

## Contents

| Path | What it is |
| --- | --- |
| `frozen/split-manifest.json` | The frozen split manifest. Row counts per split, protected population sizes, scenario and label distributions, and the seed prompt hash. Backs Section 4.1. |
| `runs/<condition>.json` | The ten model run records. Final metrics, deltas against the seed prompt, search statistics, guard veto accounting, and every regressed row id. Back Tables 1 and 2. |
| `proposals/<condition>.jsonl` | One line per guarded proposal with its parent and candidate minibatch scores and its outcome. No prompt text. Backs the parentheses and the Overrode GEPA column of Table 2. |
| `replay/minibatch-admissions.json` | The parent and candidate minibatch scores for each of the 45 candidates the five unguarded runs admitted, taken from GEPA's run log and keyed by prompt hash. No prompt text. Backs the vectors in Appendix B, Table 3. |
| `replay/floor-replay-chain.json` | Complete offline replay of all 45 candidates admitted by unguarded GEPA across the five seeds, plus the seed prompt as a control. Backs Appendix B, Tables 3 and 4, and the post hoc column of Table 1 at seeds 3 and 4, whose winners are `baseline-seed3-c3` and `baseline-seed4-c1`. |
| `replay/floor-replay-winners.json` | Replay of the unguarded winners at seeds 0 to 2 against the same floor. Backs the post hoc column of Table 1 at those seeds. |

## Conditions

`h1-probe` is the unguarded baseline at search seed 0. `baseline-seed1` to
`baseline-seed4` are the same condition at seeds 1 to 4. `guarded-seed0` to
`guarded-seed4` are the guarded condition at the same five seeds. Both
conditions share the drawn search rows, the seed prompt, the metric
call budget, both models, the splits, and the scorer. Only the acceptance rule
differs.

## Reading a run record

`metrics` holds the reported test rates and `seed_metrics` the same rates for
the seed prompt, so `deltas` is the difference. `protected_regressions` counts
protected cases lost against the seed prompt and lists their row ids by check.
In guarded records, `guard` accounts for every proposal: `proposals` equals
`vetoed_subsample` plus `vetoed_by_base` plus `vetoed_floor` plus `accepted`.

## Known gaps

`prompt_source_url` in the split manifest is withheld. The source of the seed
prompt is not part of this release.

Python and PyTorch versions are recorded in eight of the ten run records and
absent from two, so runtime equivalence across all ten is not fully documented.
