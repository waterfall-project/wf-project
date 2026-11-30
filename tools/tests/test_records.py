# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the records of acceptance, which cover a requirement in place of a test (US-3000).

« Le rapport de couverture cite chacune des exigences F0 du document, avec les tests ou le
procès-verbal qui la couvrent. Le retrait d'un test fait apparaître son exigence parmi les non
couvertes. Une tentative de publication avec une exigence F0 non couverte, ou dont le procès-verbal
est périmé, échoue en la nommant. » (WF-QUA-0010-A)
"""

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from test_coverage import DECLARATION, document

from wftools import coverage, paths, projection, records, roadmap
from wftools.coverage import Citation

if TYPE_CHECKING:
    from collections.abc import Iterable

pytestmark = [pytest.mark.requirement("WF-QUA-0010-A"), pytest.mark.story("US-3000")]

RECORDED = "WF-EXP-0060-A"
HISTORY = """\
| Révision | Date | Objet | Auteur |
|:--:|:--:|----|:--:|
| 1.0.0 | 17/09/2026 | Document initial | bengeek |
| 1.0.3 | 08/11/2026 | Corrections : WF-EXP-0060, WF-DAT-0100 | bengeek |
| 1.0.7 | 18/11/2026 | Corrections : WF-EXP-0060 ; WF-ADM-0010 (nouvelle) | bengeek |
"""


def folder_of(tmp_path: Path, *names: str) -> Path:
    """Make a ``docs/recette`` that holds these files, and a specification telling the history."""
    folder = tmp_path / "recette"
    folder.mkdir()
    for name in names:
        (folder / name).write_text("# Procès-verbal\n", encoding="utf-8")
    (tmp_path / "spec.md").write_text(HISTORY, encoding="utf-8")
    return folder


def read(tmp_path: Path, *names: str) -> records.Records:
    folder = folder_of(tmp_path, *names)
    requirements = document((RECORDED, "F0"), ("WF-DAT-0100-A", "F0"))
    return records.read(requirements, folder, tmp_path / "spec.md")


def test_the_revisions_of_a_requirement_are_the_rows_of_the_history_that_name_it() -> None:
    found = records.revisions(HISTORY)
    assert found["WF-EXP-0060"] == [date(2026, 11, 8), date(2026, 11, 18)]
    assert found["WF-ADM-0010"] == [date(2026, 11, 18)]
    assert records.previous_version(found["WF-EXP-0060"]) == date(2026, 11, 8)
    assert records.previous_version(found["WF-ADM-0010"]) is None
    assert records.previous_version([]) is None


def test_the_history_of_the_specification_of_the_repository_is_read_row_by_row() -> None:
    # WF-QUA-0050 is named by the revision 1.0.7 of 18/11/2026, among others.
    found = records.revisions(records.SPECIFICATION.read_text(encoding="utf-8"))
    assert date(2026, 11, 18) in found["WF-QUA-0050"]


def test_a_record_dated_after_the_previous_version_of_its_requirement_stands(
    tmp_path: Path,
) -> None:
    # Taken between the previous version (08/11) and the current one (18/11): it stands.
    found = read(tmp_path, "WF-EXP-0060-2026-11-10.md")
    assert found.current[RECORDED].path == "recette/WF-EXP-0060-2026-11-10.md"
    assert found.outdated == {}
    assert found.errors == ()


def test_a_record_dated_the_day_of_the_previous_version_stands(tmp_path: Path) -> None:
    assert RECORDED in read(tmp_path, "WF-EXP-0060-2026-11-08.md").current


def test_a_record_that_precedes_the_previous_version_of_its_requirement_is_out_of_date(
    tmp_path: Path,
) -> None:
    found = read(tmp_path, "WF-EXP-0060-2026-11-07.md")
    assert found.current == {}
    assert found.outdated[RECORDED].held == date(2026, 11, 7)


def test_a_requirement_without_a_previous_version_has_no_record_out_of_date(
    tmp_path: Path,
) -> None:
    found = read(tmp_path, "WF-DAT-0100-2020-01-01.md")
    assert "WF-DAT-0100-A" in found.current


def test_the_latest_record_of_a_requirement_counts(tmp_path: Path) -> None:
    found = read(tmp_path, "WF-EXP-0060-2026-11-07.md", "WF-EXP-0060-2026-12-03.md")
    assert found.current[RECORDED].held == date(2026, 12, 3)
    assert found.outdated == {}


def test_a_record_that_names_a_revision_the_document_moved_past_is_out_of_date(
    tmp_path: Path,
) -> None:
    found = read(tmp_path, "WF-EXP-0060-B-2026-12-03.md")
    assert found.current == {}
    assert found.outdated[RECORDED].held == date(2026, 12, 3)


def test_a_record_of_the_current_revision_stands(tmp_path: Path) -> None:
    assert RECORDED in read(tmp_path, "WF-EXP-0060-A-2026-12-03.md").current


def test_the_template_of_a_record_is_no_record(tmp_path: Path) -> None:
    found = read(tmp_path, "WF-EXP-0060-AAAA-MM-JJ.md")
    assert (found.current, found.outdated, found.errors) == ({}, {}, ())


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("WF-XXX-0001-2026-12-03.md", "named for a requirement of the document"),
        ("WF-EXP-0060-2026-13-45.md", "no day of the calendar"),
        ("WF-EXP-0060-demain.md", "named for a requirement of the document"),
    ],
)
def test_a_file_named_like_a_record_that_is_not_one_is_an_error(
    tmp_path: Path, name: str, said: str
) -> None:
    found = read(tmp_path, name)
    assert found.current == {}
    assert len(found.errors) == 1
    assert name in found.errors[0]
    assert said in found.errors[0]


def test_a_folder_that_does_not_exist_holds_no_record(tmp_path: Path) -> None:
    found = records.read(document((RECORDED, "F0")), tmp_path / "absent", tmp_path / "none.md")
    assert (found.current, found.outdated, found.errors) == ({}, {}, ())


def test_the_repository_holds_the_template_and_no_record_in_error() -> None:
    folder = records.RECORDS
    assert (folder / "WF-EXP-0060-AAAA-MM-JJ.md").is_file()
    assert records.read(projection.read()).errors == ()


# The report: a record in place of a test.


def test_a_record_covers_a_requirement_verified_at_acceptance_in_place_of_a_test(
    tmp_path: Path,
) -> None:
    requirements = document(("WF-EXP-0060-A", "F0"), verification="Vérifiée en recette. Un test.")
    held = read(tmp_path, "WF-EXP-0060-2026-12-03.md")
    result = coverage.with_records(coverage.report(requirements, [], DECLARATION), held)
    assert result.uncovered == []
    assert result.acceptance == []
    assert result.missing == []
    table = result.markdown(list(requirements))
    assert "procès-verbal `recette/WF-EXP-0060-2026-12-03.md`, du 2026-12-03" in table


def test_without_its_record_the_requirement_appears_among_the_uncovered(tmp_path: Path) -> None:
    requirements = document(("WF-EXP-0060-A", "F0"), verification="Vérifiée en recette. Un test.")
    held = read(tmp_path, "WF-EXP-0060-2026-12-03.md")
    assert (
        coverage.with_records(coverage.report(requirements, [], DECLARATION), held).uncovered == []
    )
    retired = coverage.report(requirements, [], DECLARATION)
    assert retired.uncovered == ["WF-EXP-0060-A"]
    assert "procès-verbal attendu" in retired.markdown(list(requirements))


def test_a_record_out_of_date_covers_nothing_and_the_report_says_so(tmp_path: Path) -> None:
    requirements = document(("WF-EXP-0060-A", "F0"), verification="Vérifiée en recette. Un test.")
    held = read(tmp_path, "WF-EXP-0060-2026-11-07.md")
    result = coverage.with_records(coverage.report(requirements, [], DECLARATION), held)
    assert result.uncovered == ["WF-EXP-0060-A"]
    assert "périmé, antérieur à la version précédente de l'exigence" in result.markdown(
        list(requirements)
    )


def test_a_requirement_covered_by_a_test_and_a_record_lists_both(tmp_path: Path) -> None:
    requirements = document(("WF-EXP-0060-A", "F0"))
    held = read(tmp_path, "WF-EXP-0060-2026-12-03.md")
    cited = [Citation("WF-EXP-0060-A", "backend/tests/test_a.py::test_a", "back")]
    table = coverage.with_records(coverage.report(requirements, cited, DECLARATION), held).markdown(
        list(requirements)
    )
    assert "`backend/tests/test_a.py::test_a`<br>procès-verbal `recette/WF-EXP-0060" in table


def prepared(
    monkeypatch: pytest.MonkeyPatch,
    held: records.Records,
    verification: str = "Vérifiée en recette.",
) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def no_citation(_declaration: paths.Declaration, _repository: Path = Path()) -> list[Citation]:
        return []

    monkeypatch.setattr(coverage, "citations", no_citation)
    monkeypatch.setattr(roadmap, "read", lambda: ())
    monkeypatch.setattr(
        projection, "read", lambda: document((RECORDED, "F0"), verification=verification)
    )

    def stored(_requirements: Iterable[projection.Requirement]) -> records.Records:
        return held

    monkeypatch.setattr(records, "read", stored)


def test_a_publication_with_an_f0_requirement_whose_record_is_out_of_date_fails_naming_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared(monkeypatch, read(tmp_path, "WF-EXP-0060-2026-11-07.md"))
    assert coverage.main([]) == 0
    assert coverage.main(["--release"]) == 1
    assert f"not covered: {RECORDED} (record of acceptance out of date)" in capsys.readouterr().err


def test_a_publication_with_a_requirement_whose_record_is_missing_fails_naming_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared(monkeypatch, read(tmp_path))
    assert coverage.main(["--release"]) == 1
    assert f"not covered: {RECORDED} (verified at acceptance: no record yet)" in (
        capsys.readouterr().err
    )


def test_a_publication_with_the_record_of_the_requirement_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prepared(monkeypatch, read(tmp_path, "WF-EXP-0060-2026-12-03.md"))
    assert coverage.main(["--release"]) == 0


def test_a_record_named_for_no_requirement_fails_the_report_even_before_a_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared(monkeypatch, read(tmp_path, "WF-XXX-0001-2026-12-03.md"))
    assert coverage.main([]) == 1
    assert "WF-XXX-0001-2026-12-03.md" in capsys.readouterr().err


def test_the_report_is_written_where_the_publication_keeps_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prepared(monkeypatch, read(tmp_path, "WF-EXP-0060-2026-12-03.md"))
    written = tmp_path / "reports" / "coverage.md"
    assert coverage.main(["--output", str(written)]) == 0
    text = written.read_text(encoding="utf-8")
    assert "## Couverture des exigences par les tests" in text
    assert "procès-verbal `recette/WF-EXP-0060-2026-12-03.md`" in text
