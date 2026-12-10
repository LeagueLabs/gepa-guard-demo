import json
import shutil
from pathlib import Path

import pytest

from gepa_guard_demo.records import Supplement
from gepa_guard_demo.reproduce import CROSS_CHECK, main, reproduce
from guarded_triage import REWRITES, SCENARIOS, Scenario, run

SUPPLEMENT = Path(__file__).resolve().parents[1] / "supplement"
UNGUARDED, MINIBATCH, NOT_DRAWN, FLOOR = SCENARIOS


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    return Path(shutil.copytree(SUPPLEMENT, tmp_path / "supplement"))


@pytest.fixture
def changed_accuracy(archive: Path) -> Path:
    path = archive / "runs" / "guarded-seed2.json"
    data = json.loads(path.read_text())
    data["metrics"]["aggregate_accuracy"] = 0.81
    path.write_text(json.dumps(data))
    return archive


@pytest.fixture
def dropped_proposal(archive: Path) -> Path:
    path = archive / "proposals" / "guarded-seed4.jsonl"
    lines = path.read_text().splitlines()
    floor = next(i for i, line in enumerate(lines) if '"floor"' in line)
    path.write_text("\n".join(lines[:floor] + lines[floor + 1 :]) + "\n")
    return archive


class TestReproduce:
    def test_every_value_matches_the_paper(self) -> None:
        report = reproduce(Supplement(SUPPLEMENT))
        assert report.matches
        assert (report.compared, report.cross_checked) == (173, 30)

    def test_finds_a_changed_value(
        self, changed_accuracy: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--supplement", str(changed_accuracy)]) == 1
        out = capsys.readouterr().out
        assert "3 of 173 values differ:" in out
        assert "Aggregate accuracy, Guarded 2: expected .8186, found .8100" in out

    def test_finds_a_missing_proposal(self, dropped_proposal: Path) -> None:
        report = reproduce(Supplement(dropped_proposal))
        assert {m.where for m in report.differs(CROSS_CHECK)} == {
            "guarded-seed4, proposals",
            "guarded-seed4, vetoed_floor",
        }

    def test_exits_two_without_records(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--supplement", str(tmp_path)]) == 2
        assert "no supplementary archive" in capsys.readouterr().err


class TestExample:
    @pytest.mark.parametrize(
        ("scenario", "admits_loss"),
        [
            pytest.param(UNGUARDED, True, id="unguarded"),
            pytest.param(MINIBATCH, False, id="minibatch"),
            pytest.param(NOT_DRAWN, True, id="not-drawn"),
            pytest.param(FLOOR, False, id="floor"),
        ],
    )
    def test_admits_the_rewrite_that_loses_emergency(
        self, scenario: Scenario, admits_loss: bool
    ) -> None:
        assert (REWRITES[0] in run(scenario).admitted) is admits_loss

    def test_floor_names_the_failed_check(self) -> None:
        outcome = run(FLOOR)
        assert outcome.stats["vetoed_floor"] == 1
        expected = "rejected: protected regression in the floor on emergency"
        assert any(expected in line for line in outcome.rejections)
