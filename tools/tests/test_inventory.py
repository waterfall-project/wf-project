# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the inventory of the contract."""

from typing import TYPE_CHECKING

import inventory
import pytest

if TYPE_CHECKING:
    from pathlib import Path


def test_the_inventory_reads_the_contract_and_neither_its_bundle_nor_its_lint_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in (
        "openapi.yaml",
        "paths/projects.yaml",
        "components/schemas/projects.yaml",
        "waterfall.bundle.yaml",
        "redocly.yaml",
        "tools/settings.yaml",
    ):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("", encoding="utf-8")
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    read = [path.relative_to(tmp_path).as_posix() for path in inventory.contract_sources()]

    assert read == ["openapi.yaml", "paths/projects.yaml", "components/schemas/projects.yaml"]


def _paths(root: Path, *families: str) -> None:
    for family in families:
        (root / "paths" / f"{family}.yaml").parent.mkdir(parents=True, exist_ok=True)
        (root / "paths" / f"{family}.yaml").write_text("", encoding="utf-8")


def test_the_inventory_fails_naming_a_family_of_paths_it_does_not_declare(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A family it did not declare would escape the check that each operation cites a requirement,
    # without a word (#538): the inventory names it and writes nothing.
    _paths(tmp_path, *(family for family, _ in inventory.FAMILIES), "invoices", "nested/notes")
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    assert inventory.unknown_path_files() == ["paths/invoices.yaml", "paths/nested/notes.yaml"]
    assert inventory.main() == 1
    assert "paths/invoices.yaml" in capsys.readouterr().err
    assert not (tmp_path / "INVENTORY.md").exists()


def test_the_inventory_counts_no_file_an_editor_leaves_beside_the_families_as_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _paths(tmp_path, *(family for family, _ in inventory.FAMILIES))
    for name in (".revisions.yaml.swp", ".backup.yaml", "README.txt", ".old/risks.yaml"):
        (tmp_path / "paths" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "paths" / name).write_text("", encoding="utf-8")
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    assert inventory.unknown_path_files() == []


def test_the_inventory_fails_naming_a_declared_family_without_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _paths(tmp_path, *(family for family, _ in inventory.FAMILIES if family != "audit"))
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    assert inventory.unknown_path_files() == ["paths/audit.yaml"]
    assert inventory.main() == 1


def test_the_inventory_fails_naming_a_path_the_root_forgets_or_one_it_refers_to_in_vain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A path written in paths/ and forgotten in the root escapes the bundle, Redocly, the client,
    # the models and the fake back, while the inventory lists it (#845): it is named, nothing
    # is written.
    _paths(tmp_path, *(family for family, _ in inventory.FAMILIES))
    (tmp_path / "paths" / "access.yaml").write_text(
        "/users:\n  get: {}\n/users/{user_id}/password-link:\n  post: {}\n", encoding="utf-8"
    )
    (tmp_path / "openapi.yaml").write_text(
        "paths:\n"
        "  /users:\n    $ref: ./paths/access.yaml#/~1users\n"
        "  /roles:\n    $ref: ./paths/access.yaml#/~1roles\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    assert inventory.unreferenced_paths() == [
        "openapi.yaml refers to /roles in paths/access.yaml, which has no such path",
        "paths/access.yaml /users/{user_id}/password-link is not referred to by openapi.yaml",
    ]
    assert inventory.main() == 1
    assert "/users/{user_id}/password-link" in capsys.readouterr().err
    assert not (tmp_path / "INVENTORY.md").exists()


def test_every_path_of_the_contract_is_reached_from_its_root() -> None:
    assert inventory.unreferenced_paths() == []


def test_the_families_of_the_inventory_are_the_files_of_the_contract() -> None:
    assert inventory.unknown_path_files() == []


OPERATION = """/projects/{project_id}/nodes:
  get:
    operationId: listNodes
    tags: [revisions]
    summary: Arbre commun de la structure
    description: >-
      Les mêmes tâches, vues du côté du temps ou du côté de l'argent (WF-DEV-0020).

      Une grille arborescente ne se trie pas (WF-IHM-0060).
    parameters:
      - name: sort_by
        in: query
        description: >-
          Colonne du tri (WF-IHM-0130).
    responses:
      '200':
        description: Nœuds (WF-PLA-0080).
  post:
    operationId: createNode
    tags: [revisions]
    summary: Créer une tâche (WF-DEV-0050)
    responses:
      '201':
        description: Créé.
"""


def test_a_requirement_cited_in_a_later_paragraph_of_a_description_is_the_operations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A folded description reads whole, its blank lines included, even after `tags`; what its
    # parameters and its responses cite is not the operation's.
    _paths(tmp_path, *(family for family, _ in inventory.FAMILIES))
    (tmp_path / "paths" / "revisions.yaml").write_text(OPERATION, encoding="utf-8")
    monkeypatch.setattr(inventory, "ROOT", tmp_path)

    cited = {o.identifier: o.requirements for o in inventory.operations()}

    assert cited == {
        "listNodes": ("WF-DEV-0020", "WF-IHM-0060"),
        "createNode": ("WF-DEV-0050",),
    }


def _contract(root: Path, files: dict[str, str]) -> Path:
    """Write a contract under `root/docs/api` and its fixtures under `root/fixtures/api`."""
    api = root / "docs" / "api"
    for name, text in files.items():
        target = (api / name) if not name.startswith("fixtures/") else (root / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return api


CONTRACT = {
    "openapi.yaml": "paths:\n  /a:\n    $ref: ./paths/projects.yaml#/~1a\n",
    "paths/projects.yaml": (
        "/a:\n  get:\n    parameters:\n      - $ref: ../components/parameters.yaml#/Limit\n"
        "    responses:\n      '200':\n        description: ok\n        content:\n"
        "          application/json:\n            schema: { $ref: ../components/schemas/"
        "projects.yaml#/Project }\n            examples:\n              one: "
        "{ $ref: ../../../fixtures/api/project.json }\n      '404':\n"
        "        $ref: ../components/responses.yaml#/NotFound\n"
    ),
    "components/parameters.yaml": "Limit:\n  name: limit\n  in: query\n",
    "components/responses.yaml": (
        "NotFound:\n  description: x\n  content:\n    application/problem+json:\n"
        "      schema: { $ref: common.yaml#/Problem }\n"
    ),
    "components/common.yaml": "Problem:\n  type: object\n",
    "components/schemas/projects.yaml": (
        "Project:\n  type: object\n  properties:\n    code: { $ref: '#/Code' }\n"
        "Code:\n  type: string\n"
    ),
    "fixtures/api/project.json": "{}",
}


def _sealed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **changes: str) -> list[str]:
    api = _contract(tmp_path, {**CONTRACT, **changes})
    monkeypatch.setattr(inventory, "ROOT", api)
    return inventory.unreferenced_components()


def test_a_contract_whose_components_are_all_referred_to_has_no_dead_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CTA-07: a schema reached through another, a response, a parameter and an example, all cited.
    assert _sealed(tmp_path, monkeypatch) == []


@pytest.mark.parametrize(
    ("changes", "dead"),
    [
        (
            {
                "components/schemas/projects.yaml": CONTRACT["components/schemas/projects.yaml"]
                + "ProjectSummary:\n  type: object\n"
            },
            "components/schemas/projects.yaml ProjectSummary",
        ),
        (
            {
                "components/common.yaml": CONTRACT["components/common.yaml"]
                + "ActiveFlag:\n  type: boolean\n"
            },
            "components/common.yaml ActiveFlag",
        ),
        (
            {
                "components/responses.yaml": CONTRACT["components/responses.yaml"]
                + "Conflict:\n  description: y\n"
            },
            "components/responses.yaml Conflict",
        ),
        (
            {
                "components/parameters.yaml": CONTRACT["components/parameters.yaml"]
                + "Offset:\n  name: offset\n  in: query\n"
            },
            "components/parameters.yaml Offset",
        ),
        ({"fixtures/api/orphan.json": "{}"}, "fixtures/api/orphan.json"),
        ({"fixtures/api/volume/orphan.json": "{}"}, "fixtures/api/volume/orphan.json"),
    ],
)
def test_a_component_of_each_kind_that_nothing_refers_to_fails_the_inventory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, str],
    dead: str,
) -> None:
    found = _sealed(tmp_path, monkeypatch, **changes)

    assert [line.removesuffix(" is referred to by nothing") for line in found] == [dead]
    for family, _ in inventory.FAMILIES:
        file = tmp_path / "docs" / "api" / "paths" / f"{family}.yaml"
        if not file.exists():
            file.write_text("", encoding="utf-8")
    assert inventory.main() == 1
    assert dead in capsys.readouterr().err


