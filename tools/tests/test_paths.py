# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the reader of tools/paths.toml."""

import glob
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any

import pytest

from wftools import paths
from wftools.paths import DeclarationError

if TYPE_CHECKING:
    from collections.abc import Callable

DECLARATION = """
shared = ["Makefile", ".github/workflows/**"]

[families.repo]
always = true
target = "check-repo"

[families.spec]
paths = ["docs/spec/**"]
target = "check-spec"

[families.contract]
paths = ["docs/api/**"]
target = "check-contract"

[[generated]]
paths = ["docs/api/INVENTORY.md", "**/uv.lock"]
by = "make inventory"

[tests]
end-to-end = ["frontend/e2e/**"]
front = ["frontend/**/*.test.ts"]
tools = ["tools/tests/**"]
"""


@pytest.fixture
def declaration() -> paths.Declaration:
    """Read the sample declaration above."""
    return paths.parse(DECLARATION)


def names(families: tuple[paths.Family, ...]) -> list[str]:
    """Return the names of families, in order."""
    return [family.name for family in families]


def test_an_always_family_runs_on_any_change(declaration: paths.Declaration) -> None:
    assert names(declaration.touched(["README.md"])) == ["repo"]


def test_a_family_runs_when_its_paths_change(declaration: paths.Declaration) -> None:
    assert names(declaration.touched(["docs/api/paths/projects.yaml"])) == ["repo", "contract"]


def test_a_shared_path_runs_every_family(declaration: paths.Declaration) -> None:
    assert names(declaration.touched([".github/workflows/ci.yml"])) == ["repo", "spec", "contract"]


def test_no_change_still_runs_the_always_families(declaration: paths.Declaration) -> None:
    assert names(declaration.touched([])) == ["repo"]


@pytest.mark.parametrize(
    ("path", "generated"),
    [
        ("docs/api/INVENTORY.md", True),
        ("tools/uv.lock", True),
        ("uv.lock", True),
        ("docs/api/README.md", False),
    ],
)
def test_generated_paths(declaration: paths.Declaration, path: str, generated: bool) -> None:
    assert declaration.is_generated(path) is generated


@pytest.mark.parametrize(
    ("path", "test"),
    [
        ("tools/tests/test_paths.py", True),
        ("frontend/src/grid/grid.test.ts", True),
        ("frontend/src/grid/grid.ts", False),
        ("tools/src/wftools/paths.py", False),
    ],
)
def test_test_paths(declaration: paths.Declaration, path: str, test: bool) -> None:
    assert declaration.is_test(path) is test


@pytest.mark.parametrize(
    ("path", "family"),
    [
        ("tools/tests/test_paths.py", "tools"),
        ("frontend/src/grid/grid.test.ts", "front"),
        ("frontend/e2e/grid.test.ts", "end-to-end"),
        ("frontend/src/grid/grid.ts", None),
    ],
)
def test_a_test_belongs_to_the_first_family_that_matches(
    declaration: paths.Declaration, path: str, family: str | None
) -> None:
    assert declaration.test_family(path) == family


def test_the_families_of_tests_keep_their_declaration_order(
    declaration: paths.Declaration,
) -> None:
    assert declaration.test_families == ("end-to-end", "front", "tools")


def test_a_star_stays_within_a_directory() -> None:
    assert paths.matches("docs/spec/README.md", ["docs/spec/*"])
    assert not paths.matches("docs/spec/tools/build.py", ["docs/spec/*"])


def declared_patterns() -> list[str]:
    """Return every pattern of the declaration of the repository, whatever its table."""
    declaration = paths.read()
    tables = (
        *declaration.families,
        *declaration.generated,
        *declaration.tests,
        *declaration.exceptions,
    )
    patterns = {pattern for table in tables for pattern in table.paths}
    return sorted(patterns | set(declaration.shared))


def around(pattern: str) -> list[str]:
    """Return paths a pattern may match, and others close to them that it may not."""
    filled = [
        pattern.replace("**/", deep).replace("**", last).replace("*", star)
        for deep, last in (("", "x"), ("a/", "a/x"), ("a/.b/", ".a/b/x"))
        for star in ("x", ".x", "", "x/y")
    ]
    near = [
        spelled
        for path in filled[:2]
        for spelled in (
            *(f"{path}x", f"x{path}", f"{path}/x", f"x/{path}", f"/{path}", f"{path}\n"),
            *(f"./{path}", f"{path}/", path.replace("/", "//"), path.replace("/", "/./")),
            *(path.swapcase(), path.replace(".", "x"), path.rpartition("/")[0]),
        )
    ]
    return [pattern, *filled, *near]


