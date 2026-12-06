# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A figure of a workbook with more decimals than its column is rounded by the import (US-4040).

The import of an estimate rounds the hours to the hundredth, the quantity to the ten-thousandth and
the unit disbursement to the cent, the half away from zero, before it judges the line: the line is
neither rejected nor signalled, the second import of the same file shows no line changed, and the
amount kept is the product of the figures kept (#3338).
"""

from typing import TYPE_CHECKING, Any

import estimate_import_support as support
import pytest
import test_estimate_import_application as application
from estimate_import_support import analysed_import, as_exported, two_tasks, workbook
from estimate_support import Costing, Lines, costing
from imports_trial import read
from test_decimal_precision import inflated

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Scene
    from support import ContractClient

    from waterfall.worker.runner import Worker

import_services, api = application.import_services, application.api
stage, tree, worker = application.stage, application.tree, application.worker
DISBURSEMENT_CELL = support.HEADERS.index("Débours unitaire")


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, the labour rated 100.00 for the year."""
    return costing(stage.database, rate="100.00")


@pytest.fixture
def held(tree: Tree, costs: Costing, stage: Scene) -> dict[str, Any]:
    """Give a structure of two tasks, a labour line and a line of material under the first."""
    return two_tasks(tree, costs, stage)


def twice(
    api: ContractClient, stage: Scene, worker: Worker, rows: list[list[Any]], held: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Import a workbook, apply it, import it again; give the first report and the second."""
    content = workbook(rows, held["tasks"])
    first = analysed_import(api, stage, worker, content)
    report = read(api, stage, first)["report"]
    application.applied_now(api, stage, worker, first)
    again = analysed_import(api, stage, worker, content)
    return report, read(api, stage, again)["report"]


@pytest.mark.requirement("WF-INTF-0100-A")
@pytest.mark.story("US-4040")
def test_hours_of_7_333_are_imported_as_7_33_and_the_second_import_changes_nothing(
    api: ContractClient, stage: Scene, worker: Worker, tree: Tree, held: dict[str, Any]
) -> None:
    # « un classeur dont une charge vaut 7,333 est importé deux fois : la charge est arrondie à
    # 7,33 […], la ligne n'est ni rejetée ni signalée, et le second import ne présente aucune ligne
    # modifiée »
    rows = as_exported(held, {"Heures": 7.333})
    first, second = twice(api, stage, worker, rows, held)
    assert first["rejected"] == []
    assert [each["change"] for each in first["differences"]] == ["updated"]
    assert (second["differences"], second["rejected"]) == ([], [])
    assert second["unchanged_count"] == 2
    line = application.estimate_lines(tree.items())[held["labour"]["lineage_id"]][1]
    assert line["hours"] == "7.33"


@pytest.mark.requirement("WF-INTF-0100-A")
@pytest.mark.story("US-4040")
def test_a_quantity_of_five_decimals_is_rounded_to_four_and_the_second_import_changes_nothing(
    api: ContractClient, stage: Scene, worker: Worker, tree: Tree, held: dict[str, Any]
) -> None:
    rows = as_exported(held, {"Quantité": 1.00005})
    first, second = twice(api, stage, worker, rows, held)
    assert first["rejected"] == []
    assert (second["differences"], second["rejected"], second["unchanged_count"]) == ([], [], 2)
    line = application.estimate_lines(tree.items())[held["labour"]["lineage_id"]][1]
    assert line["quantity"] == "1.0001"


@pytest.mark.requirement("WF-INTF-0100-A")
@pytest.mark.story("US-4040")
def test_a_disbursement_of_three_decimals_is_rounded_to_the_cent_and_the_second_import_is_the_same(
    api: ContractClient, stage: Scene, worker: Worker, tree: Tree, held: dict[str, Any]
) -> None:
    rows = as_exported(held)
    rows[1][DISBURSEMENT_CELL] = 350.005
    first, second = twice(api, stage, worker, rows, held)
    assert first["rejected"] == []
    assert (second["differences"], second["rejected"], second["unchanged_count"]) == ([], [], 2)
    line = application.estimate_lines(tree.items())[held["material"]["lineage_id"]][1]
    assert (line["unit_disbursement"], line["base_amount"]) == ("350.01", "350.01")


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.requirement("WF-INTF-0100-A")
@pytest.mark.story("US-4040")
def test_hours_of_7_455_on_a_thousand_units_at_100_are_refused_typed_and_worth_746000_imported(
    api: ContractClient, stage: Scene, worker: Worker, tree: Tree, held: dict[str, Any]
) -> None:
    # Le scénario de #3338 : 745 500,00 devenait 746 000,00 sans saisie. Saisie, la charge est
    # refusée ; importée, elle vaut 7,46 h et la ligne 746 000,00, à l'import comme après le
    # premier rechiffrage.
    line = held["labour"]
    typed = Lines(tree).change(line, quantity="1000", hours="7.455")
    assert typed.status_code == 422
    assert [each["pointer"] for each in typed.json()["fields"]] == ["/hours"]
    rows = as_exported(held, {"Quantité": 1000, "Heures": 7.455})
    application.applied(api, stage, worker, workbook(rows, held["tasks"]))
    kept = application.estimate_lines(tree.items())[line["lineage_id"]][1]
    assert (kept["hours"], kept["base_amount"]) == ("7.46", "746000.00")
    assert inflated(api, stage, "0.03").status_code == 200
    again = application.estimate_lines(tree.items())[line["lineage_id"]][1]
    assert (again["base_amount"], again["reestimated_amount"]) == ("746000.00", "746000.00")