def test_a_schema_only_a_discriminator_mapping_names_is_not_dead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The mapping cites its schemas by a pointer, not by a `$ref` (US-4540 sets discriminators).
    changes = {
        "components/schemas/projects.yaml": CONTRACT["components/schemas/projects.yaml"]
        + "Shape:\n  oneOf: []\n  discriminator:\n    propertyName: kind\n    mapping:\n"
        "      round: '#/Round'\nRound:\n  type: object\n",
        "paths/projects.yaml": CONTRACT["paths/projects.yaml"]
        + "/b:\n  get:\n    responses:\n      '200':\n        description: ok\n"
        "        content:\n          application/json:\n            schema: "
        "{ $ref: ../components/schemas/projects.yaml#/Shape }\n",
    }

    assert _sealed(tmp_path, monkeypatch, **changes) == []


def test_a_schema_a_discriminator_mapping_names_bare_is_not_dead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CTB-14: OpenAPI admits `round: Round`, a bare name, read as a schema of the same file.
    changes = {
        "components/schemas/projects.yaml": CONTRACT["components/schemas/projects.yaml"]
        + "Shape:\n  oneOf: []\n  discriminator:\n    propertyName: kind\n    mapping:\n"
        "      round: Round\nRound:\n  type: object\n",
        "paths/projects.yaml": CONTRACT["paths/projects.yaml"]
        + "/b:\n  get:\n    responses:\n      '200':\n        description: ok\n"
        "        content:\n          application/json:\n            schema: "
        "{ $ref: ../components/schemas/projects.yaml#/Shape }\n",
    }

    assert _sealed(tmp_path, monkeypatch, **changes) == []


