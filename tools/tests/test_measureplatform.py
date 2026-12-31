# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The platform the measures are taken on: the memory of its PostgreSQL, and what it is told.

(US-5380.)

The script that starts the PostgreSQL of the service platform is run for the settings it hands to
the server; the file that leaves them to the image for a measure is held to differ by them alone.
The file of Compose of the production and the Makefile are read for what they say: the production
takes none of these settings, and the measure is told where the data of the report of a version
come from.
"""

import os
import subprocess
from itertools import pairwise

import pytest
import yaml

from wftools import REPOSITORY, slots

COMPOSE = REPOSITORY / "deploy" / "compose"
SETTINGS = ("shared_buffers=512MB", "work_mem=16MB", "effective_cache_size=4GB")


def postgres(name: str) -> str:
    """Return the service of PostgreSQL of a file of Compose, written out."""
    services = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))["services"]
    return yaml.safe_dump(services["postgres"], width=10_000)


def settings_handed(name: str) -> list[str]:
    """Return the `-c` settings the entrypoint of PostgreSQL of a file of Compose hands over."""
    services = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))["services"]
    shell, option, script = services["postgres"]["entrypoint"]
    # Compose's $$ unescaped, the server of the image shown in place of being started.
    shown = subprocess.run(
        [shell, option, script.replace("$$", "$").replace("exec docker-entrypoint.sh", "echo")],
        env={"WATERFALL_API_PROCESSES": "4"},
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [value for flag, value in pairwise(shown) if flag == "-c"]


@pytest.mark.story("US-5380")
def test_the_postgresql_of_the_service_platform_takes_the_written_settings() -> None:
    # Each parameter once: the server takes the last value of one given twice.
    names = {setting.partition("=")[0] for setting in SETTINGS}
    handed = settings_handed("compose.service.yaml")
    taken = [value for value in handed if value.partition("=")[0] in names]
    assert sorted(taken) == sorted(SETTINGS)


@pytest.mark.story("US-5380")
def test_the_production_takes_none_of_the_settings_of_the_measure() -> None:
    production = postgres("compose.prod.yaml")
    names = [setting.split("=")[0] for setting in SETTINGS]
    assert [name for name in names if name in production] == []


@pytest.mark.story("US-5380")
def test_the_measure_of_a_version_is_told_where_its_data_come_from() -> None:
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert "\nmeasure-version: export E2E_MEASURE_FROM = $(MEASURE_FROM)\n" in makefile


IMAGE_POSTGRES = "compose.measure-image-postgres.yaml"


def played(target: str, *variables: str) -> subprocess.CompletedProcess[str]:
    """Return what `make` would play for a target, with some variables."""
    outer = ("MAKEFLAGS", "MAKELEVEL", "MFLAGS", "MAKEOVERRIDES", "MEASURE_POSTGRES")
    environment = {name: value for name, value in os.environ.items() if name not in outer}
    return subprocess.run(
        ["make", "-n", "--no-print-directory", target, *variables],
        cwd=REPOSITORY,
        env=environment | slots.variables(0),  # the slot's variables: no register is asked
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5380")
def test_the_postgresql_of_the_image_differs_from_the_platform_by_the_three_settings_alone() -> (
    None
):
    base = yaml.safe_load((COMPOSE / "compose.service.yaml").read_text(encoding="utf-8"))
    override = yaml.safe_load((COMPOSE / IMAGE_POSTGRES).read_text(encoding="utf-8"))
    shell, option, script = base["services"]["postgres"]["entrypoint"]
    for setting in SETTINGS:
        assert script.count(f" -c {setting}") == 1
        script = script.replace(f" -c {setting}", "")
    assert override == {"services": {"postgres": {"entrypoint": [shell, option, script]}}}


@pytest.mark.story("US-5380")
@pytest.mark.parametrize("target", ["service-up", "service-reference-restore"])
def test_the_platform_takes_the_postgresql_of_the_image_only_when_asked(target: str) -> None:
    assert IMAGE_POSTGRES not in played(target).stdout
    asked = played(target, "MEASURE_POSTGRES=image")
    commands = [line for line in asked.stdout.splitlines() if "compose.service.yaml" in line]
    assert commands, asked.stderr
    assert all(f"-f deploy/compose/{IMAGE_POSTGRES}" in line for line in commands)
    refused = played(target, "MEASURE_POSTGRES=imgae")
    assert refused.returncode != 0
    assert "unknown MEASURE_POSTGRES: imgae" in refused.stderr
