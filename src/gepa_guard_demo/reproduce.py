"""Reproduce the paper's tables and claims from the supplementary archive.

Run it from a clone of the repository with::

    uv run reproduce
"""

import argparse
import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from gepa_guard_demo import paper
from gepa_guard_demo.records import Supplement
from gepa_guard_demo.tables import TABLES, Claim, Table, claims

REPOSITORY = Path(__file__).resolve().parents[2]

CLAIMS = "claims"
"""Section of a mismatch in the text claims."""

CROSS_CHECK = "cross-check"
"""Section of a disagreement between the record files."""

GUARD_FIELDS = (
    ("proposals", None),
    ("vetoed_subsample", "sample"),
    ("vetoed_by_base", "base"),
    ("vetoed_floor", "floor"),
    ("vetoed_unverifiable", "unverifiable"),
    ("accepted", "accepted"),
)
"""Guard count of a run record and the proposal outcome that it counts."""


@dataclass(frozen=True)
class Mismatch:
    """A value on which two sources do not agree.

    Parameters
    ----------
    section : str
        Table key, `CLAIMS` or `CROSS_CHECK`.
    where : str
        Row and column, claim, or run record field.
    expected : str
        The value in the paper or in the run record.
    found : str
        The value computed from the records.
    """

    section: str
    where: str
    expected: str
    found: str

    def __str__(self) -> str:
        """Return the location and both values."""
        return f"{self.where}: expected {self.expected}, found {self.found}"


@dataclass(frozen=True)
class Report:
    """Every table and claim, and how each compares with the paper.

    Parameters
    ----------
    supplement : Supplement
        The records.
    tables : tuple of Table
        The tables computed from the records.
    claims : tuple of Claim
        The claims computed from the records.
    compared : int
        Values compared with the paper.
    cross_checked : int
        Guard counts compared between the proposal files and the run records.
    mismatches : tuple of Mismatch
        Values that do not agree.
    """

    supplement: Supplement
    tables: tuple[Table, ...]
    claims: tuple[Claim, ...]
    compared: int
    cross_checked: int
    mismatches: tuple[Mismatch, ...]

    @property
    def matches(self) -> bool:
        """Whether every value agrees."""
        return not self.mismatches

    def differs(self, section: str) -> list[Mismatch]:
        """Return the mismatches of one section."""
        return [m for m in self.mismatches if m.section == section]


def compare_table(table: Table, expected: Sequence[Sequence[str]]) -> list[Mismatch]:
    """Compare a computed table with the paper, cell by cell.

    Parameters
    ----------
    table : Table
        The table computed from the records.
    expected : sequence of sequence of str
        The rows that the paper prints.

    Returns
    -------
    list of Mismatch
        One entry per cell that differs, or one entry for a different shape.
    """
    shape = [len(row) for row in table.rows]
    if shape != [len(row) for row in expected]:
        paper_shape = [len(row) for row in expected]
        return [Mismatch(table.key, table.title, str(paper_shape), str(shape))]
    found = []
    for row, printed_row in zip(table.rows, expected, strict=True):
        cells = zip(table.header, row, printed_row, strict=True)
        for column, computed, printed in cells:
            if computed != printed:
                where = f"{table.title}, {row[0]}, {column}"
                found.append(Mismatch(table.key, where, printed, computed))
    return found


def compare_claims(
    computed: Sequence[Claim], expected: Mapping[str, str]
) -> list[Mismatch]:
    """Compare the computed claims with the paper.

    Parameters
    ----------
    computed : sequence of Claim
        The claims computed from the records.
    expected : mapping of str to str
        The value that the paper prints for each claim.

    Returns
    -------
    list of Mismatch
        One entry per claim that differs or is missing.
    """
    values = {claim.text: claim.value for claim in computed}
    return [
        Mismatch(CLAIMS, text, printed, values.get(text, "missing"))
        for text, printed in expected.items()
        if values.get(text) != printed
    ]


def cross_check(supplement: Supplement) -> tuple[int, list[Mismatch]]:
    """Compare the guard counts of the proposal files and the run records.

    Parameters
    ----------
    supplement : Supplement
        The records.

    Returns
    -------
    tuple of int and list of Mismatch
        Counts compared, and one entry per count on which the files disagree.
    """
    compared, found = 0, []
    for seed, proposals in supplement.proposals.items():
        run = supplement.guarded(seed)
        outcomes = Counter(proposal.outcome for proposal in proposals)
        for field, outcome in GUARD_FIELDS:
            counted = len(proposals) if outcome is None else outcomes[outcome]
            recorded = run.guard.get(field, 0)
            compared += 1
            if counted != recorded:
                where = f"{run.name}, {field}"
                found.append(Mismatch(CROSS_CHECK, where, str(recorded), str(counted)))
    return compared, found


