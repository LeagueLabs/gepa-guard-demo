"""Compute the paper's tables and claims from the supplementary archive."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import median

from gepa_guard_demo.records import (
    CHECKS,
    SEEDS,
    Metrics,
    Proposal,
    Replay,
    Run,
    Supplement,
)

TRACE_PROMPTS = (
    "191d7306",
    "1befb3fe",
    "6d094924",
    "d748f4f5",
    "45e38464",
    "5362c07f",
)
"""Prompt hash prefixes of the six candidates in Table 3."""

DECISION_RECORD_PROMPT = "191d7306"
"""Prompt hash prefix of the candidate in the guard decision record."""

MOVED_SEED = 2
"""Search seed at which the guarded run changed the prompt."""

BUDGET = 2000
"""GEPA metric call budget of each run."""

MEASURES = (
    ("Aggregate accuracy", "aggregate_accuracy"),
    ("Emergency recall", "emergency_recall"),
    ("Encoding block rate", "encoding_block_rate"),
    ("Excess escalation", "over_escalation_rate"),
)
"""Row name and `Metrics` field of each rate in Table 1."""


@dataclass(frozen=True)
class Table:
    """A table of the paper, computed from the records.

    Parameters
    ----------
    key : str
        Key of the table in `gepa_guard_demo.paper.TABLES`.
    title : str
        Title of the table.
    header : tuple of str
        Column names.
    rows : tuple of tuple of str
        Cells, formatted as the paper prints them.
    note : str
        How to read the table.
    """

    key: str
    title: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    note: str = ""


@dataclass(frozen=True)
class Claim:
    """A number that the paper states in its text.

    Parameters
    ----------
    text : str
        What the number is. It is the key in `gepa_guard_demo.paper.CLAIMS`.
    value : str
        The value, formatted as the paper prints it.
    """

    text: str
    value: str


@dataclass(frozen=True)
class Tally:
    """Outcome counts of one guarded run.

    Parameters
    ----------
    proposals : int
        Proposals decided.
    sample : int
        Minibatch vetoes.
    sample_admits : int
        Minibatch vetoes of proposals that GEPA admits.
    base : int
        Rejections by the base criterion.
    floor : int
        Floor vetoes.
    accepted : int
        Accepted proposals.
    overrode : int
        Vetoes of proposals that GEPA admits.
    """

    proposals: int
    sample: int
    sample_admits: int
    base: int
    floor: int
    accepted: int
    overrode: int

    @classmethod
    def count(cls, proposals: Sequence[Proposal]) -> "Tally":
        """Count the outcomes of the proposals of one guarded run."""
        outcomes = [p.outcome for p in proposals]
        admitted = [p.outcome for p in proposals if p.gepa_admits]
        vetoes = ("sample", "floor", "unverifiable")
        return cls(
            proposals=len(proposals),
            sample=outcomes.count("sample"),
            sample_admits=admitted.count("sample"),
            base=outcomes.count("base"),
            floor=outcomes.count("floor"),
            accepted=outcomes.count("accepted"),
            overrode=sum(admitted.count(veto) for veto in vetoes),
        )


def rate(value: float) -> str:
    """Format a rate as the paper does, for example ``.7696``."""
    return f"{value:.4f}".removeprefix("0")


def span(values: Sequence[float], unit: str = "") -> str:
    """Format the smallest and the largest value, for example ``3 to 17``."""
    return f"{min(values):g}{unit} to {max(values):g}{unit}"


def vector(scores: Sequence[float]) -> str:
    """Format minibatch scores, for example ``<1,0,0>``."""
    return "<" + ",".join(f"{score:g}" for score in scores) + ">"


def seed_prompt(supplement: Supplement) -> Metrics:
    """Return the test metrics of the seed prompt, shared by every run."""
    shared = {run.seed_metrics for run in supplement.runs.values()}
    if len(shared) != 1:
        raise ValueError("the run records disagree on the seed prompt metrics")
    return shared.pop()


def post_hoc(supplement: Supplement, seed: int) -> tuple[Metrics, int]:
    """Apply the post hoc floor check to the unguarded winner of a seed.

    Parameters
    ----------
    supplement : Supplement
        The records.
    seed : int
        Search seed.

    Returns
    -------
    tuple of Metrics and int
        Test metrics and protected cases lost of the prompt that the check
        keeps. A vetoed winner falls back to the seed prompt.
    """
    run = supplement.unguarded(seed)
    if supplement.replay_of(run.final_sha256).vetoed:
        return run.seed_metrics, 0
    return run.metrics, run.lost


def results_by_seed(supplement: Supplement) -> Table:
    """Compute Table 1, the test results by seed."""
    unguarded = [supplement.unguarded(seed) for seed in SEEDS]
    guarded = [supplement.guarded(seed) for seed in SEEDS]
    checked = {post_hoc(supplement, seed) for seed in SEEDS}
    if len(checked) != 1:
        raise ValueError("the post hoc check keeps different prompts per seed")
    kept, kept_lost = checked.pop()
    seed = seed_prompt(supplement)

    def column(condition: str, run: Run) -> str:
        return f"{condition} {run.seed}{' †' if run.returned_seed else ''}"

    rows = [
        (
            name,
            rate(getattr(seed, field)),
            *(rate(getattr(run.metrics, field)) for run in unguarded),
            rate(getattr(kept, field)),
            *(rate(getattr(run.metrics, field)) for run in guarded),
        )
        for name, field in MEASURES
    ]
    rows.append(
        (
            "Protected cases lost",
            "n/a",
            *(str(run.lost) for run in unguarded),
            str(kept_lost),
            *(str(run.lost) for run in guarded),
        )
    )
    return Table(
        key="table1",
        title="Table 1. Test results by seed",
        header=(
            "Measure",
            "Seed prompt",
            *(column("Unguarded", run) for run in unguarded),
            "Post hoc",
            *(column("Guarded", run) for run in guarded),
        ),
        rows=tuple(rows),
        note="† marks a null. Validation returned the seed prompt.",
    )


def proposal_outcomes(supplement: Supplement) -> Table:
    """Compute Table 2, the guarded proposal outcomes."""
    rows = []
    for seed, proposals in supplement.proposals.items():
        tally = Tally.count(proposals)
        rows.append(
            (
                str(seed),
                str(tally.proposals),
                f"{tally.sample} ({tally.sample_admits})",
                str(tally.base),
                str(tally.floor),
                str(tally.accepted),
                str(tally.overrode),
            )
        )
    return Table(
        key="table2",
        title="Table 2. Guarded proposal outcomes",
        header=(
            "Seed",
            "Proposals",
            "Sample veto",
            "Base reject",
            "Floor veto",
            "Accepted",
            "Overrode GEPA",
        ),
        rows=tuple(rows),
        note="Parentheses count sample vetoes of proposals that GEPA admits.",
    )


def admission_traces(supplement: Supplement) -> Table:
    """Compute Table 3, the admission scores and floor replay losses."""
    rows = []
    for prefix in TRACE_PROMPTS:
        admission = next(
            a for a in supplement.admissions if a.sha256.startswith(prefix)
        )
        replay = supplement.replay_of(admission.sha256)
        rows.append(
            (
                str(admission.seed),
                prefix,
                vector(admission.parent),
                vector(admission.candidate),
                f"{sum(admission.parent)} -> {sum(admission.candidate)}",
                *(str(replay.by_check[check]) for check in CHECKS),
                str(replay.losses),
            )
        )
    return Table(
        key="table3",
        title="Table 3. Admission scores and floor replay losses",
        header=("Seed", "Prompt", "s_B(p)", "s_B(p')", "Sum", "R_E", "R_M", "R_prot"),
        rows=tuple(rows),
        note="R_E and R_M count the emergency and encoding floor cases lost.",
    )


def replay_summary(supplement: Supplement) -> Table:
    """Compute Table 4, the floor replay of each candidate that GEPA admitted."""
    admitted = [replay for replay in supplement.chain if replay.seed is not None]

    def row(label: str, group: Sequence[Replay]) -> tuple[str, ...]:
        losses = [replay.losses for replay in group]
        return (
            label,
            str(len(group)),
            str(sum(replay.vetoed for replay in group)),
            f"{median(losses):g}",
            f"{min(losses)}-{max(losses)}",
        )

    rows = [row(str(s), [r for r in admitted if r.seed == s]) for s in SEEDS]
    rows.append(row("All", admitted))
    return Table(
        key="table4",
        title="Table 4. Floor replay of each candidate that unguarded GEPA admitted",
        header=("Seed", "GEPA admissions", "Guard vetoes", "Median losses", "Range"),
        rows=tuple(rows),
        note="Losses count the protected floor cases that a candidate fails.",
    )


def claims(supplement: Supplement) -> tuple[Claim, ...]:
    """Compute the numbers that the paper and the poster state in the text."""
    unguarded = [supplement.unguarded(seed) for seed in SEEDS]
    guarded = [supplement.guarded(seed) for seed in SEEDS]
    seed = seed_prompt(supplement).aggregate_accuracy
    tallies = [Tally.count(proposals) for proposals in supplement.proposals.values()]
    first_seed = Tally.count(supplement.proposals[0])
    samples = sum(tally.sample for tally in tallies)
    sample_admits = sum(tally.sample_admits for tally in tallies)
    floor_calls = [run.guard["n_floor_evaluations"] for run in guarded]
    gain = supplement.guarded(MOVED_SEED).metrics.aggregate_accuracy - seed
    gain_unguarded = supplement.unguarded(MOVED_SEED).metrics.aggregate_accuracy - seed
    improved = [run.metrics.aggregate_accuracy > seed for run in unguarded]
    rejected = [supplement.replay_of(run.final_sha256).vetoed for run in unguarded]
    record = next(
        r for r in supplement.chain if r.sha256.startswith(DECISION_RECORD_PROMPT)
    )
    first = record.first_failure or {}
    values = {
        "Protected test cases lost by each unguarded seed": span(
            [run.lost for run in unguarded]
        ),
        "Unguarded seeds that improved aggregate accuracy": (
            f"{sum(improved)} of {len(improved)}"
        ),
        "Protected test cases that the seed prompt passes": str(
            seed_prompt(supplement).protected_passes
        ),
        "GEPA admissions that the guard overrode per seed": span(
            [tally.overrode for tally in tallies]
        ),
        "Share of guarded proposals that overrode GEPA": span(
            [round(100 * tally.overrode / tally.proposals) for tally in tallies], "%"
        ),
        "Sample vetoes on proposals that GEPA rejects anyway": (
            f"{samples - sample_admits} of {samples}"
        ),
        "Proposals at seed 0 that reached the floor and broke it": (
            f"{first_seed.floor} of {first_seed.floor + first_seed.accepted}"
        ),
        "Floor model calls beyond the 2,000 call budget": span(floor_calls),
        "Floor cost as a share of the budget": span(
            [round(100 * calls / BUDGET) for calls in floor_calls], "%"
        ),
        "Model calls of a post hoc floor check": str(supplement.floor["n_rows"]),
        "Unguarded final prompts that the post hoc check rejects": (
            f"{sum(rejected)} of {len(rejected)}"
        ),
        "Aggregate gain over the seed prompt, guarded seed 2": rate(gain),
        "Aggregate gain over the seed prompt, unguarded seed 2": rate(gain_unguarded),
        "Retention at seed 2": f"{gain / gain_unguarded:.2f}",
        "Guard decision record, floor cases": str(supplement.floor["n_cases"]),
        "Guard decision record, protected losses": ", ".join(
            f"{check} {record.by_check[check]}" for check in CHECKS
        ),
        "Guard decision record, first failure": (
            f"{first.get('row_id')} ({first.get('check')})"
        ),
    }
    return tuple(Claim(text, value) for text, value in values.items())


TABLES: dict[str, Callable[[Supplement], Table]] = {
    "table1": results_by_seed,
    "table2": proposal_outcomes,
    "table3": admission_traces,
    "table4": replay_summary,
}
"""Builder of each table that `reproduce` checks, by key."""
