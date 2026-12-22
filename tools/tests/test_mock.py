# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the variant of the contract the fake back serves."""

import json
import subprocess
from pathlib import Path
from typing import Any, cast

import pytest

from wftools import mock

CONTRACT: dict[str, object] = {
    "openapi": "3.1.0",
    "servers": [{"url": "/api/v1"}],
    "security": [{"bearer": []}],
    "paths": {
        "/projects": {
            "parameters": [],
            "get": {
                "operationId": "listProjects",
                "security": [{"bearer": []}],
                "responses": {"200": {"description": "ok"}},
            },
        },
        "/health": {"get": {"operationId": "getLiveness", "security": [], "responses": {}}},
    },
}


def paths_of(contract: dict[str, object]) -> dict[str, dict[str, dict[str, object]]]:
    """Return the paths of a contract, typed."""
    return cast("dict[str, dict[str, dict[str, object]]]", contract["paths"])


def test_paths_are_served_under_the_prefix_of_the_server() -> None:
    assert list(paths_of(mock.derive(CONTRACT))) == ["/api/v1/projects", "/api/v1/health"]


def test_no_bearer_token_is_required() -> None:
    derived = mock.derive(CONTRACT)
    assert "security" not in derived
    assert "security" not in json.dumps(derived["paths"])


def test_responses_are_left_as_the_contract_writes_them() -> None:
    operation = paths_of(mock.derive(CONTRACT))["/api/v1/projects"]["get"]
    assert operation == {
        "operationId": "listProjects",
        "responses": {"200": {"description": "ok"}},
    }


def test_the_file_is_rewritten_in_place(tmp_path: Path) -> None:
    bundle = tmp_path / "contract.json"
    bundle.write_text(json.dumps(CONTRACT), encoding="utf-8")
    assert mock.main([str(bundle)]) == 0
    assert "/api/v1/projects" in json.loads(bundle.read_text(encoding="utf-8"))["paths"]


STRUCTURES = "/projects/{project_id}/revisions/{revision_id}/structures"
AMENDMENT = "01926f3a-7c00-7000-8000-000000000203"


def amendments_contract() -> dict[str, object]:
    """Return a contract that lists a main structure and an amendment, and reads their nodes."""
    listed = [
        {"structure_id": "main", "kind": "main"},
        {"structure_id": AMENDMENT, "kind": "amendment"},
    ]
    examples = {"witness": {"$ref": "#/x/witness"}, "amendment": {"$ref": "#/x/amendment"}}
    listing = {"witness": {"$ref": "#/components/examples/structures"}}
    return {
        "servers": [{"url": "/api/v1"}],
        "components": {"examples": {"structures": {"value": listed}}},
        "paths": {
            STRUCTURES: {
                "get": {
                    "responses": {
                        "200": {"content": {"application/json": {"examples": listing}}},
                    }
                }
            },
            f"{STRUCTURES}/{{structure_id}}/nodes": {
                "get": {
                    "parameters": [
                        {"$ref": "#/components/parameters/ProjectId"},
                        {"$ref": "#/components/parameters/StructureId"},
                    ],
                    "responses": {
                        "200": {"content": {"application/json": {"examples": examples}}},
                    },
                },
                "post": {"parameters": [{"$ref": "#/components/parameters/StructureId"}]},
            },
        },
    }


def examples_of(path: dict[str, Any], method: str = "get") -> dict[str, Any]:
    """Return the examples of the answer 200 of an operation of a path, its reading by default."""
    content = path[method]["responses"]["200"]["content"]
    return cast("dict[str, Any]", content["application/json"]["examples"])