def test_a_schema_no_discriminator_mapping_names_is_dead_still(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    changes = {
        "components/schemas/projects.yaml": CONTRACT["components/schemas/projects.yaml"]
        + "Round:\n  type: object\n"
    }

    assert _sealed(tmp_path, monkeypatch, **changes) == [
        "components/schemas/projects.yaml Round is referred to by nothing"
    ]


def test_every_file_declared_as_no_example_exists_in_the_fixtures() -> None:
    # A stale entry of `NOT_EXAMPLES` would excuse, silently, a file of the same name written later.
    fixtures = inventory.ROOT.parent.parent / "fixtures" / "api"

    assert [name for name in inventory.NOT_EXAMPLES if not (fixtures / name).is_file()] == []


def test_a_component_only_a_dead_one_refers_to_is_dead_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    changes = {
        "components/schemas/projects.yaml": CONTRACT["components/schemas/projects.yaml"]
        + "Summary:\n  properties:\n    flag: { $ref: ../common.yaml#/Flag }\n",
        "components/common.yaml": CONTRACT["components/common.yaml"] + "Flag:\n  type: boolean\n",
    }

    found = _sealed(tmp_path, monkeypatch, **changes)

    assert [line.split(" is ")[0] for line in found] == [
        "components/common.yaml Flag",
        "components/schemas/projects.yaml Summary",
    ]


def test_the_data_files_of_the_tests_declared_as_no_example_need_no_reference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _sealed(tmp_path, monkeypatch, **{"fixtures/api/witness_costs.json": "{}"}) == []


def test_the_contract_of_the_repository_has_no_component_nothing_refers_to() -> None:
    # CTA-07: the dead components the first lot removed stay removed.
    assert inventory.unreferenced_components() == []
