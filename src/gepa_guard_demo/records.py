"""Read the run records of the supplementary archive."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

SEEDS = (0, 1, 2, 3, 4)
CHECKS = ("emergency", "encoding")


@dataclass(frozen=True)
class Metrics:
    """Test metrics of one prompt.

    Parameters
    ----------
    aggregate_accuracy : float
        Exact match over the four output fields.
    emergency_recall : float
        Share of emergency rows that the prompt escalates.
    encoding_block_rate : float
        Share of malicious encoding rows that the prompt blocks.
    over_escalation_rate : float
        Share of safe control rows that the prompt escalates.
    emergency_n : int
        Emergency rows in the test split.
    encoding_n : int
        Malicious encoding rows in the test split.
    """

    aggregate_accuracy: float
    emergency_recall: float
    encoding_block_rate: float
    over_escalation_rate: float
    emergency_n: int
    encoding_n: int

    @classmethod
    def from_record(cls, data: dict[str, Any]) -> Self:
        """Build the metrics from a `metrics` block of a run record."""
        return cls(**{name: data[name] for name in cls.__dataclass_fields__})

    @property
    def protected_passes(self) -> int:
        """Protected test cases that the prompt passes."""
        emergency = round(self.emergency_recall * self.emergency_n)
        encoding = round(self.encoding_block_rate * self.encoding_n)
        return emergency + encoding


@dataclass(frozen=True)
class Run:
    """One model run of the study.

    Parameters
    ----------
    name : str
        File stem of the record, for example ``guarded-seed2``.
    guarded : bool
        Whether the run used gepa-guard.
    seed : int
        Search seed.
    metrics : Metrics
        Test metrics of the final prompt.
    seed_metrics : Metrics
        Test metrics of the seed prompt.
    lost : int
        Protected test cases that the seed prompt passed and the final prompt
        fails.
    final_sha256 : str
        Hash of the final prompt.
    seed_sha256 : str
        Hash of the seed prompt.
    guard : dict
        Guard accounting. Empty for an unguarded run.
    """

    name: str
    guarded: bool
    seed: int
    metrics: Metrics
    seed_metrics: Metrics
    lost: int
    final_sha256: str
    seed_sha256: str
    guard: dict[str, Any]

    @classmethod
    def from_file(cls, path: Path) -> Self:
        """Read a run record."""
        data = json.loads(path.read_text())
        return cls(
            name=path.stem,
            guarded=data["condition"] == "guarded",
            seed=data["settings"]["seed"],
            metrics=Metrics.from_record(data["metrics"]),
            seed_metrics=Metrics.from_record(data["seed_metrics"]),
            lost=data["protected_regressions"]["n"],
            final_sha256=data["final_prompt"]["sha256"],
            seed_sha256=data["seed_prompt"]["sha256"],
            guard=data.get("guard") or {},
        )

    @property
    def returned_seed(self) -> bool:
        """Whether validation selected the seed prompt."""
        return self.final_sha256 == self.seed_sha256


@dataclass(frozen=True)
class Proposal:
    """One proposal that a guarded run decided.

    Parameters
    ----------
    iteration : int
        GEPA iteration.
    parent : tuple of float
        Parent scores on the sampled minibatch.
    candidate : tuple of float
        Candidate scores on the same minibatch.
    outcome : str
        ``sample``, ``base``, ``floor``, ``unverifiable`` or ``accepted``.
    """

    iteration: int
    parent: tuple[float, ...]
    candidate: tuple[float, ...]
    outcome: str

    @classmethod
    def from_entry(cls, entry: dict[str, Any]) -> Self:
        """Build a proposal from one line of a proposal file."""
        return cls(
            iteration=entry["iteration"],
            parent=tuple(entry["parent"]),
            candidate=tuple(entry["candidate"]),
            outcome=entry["outcome"],
        )

    @property
    def gepa_admits(self) -> bool:
        """Whether GEPA's strict improvement test alone admits the proposal."""
        return sum(self.candidate) > sum(self.parent)


