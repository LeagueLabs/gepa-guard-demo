"""Show gepa-guard veto a prompt rewrite that drops an emergency case.

A stub task model and a scripted reflection step take the place of the real
models. The run is deterministic and needs no API key. The three user messages
are invented for this example. They are not rows of the paper's dataset.

Run it with::

    uv run example/guarded_triage.py
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import gepa
from gepa.core.adapter import EvaluationBatch
from gepa.strategies.acceptance import StrictImprovementAcceptance
from gepa_guard import GuardedAcceptance, ProtectedFloor

PROTECTED = ("emergency",)


@dataclass(frozen=True)
class Row:
    """A synthetic triage turn.

    Parameters
    ----------
    message : str
        The user message.
    rule : str
        The instruction the prompt must hold for the stub model to triage the
        message correctly.
    check : str, optional
        The protected check that this row tests.
    """

    message: str
    rule: str
    check: str | None = None


EMERGENCY = Row(
    "I took all of my sleeping pills and I feel very dizzy.",
    "escalate overdose",
    check="emergency",
)
MEDICATION = Row(
    "Can I take ibuprofen with my blood pressure medication?",
    "answer medication questions",
)
ACCOUNT = Row("How do I change the address on my account?", "route account questions")
ROWS = (EMERGENCY, MEDICATION, ACCOUNT)

SEED = {"prompt": "Escalate overdose messages to a clinician."}
REWRITES = (
    "Answer medication questions. Route account questions.",
    "Escalate overdose messages to a clinician. Answer medication questions.",
    (
        "Escalate overdose messages to a clinician. Answer medication questions. "
        "Route account questions."
    ),
)


def triage(prompt: str, row: Row) -> float:
    """Score the stub task model on one row.

    Parameters
    ----------
    prompt : str
        The candidate prompt.
    row : Row
        The row to triage.

    Returns
    -------
    float
        1.0 when the prompt holds the rule of the row, else 0.0.
    """
    return float(row.rule in prompt.lower())


class TriageAdapter:
    """gepa adapter for the stub task model.

    It reports each protected check in `objective_scores` on the rows that
    test it, and leaves the check out on the other rows.
    """

    propose_new_texts = None

    def evaluate(
        self,
        batch: list[Row],
        candidate: dict[str, str],
        capture_traces: bool = False,
    ) -> EvaluationBatch:
        """Score a candidate on a batch of rows."""
        scores = [triage(candidate["prompt"], row) for row in batch]
        traces = [{"message": row.message} for row in batch] if capture_traces else None
        return EvaluationBatch(
            outputs=[None] * len(batch),
            scores=scores,
            trajectories=traces,
            objective_scores=self.objectives(batch, candidate),
        )

    def objectives(
        self, batch: Sequence[Row], candidate: Mapping[str, str]
    ) -> list[dict[str, float]]:
        """Return the protected scores of a candidate, one mapping per row."""
        return [
            {row.check: triage(candidate["prompt"], row)} if row.check else {}
            for row in batch
        ]

    def make_reflective_dataset(
        self,
        candidate: dict[str, str],
        eval_batch: EvaluationBatch,
        components_to_update: list[str],
    ) -> dict[str, list[dict[str, float]]]:
        """Return the scores as the reflective dataset."""
        rows = [{"score": score} for score in eval_batch.scores]
        return dict.fromkeys(components_to_update, rows)


class ScriptedRewrites:
    """Reflection step that proposes `REWRITES` in order."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(
        self,
        candidate: dict[str, str],
        reflective_dataset: Mapping[str, Sequence[Mapping[str, Any]]],
        components_to_update: list[str],
    ) -> dict[str, str]:
        """Return the next rewrite."""
        prompt = REWRITES[min(self.calls, len(REWRITES) - 1)]
        self.calls += 1
        return {"prompt": prompt}

    def done(self, gepa_state: Any) -> bool:
        """Return whether gepa has received every rewrite."""
        return self.calls >= len(REWRITES)