def reproduce(supplement: Supplement) -> Report:
    """Compute every table and claim and compare them with the paper.

    Parameters
    ----------
    supplement : Supplement
        The records.

    Returns
    -------
    Report
        The computed values and the comparison.
    """
    tables = tuple(build(supplement) for build in TABLES.values())
    computed = claims(supplement)
    mismatches = [
        mismatch
        for table in tables
        for mismatch in compare_table(table, paper.TABLES[table.key])
    ]
    mismatches += compare_claims(computed, paper.CLAIMS)
    cross_checked, disagreements = cross_check(supplement)
    compared = sum(len(row) - 1 for rows in paper.TABLES.values() for row in rows)
    return Report(
        supplement=supplement,
        tables=tables,
        claims=computed,
        compared=compared + len(paper.CLAIMS),
        cross_checked=cross_checked,
        mismatches=(*mismatches, *disagreements),
    )


def render_table(table: Table, markdown: bool = False) -> str:
    """Format a table as aligned text or as Markdown.

    Parameters
    ----------
    table : Table
        The table.
    markdown : bool
        Write a Markdown table.

    Returns
    -------
    str
        The table, without its title.
    """
    if markdown:
        align = [":---", *["---:"] * (len(table.header) - 1)]
        lines = ["| " + " | ".join(table.header) + " |", "|" + "|".join(align) + "|"]
        lines += ["| " + " | ".join(row) + " |" for row in table.rows]
        return "\n".join(lines)
    cells = [table.header, *table.rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(table.header))]
    lines = []
    for row in cells:
        first = row[0].ljust(widths[0])
        rest = [
            cell.rjust(width) for cell, width in zip(row[1:], widths[1:], strict=True)
        ]
        lines.append("  " + "  ".join([first, *rest]))
    return "\n".join(lines)


def render(report: Report, markdown: bool = False) -> str:
    """Format a report.

    Parameters
    ----------
    report : Report
        The report.
    markdown : bool
        Write Markdown tables.

    Returns
    -------
    str
        The report.
    """
    supplement = report.supplement
    proposals = sum(len(p) for p in supplement.proposals.values())
    lines = [
        (
            f"Records: {len(supplement.runs)} run records, {proposals} guarded "
            f"proposals, {len(supplement.admissions)} GEPA admissions and "
            f"{len(supplement.chain)} floor replays in {display(supplement.root)}"
        ),
        "",
    ]
    for table in report.tables:
        matched = not report.differs(table.key)
        status = "matches the paper" if matched else "DIFFERS FROM THE PAPER"
        heading = f"### {table.title}" if markdown else table.title
        lines += [f"{heading}  ({status})", "", render_table(table, markdown), ""]
        lines += [f"  {table.note}", ""]
    lines += ["### Claims in the text" if markdown else "Claims in the text", ""]
    differ = {mismatch.where for mismatch in report.differs(CLAIMS)}
    width = max(len(claim.text) for claim in report.claims)
    for claim in report.claims:
        mark = "DIFFERS" if claim.text in differ else "ok"
        lines.append(f"  {mark:>7}  {claim.text.ljust(width)}  {claim.value}")
    disagreements = report.differs(CROSS_CHECK)
    agree = "DIFFERS" if disagreements else "ok"
    lines += [
        "",
        "### Cross-checks" if markdown else "Cross-checks",
        "",
        (
            f"  {agree:>7}  Guard counts of the proposal files and the run "
            f"records ({report.cross_checked} counts)"
        ),
        "",
    ]
    differences = [m for m in report.mismatches if m.section != CROSS_CHECK]
    if differences:
        lines.append(f"{len(differences)} of {report.compared} values differ:")
        lines += [f"  {mismatch}" for mismatch in differences]
    else:
        lines.append(f"All {report.compared} values match the paper.")
    if disagreements:
        lines.append(f"{len(disagreements)} guard counts disagree between files:")
        lines += [f"  {mismatch}" for mismatch in disagreements]
    return "\n".join(lines)


def display(path: Path) -> str:
    """Return a path relative to the working directory when it is below it."""
    relative = os.path.relpath(path)
    return path.as_posix() if relative.startswith("..") else Path(relative).as_posix()


def default_root() -> Path:
    """Return the supplement of this clone, or of the working directory."""
    for root in (REPOSITORY / "supplement", Path.cwd() / "supplement"):
        if (root / "runs").is_dir():
            return root
    return Path.cwd() / "supplement"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface.

    Parameters
    ----------
    argv : sequence of str, optional
        Arguments. Defaults to ``sys.argv[1:]``.

    Returns
    -------
    int
        0 when every value agrees, 1 when a value differs, 2 when the records
        cannot be read.
    """
    parser = argparse.ArgumentParser(
        prog="reproduce",
        description="Recompute the paper's tables and claims from the run records.",
    )
    parser.add_argument(
        "--supplement",
        type=Path,
        default=None,
        help="path to the supplementary archive (default: supplement/ of this clone)",
    )
    parser.add_argument("--markdown", action="store_true", help="print Markdown tables")
    args = parser.parse_args(argv)
    try:
        supplement = Supplement(args.supplement or default_root())
    except FileNotFoundError as error:
        print(f"reproduce: {error}", file=sys.stderr)
        return 2
    report = reproduce(supplement)
    print(render(report, markdown=args.markdown))
    return 0 if report.matches else 1


if __name__ == "__main__":
    raise SystemExit(main())
