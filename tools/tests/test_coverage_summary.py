# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the summary of the job the report of coverage writes, and of the artifact of the matrix.

GitHub refuses a summary over 1024k whole (#7337): it takes the totals and the gaps alone, and the
whole matrix goes to an artifact of the job ``repo / check``. The report itself is tried in
``test_coverage.py``.
"""

from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from wftools import REPOSITORY, coverage, paths, projection, roadmap
from wftools.coverage import Citation
from wftools.records import Record, Records

pytestmark = pytest.mark.story("US-5580")

GITHUB_LIMIT = 1024 * 1024
MATRIX = ".build/coverage.md"


def requirement(
    identifier: str, flexibility: str = "F0", verification: str = "Vérif."
) -> projection.Requirement:
    title = f"Titre de {identifier}"
    return projection.Requirement(
        "4.7", identifier, title, flexibility, "", "", "", "", verification
    )


def test_the_summary_tells_the_gaps_and_no_test_that_covers() -> None:
    covered, lacking, front, skipped, aside, stale, awaited = (
        f"WF-QUA-00{n}0-A" for n in (1, 2, 3, 4, 5, 6, 7)
    )
    requirements = [
        *(requirement(i) for i in (covered, lacking, front, skipped, stale)),
        requirement(aside, "F1"),
        requirement(awaited, verification="Vérifiée en recette."),
    ]
    found = [
        Citation(covered, "backend/tests/t.py::test_covered", "back"),
        Citation(front, "frontend/src/a.test.ts:1", "front"),
        Citation(skipped, "backend/tests/t.py::test_skipped", "back", executed=False),
        Citation(aside, "backend/tests/t.py::test_aside", "back", executed=False),
        Citation("WF-XXX-0010-A", "t::unknown", "back"),
    ]
    held = Records({}, {stale: Record("docs/recette/stale.md", stale, date(2026, 1, 1))}, ())
    result = coverage.with_records(coverage.report(tuple(requirements), found, paths.read()), held)

    text = result.summary(requirements, ["t::unknown: cites WF-XXX-0010-A, unknown"])

    assert "1 exigences F0 couvertes sur 6 ; 1 couvertes par le front seul" in text
    assert (
        "### Exigences F0 non couvertes (4)\n\n"
        f"- `{lacking}` Titre de {lacking}\n"
        f"- `{skipped}` Titre de {skipped}\n"
        f"- `{stale}` Titre de {stale}\n"
        f"- `{awaited}` Titre de {awaited}\n"
    ) in text
    assert f"### Couvertes par le front seul (1)\n\n- `{front}` Titre de {front}\n" in text
    assert (
        "### Procès-verbaux périmés ou attendus (2)\n\n"
        f"- `{stale}` : périmé, `docs/recette/stale.md`\n"
        f"- `{awaited}` : attendu\n"
    ) in text
    assert f"non exécutés seuls (2)\n\n- `{skipped}`\n- `{aside}`\n" in text
    assert "- t::unknown: cites WF-XXX-0010-A, unknown" in text
    assert covered not in text
    assert "test_skipped" not in text
    assert "a.test.ts" not in text


def test_the_report_hands_its_faulty_citations_to_the_summary_of_the_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    def unknown_citation(
        _declaration: paths.Declaration, _repository: Path = Path()
    ) -> list[Citation]:
        return [Citation("WF-XXX-0010-A", "t::unknown", "back")]

    monkeypatch.setattr(coverage, "citations", unknown_citation)
    monkeypatch.setattr(roadmap, "read", lambda: ())
    monkeypatch.setattr(projection, "read", lambda: (requirement("WF-QUA-0010-A"),))

    assert coverage.main([]) == 1

    assert (
        "### Citations et procès-verbaux fautifs (1)\n\n"
        "- t::unknown: cites WF-XXX-0010-A, unknown\n"
    ) in summary.read_text(encoding="utf-8")


def test_the_summary_of_the_repository_holds_with_nothing_covered() -> None:
    # The worst the gaps of requirements can be: the whole document, no citation at all.
    requirements = [r for r in projection.read() if not r.is_example]
    result = coverage.report(tuple(requirements), [], paths.read())

    text = result.summary(requirements, [])

    assert len(text.encode()) < GITHUB_LIMIT
    assert all(f"`{identifier}`" in text for identifier in result.uncovered)
    assert "Résumé coupé" not in text


def test_a_flood_of_faulty_citations_is_cut_under_the_limit_of_github() -> None:
    faults = [f"backend/tests/t.py::test_{n}: cites WF-QUA-0010-A, périmée" for n in range(40_000)]
    result = coverage.report((), [], paths.read())

    text = result.summary([], faults)

    # Two in one step, as a publication writes them, stay under the limit.
    assert 2 * len(text.encode()) <= GITHUB_LIMIT
    assert "### Citations et procès-verbaux fautifs (40000)" in text
    assert text.endswith(
        ", périmée\n\nRésumé coupé : les écarts entiers sont dans le journal "
        "et dans l'artefact du travail.\n"
    )


def test_the_job_keeps_the_whole_matrix_as_an_artifact_even_when_a_check_fails() -> None:
    path = REPOSITORY / ".github" / "workflows" / "repo.yml"
    workflow: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    checks, kept = workflow["jobs"]["check"]["steps"][-2:]
    assert checks == {"run": "make check-repo"}
    assert kept["uses"].startswith("actions/upload-artifact@")
    assert kept["if"] == (f"${{{{ success() || (failure() && hashFiles('{MATRIX}') != '') }}}}")
    assert kept["with"] == {
        "name": "coverage-matrix",
        "path": MATRIX,
        "if-no-files-found": "error",
        "include-hidden-files": True,
        "overwrite": True,
        "retention-days": 14,
    }
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert f"\n\t@$(WFTOOLS).coverage --output {MATRIX}\n" in makefile
