# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The back offers no exchange outside the closed list of the contract (WF-INTF-0150, US-2780/L3).

An import is served by the format its kind registers, an export by its exporter: what the API and
the worker register is all that the back can read from or write to a file of a project. Each kind is
one of the enumerations of the contract, ``ExchangeKind`` and ``ExportKind``, which a test of the
tools (``tools/tests/test_exchange_flows.py``) confronts with the table of the flows of the
specification: the formats and the exporters registered are exactly those, and none is the
portfolio's but the detail of its aggregated workload, a workbook out of the table (US-4270/L2).
That every entry point registers them all, ``test_registries.py`` proves.
"""

import importlib

import pytest

from waterfall.api.contract import models
from waterfall.core.exchanges.interface import exporters, formats

# What registers the formats and the exporters: the entry points of the API and of the worker.
ENTRY_POINTS = ("waterfall.api.app", "waterfall.worker.main")
# The one exporter of the portfolio: the detail of its aggregated workload, a workbook that is no
# exchange of data of a project and is not imported again (WF-IHM-0130, US-4270/L2).
PORTFOLIO_EXPORTS = {"portfolio_workload_detail"}


@pytest.fixture(scope="module", autouse=True)
def registered() -> None:
    for each in ENTRY_POINTS:
        importlib.import_module(each)


@pytest.mark.requirement("WF-INTF-0150-A")
def test_each_import_the_back_serves_is_a_kind_of_the_closed_list_of_the_contract() -> None:
    assert sorted(formats()) == sorted(member.value for member in models.ExchangeKind)


@pytest.mark.requirement("WF-INTF-0150-A")
def test_each_export_the_back_serves_is_a_kind_of_the_closed_list_of_the_contract() -> None:
    declared = {member.value for member in models.ExportKind}
    assert sorted(exporters()) == sorted(declared)


@pytest.mark.requirement("WF-INTF-0150-A")
def test_no_format_is_the_portfolios_and_its_one_exporter_is_the_detail_of_its_workload() -> None:
    # « les exports d'images et les sauvegardes sont les seules fonctions d'échange hors tableau » :
    # the portfolio imports nothing, and exports the detail of its aggregated workload alone, which
    # WF-INTF-0150 counts with the exported images (WF-IHM-0130), never a flow of the table.
    owners = {type(each).__module__ for each in formats().values()}
    assert owners
    assert not any(owner.startswith("waterfall.core.portfolio") for owner in owners)
    of_portfolio = {
        kind
        for kind, each in exporters().items()
        if type(each).__module__.startswith("waterfall.core.portfolio")
    }
    assert of_portfolio == PORTFOLIO_EXPORTS