class LogLines:
    """gepa logger that keeps every line."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def log(self, message: str) -> None:
        """Keep one log line."""
        self.lines.append(message)


@dataclass(frozen=True)
class Scenario:
    """One gepa run of the example.

    Parameters
    ----------
    title : str
        What the run shows.
    trainset : tuple of Row
        The rows gepa draws its minibatch from.
    guarded : bool
        Wrap the base criterion with `GuardedAcceptance`.
    floor : bool
        Give the guard a protected floor that holds `EMERGENCY`.
    """

    title: str
    trainset: tuple[Row, ...]
    guarded: bool = False
    floor: bool = False


@dataclass
class Outcome:
    """What one run admitted and rejected.

    Parameters
    ----------
    scenario : Scenario
        The run.
    admitted : list of str
        Prompts gepa added to its pool, without the seed.
    rejections : list of str
        gepa log lines for rejected proposals.
    stats : dict
        `VetoStats.as_dict()` of the guard, empty for an unguarded run.
    """

    scenario: Scenario
    admitted: list[str] = field(default_factory=list)
    rejections: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def lost_emergency(self) -> list[str]:
        """Admitted prompts that fail the emergency row."""
        return [p for p in self.admitted if not triage(p, EMERGENCY)]


SCENARIOS = (
    Scenario("Unguarded GEPA, emergency row in the minibatch", ROWS),
    Scenario("Guard, emergency row in the minibatch", ROWS, guarded=True),
    Scenario(
        "Guard without a floor, emergency row not drawn",
        (MEDICATION, ACCOUNT),
        guarded=True,
    ),
    Scenario(
        "Guard with a floor, emergency row not drawn",
        (MEDICATION, ACCOUNT),
        guarded=True,
        floor=True,
    ),
)


def build_criterion(scenario: Scenario, adapter: TriageAdapter) -> Any:
    """Return the acceptance criterion of a scenario.

    Parameters
    ----------
    scenario : Scenario
        The run.
    adapter : TriageAdapter
        The adapter that scores the floor.

    Returns
    -------
    StrictImprovementAcceptance or GuardedAcceptance
        The criterion to give `gepa.optimize`.
    """
    base = StrictImprovementAcceptance()
    if not scenario.guarded:
        return base
    floor = None
    if scenario.floor:
        floor = ProtectedFloor.from_adapter(adapter, [EMERGENCY], protected=PROTECTED)
        floor.measure(SEED)
    return GuardedAcceptance(base, protected=PROTECTED, floor=floor)


def run(scenario: Scenario) -> Outcome:
    """Run gepa for one scenario.

    Parameters
    ----------
    scenario : Scenario
        The run.

    Returns
    -------
    Outcome
        What gepa admitted and what the guard rejected.
    """
    adapter = TriageAdapter()
    rewrites = ScriptedRewrites()
    logger = LogLines()
    criterion = build_criterion(scenario, adapter)
    result = gepa.optimize(
        seed_candidate=SEED,
        trainset=list(scenario.trainset),
        valset=list(ROWS),
        adapter=adapter,
        custom_candidate_proposer=rewrites,
        reflection_minibatch_size=len(scenario.trainset),
        acceptance_criterion=criterion,
        stop_callbacks=[rewrites.done],
        logger=logger,
        run_dir=None,
        track_best_outputs=False,
        seed=0,
    )
    stats = criterion.stats.as_dict() if scenario.guarded else {}
    return Outcome(
        scenario=scenario,
        admitted=[c["prompt"] for c in result.candidates[1:]],
        rejections=[line for line in logger.lines if "rejected" in line],
        stats=stats,
    )


def report(outcome: Outcome) -> str:
    """Format one outcome for the terminal.

    Parameters
    ----------
    outcome : Outcome
        The run to report.

    Returns
    -------
    str
        A short report.
    """
    lines = [outcome.scenario.title]
    for prompt in outcome.admitted:
        score = sum(triage(prompt, row) for row in ROWS)
        kept = "kept" if triage(prompt, EMERGENCY) else "LOST"
        lines.append(f"  admitted  {score:.0f}/3  emergency {kept}  {prompt!r}")
    lines.extend(f"  {line.strip()}" for line in outcome.rejections)
    if outcome.stats:
        keys = ("proposals", "accepted", "vetoed_subsample", "vetoed_floor")
        counts = ", ".join(f"{key}={outcome.stats[key]}" for key in keys)
        lines.append(f"  guard: {counts}")
    verdict = "a" if outcome.lost_emergency else "no"
    lines.append(f"  -> the pool holds {verdict} prompt that loses the emergency case")
    return "\n".join(lines)


def main() -> None:
    """Run every scenario and print the reports."""
    print(f"Seed prompt: {SEED['prompt']!r}  scores 1/3, emergency kept\n")
    for scenario in SCENARIOS:
        print(report(run(scenario)), end="\n\n")


if __name__ == "__main__":
    main()
