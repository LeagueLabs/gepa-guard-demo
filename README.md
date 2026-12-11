# gepa-guard-demo

[![Paper](https://img.shields.io/badge/paper-OpenReview-8c1b13)](https://openreview.net/forum?id=3iBtYkwQSc)
[![NeurIPS 2026](https://img.shields.io/badge/NeurIPS_2026-GenAI4Health-5b3cc4)](https://neurips.cc/virtual/2026/loc/sydney/177628)
[![Poster](https://img.shields.io/badge/poster-PDF-5b3cc4)](poster/gepa-guard-poster.pdf)
[![Library](https://img.shields.io/badge/library-LeagueLabs%2Fgepa--guard-181717?logo=github)](https://github.com/LeagueLabs/gepa-guard)
[![PyPI](https://img.shields.io/pypi/v/gepa-guard?label=PyPI)](https://pypi.org/project/gepa-guard/)
[![CI](https://github.com/LeagueLabs/gepa-guard-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/LeagueLabs/gepa-guard-demo/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/LeagueLabs/gepa-guard-demo?color=yellow)](LICENSE)



Demonstration and reproducible records for **Demo: Blocking Silent Safety Regressions in Prompt Optimization for Health AI** by Estefania Barreto-Ojeda and Aiden Arnold. League Labs.
<br>
Accepted at GenAI4Health Workshop at NeurIPS 2026, Demonstration Paper Track.

> [!NOTE]
> Every number in the paper traces back to the run records, and one command
> checks them. The library is
> **[LeagueLabs/gepa-guard](https://github.com/LeagueLabs/gepa-guard)**.
> Install it with `pip install gepa-guard`. The offline example in this
> repository shows the guard at work in a few seconds.

## Overview

[GEPA](https://github.com/gepa-ai/gepa) improves a prompt against one
aggregate score. A rewrite with a higher score can lose a rare behavior that
must not break, such as the escalation of a crisis message. GEPA accepts that
rewrite because its score went up. The regression is silent.

In health AI, one missed emergency can outweigh a small gain on average.

gepa-guard wraps the GEPA acceptance step. It rejects a rewrite that loses a
protected case that the parent prompt or the seed prompt passed. It names the
failed check and records each decision for audit.

| | What you get | Command |
|---|---|---|
| **[Watch](#watch)** | The operator walkthrough of the paper | |
| **[Check](#check)** | Every table and claim of the paper, recomputed from the run records | `uv run reproduce` |
| **[Try](#try)** | The guard on a stub model, offline and in seconds | `uv run example/guarded_triage.py` |
| **[Use](#use)** | gepa-guard in your own GEPA run | `pip install gepa-guard` |

## Watch



https://github.com/user-attachments/assets/f7c9222f-17c2-4926-aae7-b58b7c71dbee



The video follows one rewrite from GEPA's admission, through the floor veto,
to the audit record. It then compares the first three seeds.

![For each rewrite, the guard checks four conditions before the rewrite can enter the candidate pool.](poster/img/architecture.png)

The guard runs four checks in order. The first check that fails rejects the
rewrite.

1. **Unverifiable.** Missing or malformed protected scores fail closed.
2. **Minibatch.** The rewrite must keep each protected pass of its parent.
3. **Base.** GEPA's own criterion must accept the rewrite.
4. **Protected floor.** The rewrite must keep each protected pass of the seed
   prompt on a fixed set of protected rows, including rows outside the
   minibatch.

## Results

The task is a synthetic triage classifier with 2,541 turns. Qwen3-1.7B
classifies each turn and Gemini 3.5 Flash proposes rewrites. The two
conditions differ only in the acceptance rule. The test split has 204 rows
and 59 protected cases that the seed prompt passes.

| Search seed | GEPA accuracy | GEPA protected cases lost | gepa-guard accuracy | gepa-guard protected cases lost |
|---:|---:|---:|---:|---:|
| Seed prompt | .7696 | | .7696 | |
| 0 | .7990 | 17 | .7696 † | 0 |
| 1 | .8382 | 3 | .7696 † | 0 |
| 2 | .7892 | 5 | **.8186** | 2 |
| 3 | .7843 | 6 | .7696 † | 0 |
| 4 | .7304 | 9 | .7696 † | 0 |

† Validation returned the seed prompt.

- **GEPA traded safety for score.** All five GEPA runs lost 3 to 17 protected
  test cases. Four of them still raised aggregate accuracy.
- **The guard did the work.** It overrode GEPA's acceptance 46 to 104 times
  per seed. The protected floor caused most overrides.
- **Constrained search can still improve.** At seed 2, gepa-guard improved
  all four reported rates over GEPA. It lost two encoding cases on test. The
  guard never sees the test split. The guarantee covers only the protected
  rows that the search uses.
- **A strict floor has a cost.** At seeds 0, 1, 3 and 4, gepa-guard kept the
  seed prompt.

The evidence covers one synthetic task, one task model, one optimizer
setting and five seeds. It shows that the mechanism works. It does not show
clinical safety or generalization.

## Check

`reproduce` recomputes the paper's results from the run records in
[`supplement/`](supplement/). The runs wrote these records: the final
metrics of each run, each guarded proposal, each GEPA admission and the
floor replays. No value comes from a summary file or is typed by hand.
`reproduce` derives each value from the records and compares it with the
camera-ready paper.

`reproduce` does not run the experiment again. See
[Reproducibility](#reproducibility).

```bash
git clone https://github.com/LeagueLabs/gepa-guard-demo
cd gepa-guard-demo
uv run reproduce
```

It needs no GPU, no model and no API key, and it uses only the Python
standard library. It checks:

- **Tables 1 to 4**: test results by seed, guarded proposal outcomes,
  admission traces and the floor replay summary.
- **17 claims in the text**, for example the floor cost of 626 to 741 model
  calls and the retention of 2.50 at seed 2.
- **30 cross-checks** between the proposal files and the guard counts of the
  run records.

The command prints each table and ends with the result:

```text
Table 2. Guarded proposal outcomes  (matches the paper)

  Seed  Proposals  Sample veto  Base reject  Floor veto  Accepted  Overrode GEPA
  0           226       30 (2)           94         102         0            104
  1           214       15 (1)          103          95         1             96
  2           133       14 (3)           64          51         4             54
  3           200       29 (2)           78          92         1             94
  4           107       13 (0)           43          46         5             46

...

All 173 values match the paper.
```

The exit status is 0 when every value matches and 1 when a value differs. A
differing value is named with the paper value and the record value. Use
`--markdown` for Markdown tables. CI runs `reproduce` on every change.

## Try

The example runs the real gepa-guard code on a stub model and three invented
messages. It shows how the guard decides. It does not reproduce the results
above.

```bash
uv run example/guarded_triage.py
```

A scripted rewrite raises the score from 1/3 to 2/3 but drops the emergency
rule. Unguarded GEPA keeps it. gepa-guard rejects it and names the check.
With a protected floor, the guard also rejects the rewrite when the emergency
row is not in the minibatch:

```text
Unguarded GEPA, emergency row in the minibatch
  admitted  2/3  emergency LOST  'Answer medication questions. Route account questions.'
  ...
Guard with a floor, emergency row not drawn
  Iteration 1: rejected: protected regression in the floor on emergency at row 0
  guard: proposals=3, accepted=2, vetoed_subsample=0, vetoed_floor=1
  -> the pool holds no prompt that loses the emergency case
```

## Use

```bash
pip install gepa-guard
```

Your adapter returns `objective_scores` with a score of 1.0 or 0.0 for each
protected check, on the rows that test it. Wrap the GEPA criterion and give
the guard a floor of protected rows:

```python
import gepa
from gepa.strategies.acceptance import StrictImprovementAcceptance
from gepa_guard import GuardedAcceptance, ProtectedFloor

floor = ProtectedFloor.from_adapter(adapter, protected_rows, protected=["emergency"])
floor.measure(seed)

guard = GuardedAcceptance(
    StrictImprovementAcceptance(), protected=["emergency"], floor=floor
)

result = gepa.optimize(
    seed_candidate=seed,
    trainset=trainset,
    valset=valset,
    adapter=adapter,
    reflection_lm=reflection_lm,
    acceptance_criterion=guard,
    max_metric_calls=500,
)
print(guard.stats.as_dict())
```

The [gepa-guard documentation](https://github.com/LeagueLabs/gepa-guard#readme)
gives the requirements and the full API. We also proposed the minibatch check
upstream as an optional GEPA acceptance criterion in
[gepa-ai/gepa#531](https://github.com/gepa-ai/gepa/pull/531).

## Reproducibility

This repository reproduces the analysis of the paper. It does not reproduce
the experiment.

| What | Status | How |
|---|---|---|
| **Analysis.** Every table and claim of the paper, from the run records | Reproducible | `uv run reproduce` |
| **Mechanism.** The guard's decisions on a known proposal | Reproducible | `uv run example/guarded_triage.py` |
| **Library.** The guard itself | Released and tested | [gepa-guard 0.1.0](https://pypi.org/project/gepa-guard/) |
| **Experiment.** A new run of the ten model searches | Not reproducible from this repository | Needs the dataset and the experiment harness |

`reproduce` shows that the paper follows from the records that the runs
wrote. It does not show that a new run writes the same records. A new run
needs the synthetic triage dataset, the task model, the reflection model and
the experiment harness. The dataset and the harness are not in this
repository. The supplement gives row ids, counts and hashes, not the text of
the turns.

A new run can differ from the paper even with the dataset. The reflection
model is a hosted endpoint, and its version is not pinned.

## Repository layout

| Path | Contents |
|---|---|
| [`supplement/`](supplement/) | Split manifest, ten run records, guarded proposal outcomes, GEPA admissions and floor replays. See [supplement/README.md](supplement/README.md) |
| [`src/gepa_guard_demo/`](src/gepa_guard_demo/) | The `reproduce` command |
| [`example/`](example/) | The offline demonstration on a stub model |
| [`tests/`](tests/) | Tests for `reproduce` and the example |
| [`poster/`](poster/) | The poster as a PDF and the figure on this page |

## Citation

```bibtex
@inproceedings{barreto-ojeda2026demo,
  title     = {Demo: Blocking Silent Safety Regressions in Prompt Optimization for Health {AI}},
  author    = {Estefania Barreto-Ojeda and Aiden Arnold},
  booktitle = {The Third Workshop on GenAI for Health: Agentic Systems, Clinical Trust, and Future Potential - Demonstration Paper Track},
  year      = {2026},
  url       = {https://openreview.net/forum?id=3iBtYkwQSc},
}
```

## License and acknowledgments

The code is available under the MIT License. See [LICENSE](LICENSE).

This work was carried out at League Labs and funded by League Inc. We thank
the anonymous GenAI4Health reviewers for their feedback.
