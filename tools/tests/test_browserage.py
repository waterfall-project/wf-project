# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The job ``browsers`` warns of a Chrome or an Edge grown old in the work image (#7050)."""

from datetime import date
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY, browserage

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5150")

CHROME = "google-chrome-stable_159.0.8154.112-1_amd64.deb"
EDGE = "microsoft-edge-stable_159.0.4402.72-1_amd64.deb"


def dockerfile(chrome_day: str = "2026-12-17", edge_day: str = "2026-12-18") -> str:
    return (
        f"# published chrome 159.0.8154.112 {chrome_day}\n"
        f"ADD --checksum=sha256:0 https://dl.google.com/linux/chrome/deb/pool/{CHROME} /c\n"
        f"# published edge 159.0.4402.72 {edge_day}\n"
        f"ADD --checksum=sha256:1 https://packages.microsoft.com/repos/edge/pool/{EDGE} /e\n"
    )


def test_two_browsers_published_less_than_eight_weeks_ago_give_no_warning() -> None:
    assert browserage.warnings_of(dockerfile(), date(2027, 2, 11)) == []


def test_a_browser_published_eight_weeks_ago_exactly_is_not_old_yet() -> None:
    assert browserage.warnings_of(dockerfile("2026-12-17", "2026-12-18"), date(2027, 2, 11)) == []


@pytest.mark.parametrize(
    ("today", "old"),
    [
        (date(2027, 2, 12), ["chrome"]),
        (date(2027, 2, 13), ["chrome", "edge"]),
        (date(2027, 6, 1), ["chrome", "edge"]),
    ],
)
def test_each_browser_older_than_eight_weeks_is_warned_of_by_its_own_name(
    today: date, old: list[str]
) -> None:
    said = browserage.warnings_of(dockerfile(), today)
    assert [line.split("::warning::")[1].split()[0] for line in said] == old
    assert all(line.startswith("::warning::") and "weeks ago" in line for line in said)


def test_a_version_raised_without_its_date_is_warned_of() -> None:
    text = dockerfile().replace("159.0.8154.112-1", "160.0.8200.10-1")
    (said,) = browserage.warnings_of(text, date(2027, 1, 1))
    assert "chrome is 160.0.8200.10" in said
    assert "159.0.8154.112" in said


def test_a_browser_without_its_published_line_is_warned_of() -> None:
    text = "\n".join(
        line for line in dockerfile().splitlines() if not line.startswith("# published edge")
    )
    (said,) = browserage.warnings_of(text, date(2027, 1, 1))
    assert "edge 159.0.4402.72" in said
    assert "age is not known" in said


def test_the_real_dockerfile_dates_the_two_versions_it_pins() -> None:
    text = browserage.DOCKERFILE.read_text(encoding="utf-8")
    assert browserage.warnings_of(text, date(2026, 12, 21)) == []


def test_the_command_prints_the_warnings_and_never_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "Dockerfile"
    path.write_text(dockerfile(), encoding="utf-8")
    assert browserage.main([str(path), "--today", "2027-03-01"]) == 0
    assert capsys.readouterr().out.count("::warning::") == 2
    assert browserage.main([str(path), "--today", "2027-01-01"]) == 0
    assert "less than eight weeks" in capsys.readouterr().out
    assert browserage.main([str(tmp_path / "absent"), "--today", "2027-01-01"]) == 0
    assert "::warning::" in capsys.readouterr().out


def test_the_job_browsers_reads_the_age_of_the_browsers_before_it_plays_them() -> None:
    workflow: dict[str, Any] = yaml.safe_load(
        (REPOSITORY / ".github" / "workflows" / "e2e.yml").read_text(encoding="utf-8")
    )
    runs = [step["run"] for step in workflow["jobs"]["browsers"]["steps"] if "run" in step]
    assert runs.index("make browser-age") < runs.index("make e2e-compat")
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert "browser-age:" in makefile
    assert "\t@$(WFTOOLS).browserage" in makefile