def test_the_nodes_of_an_amendment_are_served_at_its_address_leading_with_its_example() -> None:
    paths = paths_of(mock.derive(amendments_contract()))
    served = paths[f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes"]
    assert list(examples_of(served)) == ["amendment", "witness"]
    assert served["get"]["parameters"] == [{"$ref": "#/components/parameters/ProjectId"}]
    assert served["post"]["parameters"] == []
    assert set(paths) == {
        f"/api/v1{STRUCTURES}",
        f"/api/v1{STRUCTURES}/{{structure_id}}/nodes",
        f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes",
    }


RISK = "01926f3a-7c00-7000-8000-000000000204"
NODES = f"{STRUCTURES}/{{structure_id}}/nodes"


def risks_contract() -> dict[str, object]:
    """Return the contract of the amendments whose listing names the own estimate of a risk too."""
    contract = amendments_contract()
    components = cast("dict[str, Any]", contract["components"])
    components["examples"]["structures"]["value"].append({"structure_id": RISK, "kind": "risk"})
    examples_of(paths_of(contract)[NODES])["risk_estimate"] = {"$ref": "#/x/risk_estimate"}
    return contract


@pytest.mark.story("US-3070")
def test_the_nodes_of_the_own_estimate_of_a_risk_are_served_at_its_address() -> None:
    # #4409: the own estimate of a risk is read at its address, not as the main structure.
    paths = paths_of(mock.derive(risks_contract()))
    served = paths[f"/api/v1{STRUCTURES}/{RISK}/nodes"]
    assert list(examples_of(served)) == ["risk_estimate", "witness", "amendment"]
    assert served["get"]["parameters"] == [{"$ref": "#/components/parameters/ProjectId"}]
    amendment = paths[f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes"]
    assert next(iter(examples_of(amendment))) == "amendment"
    templated = paths[f"/api/v1{NODES}"]
    assert next(iter(examples_of(templated))) == "witness"


@pytest.mark.story("US-3070")
def test_the_writes_of_the_own_estimate_of_a_risk_answer_as_the_main_structure() -> None:
    paths = paths_of(mock.derive(with_paste(risks_contract())))
    assert f"/api/v1{STRUCTURES}/{RISK}/nodes/paste" not in paths


REBASE = f"{STRUCTURES}/{{structure_id}}/rebase"
RECOMPOSE = f"{STRUCTURES}/{{structure_id}}/recompose"


def with_update(contract: dict[str, object]) -> dict[str, object]:
    """Return a contract that also has the update and the recomposition, each led by a witness."""

    def operation(*names: str) -> dict[str, Any]:
        examples = {name: {"$ref": f"#/x/{name}"} for name in names}
        content = {"application/json": {"examples": examples}}
        return {
            "parameters": [{"$ref": "#/components/parameters/StructureId"}],
            "responses": {"200": {"content": content}},
        }

    paths = paths_of(contract)
    paths[REBASE] = {
        "get": operation("applicable", "refused", "risk", "risk_refused"),
        "post": operation("rebased", "risk_rebased"),
    }
    paths[RECOMPOSE] = {"post": operation("recomposed")}
    return contract


@pytest.mark.story("US-3140")
def test_the_update_and_the_recomposition_of_a_risk_answer_with_its_own_examples() -> None:
    # #4747: the screen of the own estimate reads the report, applies the update, recomposes.
    paths = paths_of(mock.derive(with_update(risks_contract())))
    for path, method, example in (
        (REBASE, "get", "risk"),
        (REBASE, "post", "risk_rebased"),
        (RECOMPOSE, "post", "recomposed"),
    ):
        served = paths[f"/api/v1{path.replace('{structure_id}', RISK)}"]
        assert next(iter(examples_of(served, method))) == example, (path, method)
        assert served[method]["parameters"] == []


@pytest.mark.story("US-3140")
def test_the_update_of_an_amendment_stays_that_of_the_main_structure() -> None:
    paths = paths_of(mock.derive(with_update(risks_contract())))
    assert f"/api/v1{RECOMPOSE.replace('{structure_id}', AMENDMENT)}" not in paths
    assert not any(path.endswith(f"{AMENDMENT}/rebase") for path in paths)
    templated = paths[f"/api/v1{REBASE}"]
    assert next(iter(examples_of(templated))) == "applicable"
    assert next(iter(examples_of(templated, "post"))) == "rebased"


def test_a_listing_without_a_risk_routes_none() -> None:
    paths = paths_of(mock.derive(amendments_contract()))
    assert not any(path.endswith(f"{RISK}/nodes") for path in paths)


def test_the_templated_nodes_keep_their_first_example() -> None:
    paths = paths_of(mock.derive(amendments_contract()))
    templated = paths[f"/api/v1{STRUCTURES}/{{structure_id}}/nodes"]
    assert list(examples_of(templated)) == ["witness", "amendment"]


def with_paste(contract: dict[str, object]) -> dict[str, object]:
    """Return a contract whose paste on a structure answers the witness, then the amendment."""
    examples = {"applied": {"$ref": "#/x/applied"}, "amendment": {"$ref": "#/x/pasted"}}
    paths_of(contract)[f"{NODES}/paste"] = {
        "post": {
            "parameters": [{"$ref": "#/components/parameters/StructureId"}],
            "responses": {"200": {"content": {"application/json": {"examples": examples}}}},
        }
    }
    return contract


def test_the_writes_of_an_amendment_are_served_at_its_address_leading_with_its_example() -> None:
    # #1277: the paste on the amendment answers the amendment's nodes, not the witness's.
    paths = paths_of(mock.derive(with_paste(amendments_contract())))
    served = paths[f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes/paste"]
    assert list(examples_of(served, "post")) == ["amendment", "applied"]
    assert served["post"]["parameters"] == []
    templated = paths[f"/api/v1{NODES}/paste"]
    assert list(examples_of(templated, "post")) == ["applied", "amendment"]


def test_a_write_path_the_contract_does_not_have_is_not_routed() -> None:
    paths = paths_of(mock.derive(amendments_contract()))
    assert not any(path.endswith(("/paste", "/estimate-line")) for path in paths)


def test_without_a_nodes_path_the_paths_are_only_prefixed() -> None:
    contract = amendments_contract()
    del paths_of(contract)[NODES]
    assert set(paths_of(mock.derive(contract))) == {f"/api/v1{STRUCTURES}"}


def test_nodes_served_without_a_listing_of_structures_fail_loudly() -> None:
    contract = amendments_contract()
    del paths_of(contract)[STRUCTURES]
    with pytest.raises(ValueError, match="is not: no amendment to route"):
        mock.derive(contract)


COMPARISON = "/projects/{project_id}/revisions/comparison"


def comparison_contract(*, with_volume: bool = True) -> dict[str, object]:
    """Return a contract that reads the comparison of two revisions, by query, with examples."""
    examples = {"witness": {"$ref": "#/x/witness"}}
    if with_volume:
        examples["volume"] = {"$ref": "#/x/volume"}
    return {
        "servers": [{"url": "/api/v1"}],
        "paths": {
            COMPARISON: {
                "get": {
                    "parameters": [
                        {"$ref": "#/components/parameters/ProjectId"},
                        {"name": "from_revision_id", "in": "query"},
                    ],
                    "responses": {
                        "200": {"content": {"application/json": {"examples": examples}}},
                    },
                }
            }
        },
    }


def test_the_volume_comparison_is_served_at_the_project_of_the_volume_first() -> None:
    paths = paths_of(mock.derive(comparison_contract()))
    served = paths[f"/api/v1{COMPARISON.replace('{project_id}', mock.VOLUME_PROJECT)}"]
    assert list(examples_of(served)) == ["volume", "witness"]
    assert served["get"]["parameters"] == [{"name": "from_revision_id", "in": "query"}]
    assert list(examples_of(paths[f"/api/v1{COMPARISON}"])) == ["witness", "volume"]


def test_a_comparison_without_a_volume_example_fails_loudly() -> None:
    with pytest.raises(ValueError, match="has no example 'volume'"):
        mock.derive(comparison_contract(with_volume=False))


PROJECT = "/projects/{project_id}"


def created_contract(*, with_created: bool = True) -> dict[str, object]:
    """Return a contract that reads a project and its revisions, the witness first."""
    project = {"witness": {"$ref": "#/x/witness"}}
    if with_created:
        project["created"] = {"$ref": "#/x/created"}
    revisions = {"witness": {"$ref": "#/x/revisions"}, "empty": {"$ref": "#/x/empty"}}

    def read(examples: dict[str, dict[str, str]]) -> dict[str, object]:
        return {
            "parameters": [{"$ref": "#/components/parameters/ProjectId"}],
            "responses": {"200": {"content": {"application/json": {"examples": examples}}}},
        }

    return {
        "servers": [{"url": "/api/v1"}],
        "paths": {
            PROJECT: {"get": read(project), "patch": {"parameters": []}},
            f"{PROJECT}/revisions": {"get": read(revisions)},
        },
    }


def test_the_project_created_is_read_at_its_address_without_a_revision() -> None:
    # EP-15/US-0490/L4: the page of the project the creation answers reads it, and its revisions
    # — none —, at its own address, where the template keeps the witness first.
    paths = paths_of(mock.derive(created_contract()))
    at = f"/api/v1{PROJECT.replace('{project_id}', mock.CREATED_PROJECT)}"
    assert mock.CREATED_PROJECT == "01926f3a-7c00-7000-8000-000000000003"
    assert list(examples_of(paths[at])) == ["created", "witness"]
    assert paths[at]["get"]["parameters"] == []
    assert "patch" in paths[at]
    assert list(examples_of(paths[f"{at}/revisions"])) == ["empty", "witness"]
    assert list(examples_of(paths[f"/api/v1{PROJECT}"])) == ["witness", "created"]
    assert not any(path.endswith(("/next-state", "/work-breakdown")) for path in paths)


def test_a_reading_of_the_project_without_its_created_example_fails_loudly() -> None:
    with pytest.raises(ValueError, match="has no example 'created'"):
        mock.derive(created_contract(with_created=False))


def task_contract(*, with_opening: bool = True) -> dict[str, object]:
    """Return a contract that reads a task, the marking of the witness first."""
    examples = {"succeeded": {"$ref": "#/x/succeeded"}}
    if with_opening:
        examples[mock.OPENING_EXAMPLE] = {"$ref": "#/x/open"}
    read = {
        "parameters": [{"$ref": mock.TASK_PARAMETER}],
        "responses": {"200": {"content": {"application/json": {"examples": examples}}}},
    }
    return {"servers": [{"url": "/api/v1"}], "paths": {mock.TASK_PATH: {"get": read}}}


@pytest.mark.story("US-4910")
def test_the_task_of_an_opening_is_read_at_its_address_as_it_ends() -> None:
    # The screen follows the task createRevision answers; Prism answers the marking elsewhere.
    paths = paths_of(mock.derive(task_contract()))
    at = f"/api/v1/tasks/{mock.OPENING_TASK}"
    assert mock.OPENING_TASK == "01926f3a-7c00-7000-8000-000000004002"
    assert list(examples_of(paths[at])) == [mock.OPENING_EXAMPLE, "succeeded"]
    assert paths[at]["get"]["parameters"] == []
    assert list(examples_of(paths["/api/v1/tasks/{task_id}"])) == ["succeeded", "open_succeeded"]


@pytest.mark.story("US-4910")
def test_a_reading_of_a_task_without_the_opening_example_fails_loudly() -> None:
    with pytest.raises(ValueError, match="has no example 'open_succeeded'"):
        mock.derive(task_contract(with_opening=False))


def test_without_an_amendment_example_the_nodes_keep_their_examples() -> None:
    contract = amendments_contract()
    examples_of(paths_of(contract)[NODES]).pop("amendment")
    served = paths_of(mock.derive(contract))[f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes"]
    assert list(examples_of(served)) == ["witness"]


def test_a_path_with_parameters_and_no_get_is_routed_without_failing() -> None:
    contract = amendments_contract()
    nodes = cast("dict[str, Any]", paths_of(contract)[NODES])
    del nodes["get"]
    nodes["parameters"] = [
        {"$ref": "#/components/parameters/ProjectId"},
        {"$ref": "#/components/parameters/StructureId"},
    ]
    nodes["summary"] = "nodes"
    served = paths_of(mock.derive(contract))[f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes"]
    assert served["parameters"] == [{"$ref": "#/components/parameters/ProjectId"}]
    assert served["summary"] == "nodes"
    assert "get" not in served


def listing_examples(contract: dict[str, object]) -> dict[str, Any]:
    """Return the examples of the listing of the structures of a contract."""
    return examples_of(paths_of(contract)[STRUCTURES])


def test_a_first_example_without_amendment_fails_loudly() -> None:
    contract = amendments_contract()
    components = cast("dict[str, Any]", contract["components"])
    components["examples"]["main_only"] = {"value": [{"structure_id": "main", "kind": "main"}]}
    listing = listing_examples(contract)
    listing.clear()
    listing["main_only"] = {"$ref": "#/components/examples/main_only"}
    with pytest.raises(ValueError, match="lists no structure of kind"):
        mock.derive(contract)


def test_an_amendment_only_in_a_later_example_is_not_routed() -> None:
    contract = amendments_contract()
    components = cast("dict[str, Any]", contract["components"])
    components["examples"]["main_only"] = {"value": [{"structure_id": "main", "kind": "main"}]}
    listing = {"main_only": {"$ref": "#/components/examples/main_only"}} | listing_examples(
        contract
    )
    listing_examples(contract).clear()
    listing_examples(contract).update(listing)
    with pytest.raises(ValueError, match="lists no structure of kind"):
        mock.derive(contract)


def test_an_unresolved_reference_fails_loudly() -> None:
    contract = amendments_contract()
    listing_examples(contract)["witness"] = {"$ref": "#/components/examples/missing"}
    with pytest.raises(ValueError, match="points at no example"):
        mock.derive(contract)


def test_the_bundle_of_the_repository_serves_the_amendment_203_the_volume_and_the_created(
    tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[2]
    # The Redocly of the front, from the store of pnpm that `make install-front` fills (make
    # test-tools runs it first): no registry is reached.
    redocly = root / "frontend/node_modules/.bin/redocly"
    assert redocly.exists(), "run make install-front: Redocly is a dependency of the front"
    bundle = tmp_path / "contract.json"
    subprocess.run(
        [
            str(redocly),
            "bundle",
            str(root / "docs/api/openapi.yaml"),
            "--ext",
            "json",
            "-o",
            str(bundle),
        ],
        check=True,
        capture_output=True,
    )
    served = paths_of(mock.derive(json.loads(bundle.read_text(encoding="utf-8"))))
    assert any(path.endswith("0203/nodes") for path in served)
    at = f"/api/v1{STRUCTURES}/{AMENDMENT}/nodes"
    for path, method in (
        (at, "get"),
        (f"{at}/{{node_id}}/estimate-line", "patch"),
        (f"{at}/paste-preview", "post"),
        (f"{at}/paste", "post"),
    ):
        assert next(iter(examples_of(served[path], method))) == "amendment", path
    own = f"/api/v1{STRUCTURES}/{RISK}/nodes"
    assert next(iter(examples_of(served[own]))) == "risk_estimate"
    for path, method, example in (
        (REBASE, "get", "risk"),
        (REBASE, "post", "risk_rebased"),
        (RECOMPOSE, "post", "recomposed"),
    ):
        literal = f"/api/v1{path.replace('{structure_id}', RISK)}"
        assert next(iter(examples_of(served[literal], method))) == example, (path, method)
    templated = served[f"/api/v1{REBASE}"]
    assert next(iter(examples_of(templated))) == "applicable"
    assert next(iter(examples_of(templated, "post"))) == "rebased"
    volume = served[f"/api/v1{COMPARISON.replace('{project_id}', mock.VOLUME_PROJECT)}"]
    assert next(iter(examples_of(volume))) == "volume"
    assert next(iter(examples_of(served[f"/api/v1{COMPARISON}"]))) == "witness"
    created = f"/api/v1{PROJECT.replace('{project_id}', mock.CREATED_PROJECT)}"
    for path, example in mock.CREATED_PATHS.items():
        literal = f"/api/v1{path.replace('{project_id}', mock.CREATED_PROJECT)}"
        assert next(iter(examples_of(served[literal]))) == example, path
    opening = cast("dict[str, Any]", served[f"{created}/revisions"]["post"])
    assert "202" in opening["responses"]
    task = f"/api/v1/tasks/{mock.OPENING_TASK}"
    assert next(iter(examples_of(served[task]))) == mock.OPENING_EXAMPLE
    assert next(iter(examples_of(served["/api/v1/tasks/{task_id}"]))) == "succeeded"
    assert next(iter(examples_of(served[f"/api/v1{PROJECT}"]))) == "witness"