@pytest.mark.story("US-5580")
def test_each_declared_pattern_matches_what_full_match_says() -> None:
    # [US-5580] #7501: the families of the chain are selected by it.
    patterns = declared_patterns()
    assert len(patterns) > 512  # what the cache of Python keeps
    for pattern in patterns:
        said = {path: PurePosixPath(path).full_match(pattern) for path in around(pattern)}
        assert {path: paths.matches(path, [pattern]) for path in said} == said, pattern
        # Else the comparison would hold of a function that always answers the same.
        assert set(said.values()) == {True, False}, pattern


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    "pattern",
    [
        *("", ".", "/", "./", "*", "**", "**/", "**/*", "*/**", "**/**", "**/**/a", "a/**/b"),
        *("a", "a/", "./a", "a//b", "a/./b", "a/../b", "/a", "//a", "///a", "a/*", "a/**", "/**"),
        *("*.py", ".*", "a/.*", "?", "a?b", "[ab]", "[!a]", "[!a]b", "[a", "a**", "**a", "a/**b"),
        *("A", "a.b", "a+b", "(a)", "a|b", "a\\b", "é", "a\nb", " a "),
    ],
)
def test_a_pattern_at_the_edges_matches_what_full_match_says(pattern: str) -> None:
    candidates = [
        *("", ".", "./", "..", "/", "a", "A", "b", "ab", "aXb", "a/", "./a", "/a", "//a", "///a"),
        *("a/b", "a//b", "a/./b", "a/../b", "a/x/b", "a/x/y/b", "a/.b", ".a", ".a/b", "a/b/", "/"),
        *("a.py", ".py", "x/a.py", "a.b", "axb", "a+b", "(a)", "a|b", "a\\b", "[a", "[ab]", "**"),
        *("é", "e\u0301", "a\nb", "a\n", " a ", "a/b/a", "x/ab", "*"),
    ]
    said = {path: PurePosixPath(path).full_match(pattern) for path in candidates}
    assert {path: paths.matches(path, [pattern]) for path in candidates} == said


@pytest.mark.story("US-5580")
def test_each_pattern_is_compiled_once_however_many_there_are(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-5580] #7501: past the 512 patterns Python keeps, each path compiled them all again.
    translated: list[str] = []
    translate: Callable[..., str] = glob.translate

    def counted(pattern: str, **options: Any) -> str:
        translated.append(pattern)
        return translate(pattern, **options)

    monkeypatch.setattr(glob, "translate", counted)
    patterns = [f"compiled-once/{number}/**" for number in range(1500)]
    for path in ("compiled-once/1499/a", "elsewhere", "compiled-once/0/a"):
        assert paths.matches(path, patterns) is path.startswith("compiled-once")
    assert translated == patterns


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[families.x]\ntarget = "t"\n', "either paths or always"),
        ('[families.x]\ntarget = "t"\nalways = true\npaths = ["a"]\n', "either paths or always"),
        ('[families.x]\npaths = ["a"]\n', "has no target"),
        ('[families.x]\ntarget = "t"\npaths = ["a"]\ncolour = "red"\n', r"unknown \['colour'\]"),
        ('[[generated]]\npaths = ["a"]\n', "needs paths and the command"),
        ('colour = "red"\n', r"unknown \['colour'\]"),
        ("[tests]\nfront = []\n", "needs a list of paths that is not empty"),
        ('[tests]\nfront = "frontend/**"\n', "needs a list of paths"),
        ('[families.x]\ntarget = ["t"]\npaths = ["a"]\n', "has no target"),
        # [US-5580] A text would be read as the list of its letters, which match nothing.
        ('shared = "Makefile"\n', "shared: needs a list of paths"),
        ('[families.x]\ntarget = "t"\npaths = "a/**"\n', "family x: needs a list of paths"),
        ('[families.x]\ntarget = "t"\npaths = ["a", 1]\n', "family x: needs a list of paths"),
        # [US-5580] #7465: one of its letters is `*`, which matches every file of the root.
        ('[[generated]]\npaths = "a/**"\nby = "b"\n', "generated entry 1: needs a list of paths"),
        ('[[exceptions]]\npaths = "a/**"\nreason = "r"\n', "exception 1: needs a list of paths"),
    ],
)
def test_a_malformed_declaration_is_refused(text: str, message: str) -> None:
    with pytest.raises(DeclarationError, match=message):
        paths.parse(text)


def test_the_declaration_of_the_repository_reads() -> None:
    declaration = paths.read()
    assert "repo" in names(declaration.families)
    assert declaration.is_generated("docs/spec/waterfall-spec.md")
    assert declaration.is_test("tools/tests/test_paths.py")


def test_the_kit_of_the_tests_of_the_front_is_a_test_of_the_front() -> None:
    # Its fake client, its fixtures and its harness serve the tests alone: the size of a lot counts
    # them as tests, not as production (#765), as the coverage of the code leaves them out.
    declaration = paths.read()
    assert declaration.test_family("frontend/src/test/paste-grid.tsx") == "front"
    assert declaration.test_family("frontend/src/test/fixtures.ts") == "front"
    assert declaration.test_family("frontend/src/components/grid/paste-dialog.tsx") is None