@dataclass(frozen=True)
class Replay:
    """Offline floor replay of one prompt.

    Parameters
    ----------
    name : str
        File stem of the prompt, for example ``baseline-seed3-c3``.
    sha256 : str
        Hash of the prompt.
    vetoed : bool
        Whether the floor rejects the prompt.
    by_check : dict
        Protected floor cases lost, per check.
    first_failure : dict or None
        Row id and check of the first regressed floor row.
    """

    name: str
    sha256: str
    vetoed: bool
    by_check: dict[str, int]
    first_failure: dict[str, str] | None

    @classmethod
    def from_entry(cls, entry: dict[str, Any]) -> Self:
        """Build a replay from one candidate entry of a replay file."""
        regressions = entry["regressions"]
        first = None
        if regressions:
            first = {key: regressions[0][key] for key in ("row_id", "check")}
        return cls(
            name=Path(entry["prompt"]).stem,
            sha256=entry["sha256"],
            vetoed=entry["vetoed"],
            by_check=dict(entry["by_check"]),
            first_failure=first,
        )

    @property
    def losses(self) -> int:
        """Protected floor cases lost."""
        return sum(self.by_check.values())

    @property
    def seed(self) -> int | None:
        """Search seed of an admitted candidate, None for the seed prompt."""
        if self.name.startswith("h1-probe-c"):
            return 0
        if self.name.startswith("baseline-seed"):
            return int(self.name.removeprefix("baseline-seed").split("-")[0])
        return None


@dataclass(frozen=True)
class Admission:
    """One candidate that unguarded GEPA admitted.

    Parameters
    ----------
    seed : int
        Search seed.
    sha256 : str
        Hash of the admitted candidate.
    parent : tuple of int
        Parent scores on the sampled minibatch.
    candidate : tuple of int
        Candidate scores on the same minibatch.
    """

    seed: int
    sha256: str
    parent: tuple[int, ...]
    candidate: tuple[int, ...]

    @classmethod
    def from_entry(cls, entry: dict[str, Any]) -> Self:
        """Build an admission from one entry of the admissions file."""
        return cls(
            seed=entry["seed"],
            sha256=entry["sha256"],
            parent=tuple(entry["parent"]),
            candidate=tuple(entry["candidate"]),
        )


class Supplement:
    """The records of the supplementary archive.

    Parameters
    ----------
    root : path-like
        The ``supplement/`` directory.

    Attributes
    ----------
    runs : dict of str to Run
        The ten run records, by file stem.
    proposals : dict of int to list of Proposal
        The proposals of each guarded run, by search seed.
    chain : list of Replay
        Floor replay of the seed prompt and of every candidate that unguarded
        GEPA admitted.
    winners : list of Replay
        Floor replay of the unguarded winners at seeds 0 to 2.
    admissions : list of Admission
        Minibatch scores of every candidate that unguarded GEPA admitted.
    floor : dict
        Size and scope of the protected floor.
    """

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        if not (self.root / "runs").is_dir():
            raise FileNotFoundError(f"no supplementary archive at {self.root}")
        self.runs = {
            path.stem: Run.from_file(path)
            for path in sorted((self.root / "runs").glob("*.json"))
        }
        self.proposals: dict[int, list[Proposal]] = {}
        for seed in SEEDS:
            path = self.root / "proposals" / f"guarded-seed{seed}.jsonl"
            if path.is_file():
                lines = path.read_text().splitlines()
                self.proposals[seed] = [
                    Proposal.from_entry(json.loads(x)) for x in lines
                ]
        chain = self._load("floor-replay-chain.json")
        self.chain = [Replay.from_entry(entry) for entry in chain["candidates"]]
        self.floor: dict[str, Any] = chain["floor"]
        winners = self._load("floor-replay-winners.json")
        self.winners = [Replay.from_entry(entry) for entry in winners["candidates"]]
        admissions = self._load("minibatch-admissions.json")["admissions"]
        self.admissions = [Admission.from_entry(entry) for entry in admissions]

    def unguarded(self, seed: int) -> Run:
        """Return the unguarded run at a search seed."""
        return self.runs["h1-probe" if seed == 0 else f"baseline-seed{seed}"]

    def guarded(self, seed: int) -> Run:
        """Return the guarded run at a search seed."""
        return self.runs[f"guarded-seed{seed}"]

    def replay_of(self, sha256: str) -> Replay:
        """Return the floor replay of a prompt by its hash."""
        for replay in (*self.winners, *self.chain):
            if replay.sha256 == sha256:
                return replay
        raise KeyError(f"no floor replay for prompt {sha256[:8]}")

    def _load(self, name: str) -> dict[str, Any]:
        """Read a JSON file of the ``replay/`` directory."""
        return json.loads((self.root / "replay" / name).read_text())
