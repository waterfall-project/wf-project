# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The platform the measures are taken on: the memory of its PostgreSQL, and what it is told.

(US-5380.)

The files of Compose and the Makefile are read for what they say: the settings written for the
PostgreSQL of the service platform, which the production does not take, and where the data of the
report of a version come from, given to the measure.
"""

import pytest
import yaml

from wftools import REPOSITORY

COMPOSE = REPOSITORY / "deploy" / "compose"
SETTINGS = ("shared_buffers=512MB", "work_mem=16MB", "effective_cache_size=4GB")


def postgres(name: str) -> str:
    """Return the service of PostgreSQL of a file of Compose, written out."""
    services = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))["services"]
    return yaml.safe_dump(services["postgres"], width=10_000)


@pytest.mark.story("US-5380")
def test_the_postgresql_of_the_service_platform_takes_the_written_settings() -> None:
    service = postgres("compose.service.yaml")
    assert [setting for setting in SETTINGS if f"-c {setting}" not in service] == []


@pytest.mark.story("US-5380")
def test_the_production_takes_none_of_the_settings_of_the_measure() -> None:
    production = postgres("compose.prod.yaml")
    names = [setting.split("=")[0] for setting in SETTINGS]
    assert [name for name in names if name in production] == []


@pytest.mark.story("US-5380")
def test_the_measure_of_a_version_is_told_where_its_data_come_from() -> None:
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert "\nmeasure-version: export E2E_MEASURE_FROM = $(MEASURE_FROM)\n" in makefile