def test_an_excepted_path_is_named_with_its_reason() -> None:
    declaration = paths.parse('[[exceptions]]\npaths = ["legacy/**"]\nreason = "until #1"\n')
    assert declaration.is_excepted("legacy/old.py")
    assert not declaration.is_excepted("tools/new.py")


def test_an_exception_needs_a_reason() -> None:
    with pytest.raises(DeclarationError, match="the reason they are excepted"):
        paths.parse('[[exceptions]]\npaths = ["legacy/**"]\n')


@pytest.mark.parametrize(
    "changed",
    [
        "backend/src/waterfall/api/contract/models.py",
        "backend/src/waterfall/api/contract/version.py",
        "backend/pyproject.toml",
        "backend/uv.lock",
    ],
)
def test_the_models_generated_from_the_contract_wake_its_family_when_only_the_back_changes(
    changed: str,
) -> None:
    touched = {family.name for family in paths.read().touched([changed])}
    assert {"contract", "back"} <= touched


@pytest.mark.parametrize(
    "changed",
    [
        "backend/tests/test_keycloak_platform.py",
        "backend/tests/test_keycloak_authentication.py",
        "backend/tests/conftest.py",
        "backend/tests/support.py",
        "backend/tests/access_rows.py",
        "backend/tests/test_migrations.py",
        "backend/src/waterfall/platform/keycloak.py",
        "backend/src/waterfall/api/authentication.py",
        "backend/src/waterfall/core/users/accounts.py",
        "backend/src/waterfall/migrations/versions/0001_installation_and_user_account.py",
        "backend/pyproject.toml",
        "backend/coverage-keycloak.toml",
        "backend/uv.lock",
    ],
)
def test_what_the_tests_of_keycloak_run_on_wakes_their_family(changed: str) -> None:
    touched = {family.name for family in paths.read().touched([changed])}
    assert "keycloak" in touched


@pytest.mark.parametrize(
    "changed",
    [
        "docs/spec/waterfall-spec.md",
        "fixtures/api/permissions.json",
        "fixtures/examples.json",
        "deploy/compose/compose.service.yaml",
    ],
)
def test_what_the_tests_of_the_back_read_wakes_their_family(changed: str) -> None:
    touched = {family.name for family in paths.read().touched([changed])}
    assert "back" in touched


@pytest.mark.parametrize("woken", ["back", "keycloak", "service"])
def test_a_change_of_the_contract_alone_wakes_the_tests_that_hold_the_service_to_it(
    woken: str,
) -> None:
    touched = {family.name for family in paths.read().touched(["docs/api/paths/me.yaml"])}
    assert woken in touched


@pytest.mark.parametrize(
    "changed",
    [
        "frontend/src/session/provider.ts",
        "backend/src/waterfall/api/me.py",
        # The witness the platform of the paths is loaded with (EP-05).
        "fixtures/api/cost_types.json",
        "deploy/compose/compose.service.yaml",
        "deploy/compose/Caddyfile.service",
        # The legs around Prism that carry the bytes of a body that is not JSON (US-1550/L7), in
        # the front, whose family the service's takes whole.
        "frontend/bench/contract-proxy.ts",
        "deploy/keycloak/realm/waterfall.yaml",
    ],
)
def test_what_the_paths_against_the_service_traverse_wakes_their_family(changed: str) -> None:
    touched = {family.name for family in paths.read().touched([changed])}
    assert "service" in touched


def test_a_path_against_the_service_is_a_test_of_its_own_family() -> None:
    declaration = paths.read()
    assert declaration.test_family("frontend/e2e/service/sign-in.spec.ts") == "end-to-end-service"
    assert declaration.test_family("frontend/e2e/grid.spec.ts") == "end-to-end"


@pytest.mark.parametrize(
    ("changed", "woken"),
    [
        # What the checks read besides their own code (PLC-06).
        ("ruff.toml", {"back"}),
        # The script that makes the owner NOSUPERUSER, which a test of the back migrates by (#958).
        ("deploy/compose/waterfall-database.sql", {"back"}),
        ("tools/src/wftools/launch.py", {"back", "front", "service", "production"}),
        ("tools/src/wftools/slots.py", {"back", "front", "service", "production"}),
        ("tools/src/wftools/heavyturns.py", {"back", "front", "service", "production"}),
        ("tools/src/wftools/signalwait.py", {"back", "front", "service", "production"}),
        ("deploy/compose/garage.toml", {"back", "keycloak", "service"}),
        ("deploy/compose/storage-buckets.sh", {"back", "keycloak", "service"}),
        # The witness of the roles, which the tests of the accounts hold to the realm (#898).
        ("fixtures/api/access_roles.json", {"keycloak"}),
    ],
)
@pytest.mark.story("US-2480")
def test_what_a_check_reads_wakes_the_families_that_run_it(changed: str, woken: set[str]) -> None:
    touched = {family.name for family in paths.read().touched([changed])}
    assert woken <= touched
