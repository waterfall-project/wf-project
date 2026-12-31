# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Each family wakes on what its checks run: its workflow, its local actions, its tools.

A family of checks runs a target of the Makefile in its workflow, and whatever the workflow and the
harness of Playwright start besides; those targets run modules of wftools and scripts that import
them. Each module and each script must wake the family, or a pull request could weaken a check
without the chain running it (tools/paths.toml). So must what those checks judge by: the thresholds,
the tolerances and the rules they read; and so must the tests they play, with their helpers and
their conftest, and the files those tests compare (`testreadings.py`). Read from the Makefile, the
workflows, the marks, the imports and the paths the modules and the tests name, never declared a
second time, but for what a command finds by itself (`FOUND_BY_ITSELF`), the tests a module starts
(`PLAYED_BY_A_MODULE`), the files a test reads by an expression that is not followed
(`READ_OTHERWISE`) and what is left asleep, each with its reason (`NOT_READ`, `NOT_RELIED_ON`,
`ASLEEP_BY_CHOICE`).
"""

import ast
import dataclasses
import functools
import re
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from testreadings import conftests, left_out, readings, roots

from wftools import REPOSITORY, images, paths

if TYPE_CHECKING:
    from collections.abc import Iterator

WORKFLOWS = REPOSITORY / ".github" / "workflows"
TOOLS = REPOSITORY / "tools" / "src" / "wftools"
# The harness of the end-to-end paths starts the fake back by the Makefile (`make -C .. mock`).
HARNESS = "frontend/playwright.config.ts"


def makefile() -> tuple[str, dict[str, str], dict[str, tuple[list[str], list[str]]]]:
    """Return the Makefile, its continued lines joined, its variables, and each rule.

    A rule is its prerequisites and its recipe; the text is given for what is read from no rule.
    """
    text = re.sub(r"\\\n", " ", (REPOSITORY / "Makefile").read_text(encoding="utf-8"))
    variables: dict[str, str] = {}
    rules: dict[str, tuple[list[str], list[str]]] = {}
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("\t"):
            if current is not None:
                rules[current][1].append(line)
            continue
        current = None
        if defined := re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*[:?]?=\s*(.*)$", line):
            variables[defined.group(1)] = defined.group(2)
        elif (rule := re.match(r"^([a-z][a-z0-9-]*):([^=#]*)(?:#.*)?$", line)) and not re.match(
            r"\s*export\b", rule.group(2)
        ):
            name = rule.group(1)
            rules.setdefault(name, ([], []))[0].extend(rule.group(2).split())
            current = name
    return text, variables, rules


def expand(text: str, variables: dict[str, str]) -> str:
    """Replace the variables of the Makefile a text names, as long as one is left to replace."""
    for _ in range(5):
        text = re.sub(
            r"\$\(([A-Za-z_][A-Za-z0-9_-]*)\)", lambda m: variables.get(m.group(1), ""), text
        )
    return text


def _recipes(rules: dict[str, tuple[list[str], list[str]]], targets: set[str]) -> str:
    """Return the recipes of the targets, joined."""
    return "\n".join(line for target in sorted(targets) for line in rules[target][1])


def played(targets: list[str]) -> set[str]:
    """Return the targets of the Makefile the targets run, themselves and their prerequisites.

    Both tiers are counted: the prerequisites of `full-else` and `full-only` alike.
    """
    _, variables, rules = makefile()
    pending, seen = list(targets), set[str]()
    while pending:
        target = pending.pop()
        if target in seen or target not in rules:
            continue
        seen.add(target)
        prerequisites, recipe = rules[target]
        pending += re.findall(r"[a-z][a-z0-9-]+", expand(" ".join(prerequisites), variables))
        for line in recipe:
            for called in re.findall(r"\$\(MAKE\)([^;&|]*)", line):
                pending += re.findall(r"[a-z][a-z0-9-]+", called)
    return seen


def reached(targets: list[str]) -> tuple[set[str], set[str]]:
    """Return the modules of wftools and the scripts the targets run, prerequisites included."""
    text, variables, rules = makefile()
    seen = played(targets)
    recipes = _recipes(rules, seen)
    modules = set(re.findall(r"\$\(WFTOOLS\)\.(\w+)", recipes))
    expanded = expand(recipes, {**variables, "CURDIR": "."})
    scripts = set(re.findall(r"python3? \.?/?([\w./-]+\.py)", expanded))
    # What the launcher runs is run by the Makefile too: `launch.py slots` runs slots.py (US-2450).
    launched = {
        f"tools/src/wftools/{tool}.py"
        for tool in re.findall(r"launch\.py (\w+)", expand(_recipes(rules, seen), variables))
    }
    # A target given its variables by `slot-export` asks the register of the slots for them
    # (`launch.py slots which --variables`), which is no line of a recipe.
    for names in re.findall(r"^\$\(call slot-export,([^,]+),", text, flags=re.MULTILINE):
        if seen & set(names.split()):
            launched |= {"tools/src/wftools/launch.py", "tools/src/wftools/slots.py"}
    return modules, scripts | launched


def imported(path: Path) -> Iterator[str]:
    """Yield the modules of wftools a Python file imports."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("wftools"):
            if node.module == "wftools":
                yield from (alias.name for alias in node.names)
            else:
                yield node.module.split(".")[1]
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("wftools."):
                    yield alias.name.split(".")[1]


def closure(modules: set[str], scripts: set[str]) -> set[str]:
    """Return the files of wftools the modules and the scripts import, themselves included."""
    pending = [*modules, *(name for script in scripts for name in imported(REPOSITORY / script))]
    found: set[str] = set()
    while pending:
        name = pending.pop()
        path = TOOLS / f"{name}.py"
        if name in found or not path.exists():
            continue
        found.add(name)
        pending += imported(path)
    return {f"tools/src/wftools/{name}.py" for name in found}


# What a command of a recipe reads without the recipe naming it, which no reading would find.
FOUND_BY_ITSELF = {
    # Ruff goes up from the files it is given; the generator of the models of the service formats
    # them by it too (`--formatters ruff-format ruff-check`).
    r"\bruff\b": ("ruff.toml",),
    # uv takes the interpreter, the dependencies and their versions of the project it runs in, whose
    # pyproject.toml holds the settings of Pytest, Pyright, import-linter and Coverage.
    r"cd backend &&.*\buv run\b": (
        "backend/pyproject.toml",
        "backend/uv.lock",
        "backend/.python-version",
    ),
}

# The files of tools/ a module reached names, that the checks of the family do not judge by.
NOT_READ = {
    # e2eparts.py spreads the paths of the front and those of the service, each by its own file.
    ("front", "tools/e2e-service-durations.json"),
    ("service", "tools/e2e-durations.json"),
}


# Where the files lie that a check judges by: the settings of the tools, and the specification,
# whose requirements the inventory of the contract confronts it with (`make inventory`).
JUDGED_BY = ("tools/", "docs/spec/")


def named(path: Path) -> set[str]:
    """Return the files a check judges by that a module names, `REPOSITORY / "tools" / …`.

    The expression is read, not the text: a module may speak of a file it does not open.
    """

    def parts(node: ast.expr) -> list[str] | None:
        if isinstance(node, ast.Name) and node.id == "REPOSITORY":
            return []
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            before = parts(node.left)
            if before is not None and isinstance(node.right, ast.Constant):
                return [*before, str(node.right.value)]
        return None

    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = {"/".join(parts(node) or ()) for node in ast.walk(tree) if isinstance(node, ast.BinOp)}
    return {name for name in found if name.startswith(JUDGED_BY) and (REPOSITORY / name).is_file()}


def played_recipes(targets: list[str]) -> str:
    """Return the recipes the targets run, their variables replaced."""
    _, variables, rules = makefile()
    return expand(_recipes(rules, played(targets)), variables)


def judged(family: paths.Family) -> set[str]:
    """Return the thresholds, the tolerances and the rules the tools of a family name."""
    targets = entries(family)
    modules, scripts = reached(targets)
    files = closure(modules, scripts) | scripts
    found = {name for file in files for name in named(REPOSITORY / file)}
    recipes = played_recipes(targets)
    for command, read in FOUND_BY_ITSELF.items():
        if re.search(command, recipes):
            found.update(read)
    found |= {
        f"backend/{name}" for name in re.findall(r"cd backend &&.*--cov-config=(\S+)", recipes)
    }
    return found


def settings(family: paths.Family) -> set[str]:
    """Return those the checks of a family judge by."""
    return {name for name in judged(family) if (family.name, name) not in NOT_READ}


# The tests a module of the tools starts by itself, which no recipe says.
PLAYED_BY_A_MODULE = {
    # `migrationbackup.RESTORED`: the backup of the last version, restored then migrated.
    "migrations": ("backend", "backend/tests/test_earlier_backup.py"),
}

# The files a test reads that `testreadings.py` does not find, checked one by one: by family, the
# test and what it compares.
READ_OTHERWISE = {
    # The user each image runs as, read of the Dockerfile of each (`image.context`).
    ("chart", "tools/tests/test_chartsecurity.py"): tuple(
        f"{image.context}/Dockerfile" for image in images.IMAGES
    ),
    # The overrides of Prism, by a function that takes the path.
    ("tools", "tools/tests/test_buildsources.py"): ("frontend/pnpm-workspace.yaml",),
    # The image of Redis of the two workflows, by the variable of a loop.
    ("back", "backend/tests/test_platform_images.py"): (".github/workflows/front.yml",),
    # The pages whose commands it types, by a function that takes the name of the page (#7805).
    ("keycloak", "backend/tests/test_keycloak_notices.py"): (
        "docs/exploitation/anonymisation.md",
        "docs/exploitation/desactiver-une-personne-de-l-annuaire.md",
        "docs/exploitation/rattacher-une-personne-de-l-annuaire.md",
    ),
}

# The families whose tests take helpers that do not wake them, by choice: the helpers alone, not the
# test, nor the modules of wftools it is played with.
ASLEEP_BY_CHOICE = {
    # Full tier only, on a runner of its own, and woken by the migrations and its own tools alone
    # (tools/paths.toml): the helpers of the tests of the back, which change with its code, would
    # make each lot of the back pay it.
    "migrations": "woken by the migrations and its own tools alone",
}

CONFTEST = "tools/tests/conftest.py"
# The modules of wftools the conftest of the tools takes for the tests of the tools family alone,
# which no other family relies on, though it plays tests beside that conftest.
NOT_RELIED_ON = {
    # The generation of the fake back, kept once a session: neither the tests of the chart nor
    # those of the directory read it.
    ("chart", "mockdata"),
    ("chart", "mockvolumes"),
    ("keycloak", "mockdata"),
    ("keycloak", "mockvolumes"),
    # The ports of the door, for the tests of the trial of the production (`TRIAL_MODULES`), which
    # those of the directory are not.
    ("keycloak", "productionport"),
}


@dataclasses.dataclass(frozen=True, slots=True)
class Written:
    """What a file of tests writes: the names it imports, its marks, the modules it names."""

    imports: frozenset[str]
    marks: frozenset[str]
    tools: frozenset[str]


@functools.cache
def written(file: str) -> Written:
    """Read a file of tests, once a session.

    The modules of wftools it names in a string count too: a plugin of Pytest is named so.
    """
    imports: set[str] = set()
    marks: set[str] = set()
    tools: set[str] = set()
    for node in ast.walk(ast.parse((REPOSITORY / file).read_text(encoding="utf-8"))):
        match node:
            case ast.Import():
                imports |= {alias.name for alias in node.names}
            case ast.ImportFrom(module=str(module)):
                imports |= {module, *(f"{module}.{alias.name}" for alias in node.names)}
            case ast.Attribute(value=ast.Attribute(attr="mark") | ast.Name(id="mark")):
                marks.add(node.attr)
            case ast.Constant(value=str(text)) if re.fullmatch(r"wftools\.\w+", text):
                tools.add(text)
            case _:
                pass
    named_modules = {name for name in imports | tools if name.startswith("wftools.")}
    return Written(
        imports=frozenset(name for name in imports if name.split(".")[0] != "wftools"),
        marks=frozenset(marks),
        tools=frozenset(name.split(".")[1] for name in named_modules),
    )


@functools.cache
def files_of_tests(project: str) -> frozenset[str]:
    """Return the Python files under the tests of a project, their helpers included."""
    return frozenset(
        path.relative_to(REPOSITORY).as_posix()
        for path in (REPOSITORY / project / "tests").rglob("*.py")
    )


def marked(project: str, mark: str | None) -> set[str]:
    """Return the files of tests of a project that write a mark, all of them without a mark."""
    files = {file for file in files_of_tests(project) if Path(file).name.startswith("test_")}
    return {file for file in files if mark is None or mark in written(file).marks}


@functools.cache
def beside(project: str, path: str) -> frozenset[str]:
    """Return the helpers a file of tests imports, and the conftest that apply to it.

    A helper is found where Pytest looks: beside the file, at the root of the tests, and in the
    `pythonpath` of the project.
    """
    file = REPOSITORY / path
    modules = [name.replace(".", "/") for name in written(path).imports]
    found = {
        root / candidate
        for root in roots(project, file)
        for module in modules
        for candidate in (f"{module}.py", f"{module}/__init__.py")
    }
    found |= set(conftests(project, file))
    return frozenset(each.relative_to(REPOSITORY).as_posix() for each in found if each.is_file())


def runs_of_pytest(family: paths.Family) -> set[tuple[str, str | None]]:
    """Return the projects whose tests a family plays, each with the mark that selects them."""
    return {
        (run.group(1), mark.group(1) if (mark := re.search(r" -m (\w+)", run.group(2))) else None)
        for run in re.finditer(r"\bcd (\w+) &&.*\bpytest\b(.*)", played_recipes(entries(family)))
    }


def played_tests(family: paths.Family) -> set[str]:
    """Return the files of tests a family plays, with their helpers and their conftest."""
    pending = [
        (project, file)
        for project, mark in runs_of_pytest(family)
        for file in marked(project, mark)
    ]
    if family.name in PLAYED_BY_A_MODULE:
        pending.append(PLAYED_BY_A_MODULE[family.name])
    found: set[str] = set()
    while pending:
        project, file = pending.pop()
        if file not in found:
            found.add(file)
            pending += [(project, helper) for helper in beside(project, file)]
    return found


def borrowed(family: paths.Family) -> set[str]:
    """Return the modules of wftools that the tests a family plays take, imports included."""
    modules: set[str] = set()
    for file in played_tests(family):
        spared = {module for name, module in NOT_RELIED_ON if name == family.name}
        modules |= written(file).tools - (spared if file == CONFTEST else set())
    return closure(modules, set())


@functools.cache
def compared(project: str, mark: str | None) -> frozenset[str]:
    """Return the files git follows that the tests of a run of Pytest name."""
    found = {name for file in marked(project, mark) for name in readings(project, file, mark)}
    return frozenset(found & tracked())


def read_by_tests(family: paths.Family) -> set[str]:
    """Return the files that the tests a family plays compare."""
    found = {name for project, mark in runs_of_pytest(family) for name in compared(project, mark)}
    if family.name in PLAYED_BY_A_MODULE:
        found |= readings(*PLAYED_BY_A_MODULE[family.name], None)
    otherwise = [names for (name, _), names in READ_OTHERWISE.items() if name == family.name]
    return found.union(*otherwise)


def helpers_left_asleep(family: paths.Family) -> set[str]:
    """Return the helpers of the tests of a family that do not wake it, by choice."""
    if family.name not in ASLEEP_BY_CHOICE:
        return set()
    return played_tests(family) - {PLAYED_BY_A_MODULE[family.name][1]}


def relied_on(family: paths.Family) -> set[str]:
    """Return what must wake a family beside the tools it runs: its rules, and its tests."""
    tests = played_tests(family) - helpers_left_asleep(family)
    return settings(family) | tests | borrowed(family) | read_by_tests(family)


def workflow(path: Path) -> dict[Any, Any]:
    """Read a workflow."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def families_of_the_chain() -> dict[str, list[str]]:
    """Return, by family, the workflows the chain runs it with (ci.yml, by the outputs it reads)."""
    found: dict[str, list[str]] = {}
    for job in workflow(WORKFLOWS / "ci.yml")["jobs"].values():
        uses = job.get("uses", "")
        if not uses.startswith("./.github/workflows/"):
            continue
        woken = re.search(r"outputs\.([a-z-]+) == 'true'", job.get("if", ""))
        family = woken.group(1) if woken else Path(uses).stem
        found.setdefault(family, []).append(uses.removeprefix("./"))
    return found


def entries(family: paths.Family) -> list[str]:
    """Return the targets a family runs: its own, its workflows', and its harness's."""
    targets = [family.target]
    for name in families_of_the_chain().get(family.name, []):
        text = (REPOSITORY / name).read_text(encoding="utf-8")
        targets += re.findall(r"\bmake ([a-z][a-z0-9-]*)", text)
    if family.always or family.is_touched_by(HARNESS):
        text = (REPOSITORY / HARNESS).read_text(encoding="utf-8")
        targets += re.findall(r"make -C \.\. ([a-z][a-z0-9-]*)", text)
    return targets


def wakes(declaration: paths.Declaration, family: paths.Family, path: str) -> bool:
    """Tell whether a change of the path runs the family."""
    return family in declaration.touched([path])


@pytest.mark.story("US-2480")
def test_each_family_wakes_on_the_tools_its_checks_run() -> None:
    declaration = paths.read()
    missing: list[str] = []
    for family in declaration.families:
        modules, scripts = reached(entries(family))
        found = sorted(closure(modules, scripts) | scripts)
        missing += [
            f"{family.name}: {path}" for path in found if not wakes(declaration, family, path)
        ]
    assert missing == []


def unwoken(declaration: paths.Declaration) -> list[str]:
    """Return what a family judges by, its tests or what they take, that would not wake it."""
    return [
        f"{family.name}: {path}"
        for family in declaration.families
        for path in sorted(relied_on(family))
        if not wakes(declaration, family, path)
    ]


@pytest.mark.story("US-5580")
def test_each_family_wakes_on_what_its_checks_judge_by() -> None:
    # [US-5580] #6997: a threshold lowered, a tolerance added, a rule left out, an assertion
    # removed from a test or from its helper, a line of a file that a test in Python names and
    # compares. What it reads without naming it is out of sight: `testreadings.py` says which forms,
    # and `READ_OTHERWISE` holds the files found so.
    assert unwoken(paths.read()) == []


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    ("name", "path", "entry"),
    [
        ("chart", "tools/upgrade-known.toml", None),
        ("chart", "tools/kubernetes-maintained.toml", None),
        ("migrations", "tools/migrations-known.toml", None),
        ("keycloak", "backend/coverage-keycloak.toml", None),
        ("keycloak", "backend/pyproject.toml", None),
        ("keycloak", "backend/.python-version", None),
        ("keycloak", "tools/src/wftools/unexecuted.py", None),
        ("contract", "ruff.toml", None),
        ("contract", "backend/.python-version", None),
        ("back", "ruff.toml", None),
        ("tools", "ruff.toml", None),
        ("back", "tools/src/wftools/unexecuted.py", None),
        ("back", "tools/src/wftools/mockexchanges.py", "tools/src/wftools/mock*.py"),
        ("front", "tools/e2e-durations.json", None),
        ("service", "tools/e2e-service-durations.json", None),
        ("contract", "docs/spec/waterfall-spec.md", None),
        # The tests of a mark, their helpers — one that is itself a file of tests —, the conftest
        # they are played beside, and what guards the images they start.
        ("chart", "tools/tests/test_chartlocations.py", None),
        ("chart", "tools/tests/test_workbook_limits.py", None),
        ("chart", "tools/tests/test_transport_trial.py", None),
        ("chart", "tools/tests/dashboards.py", None),
        ("chart", "tools/tests/conftest.py", None),
        ("chart", "tools/src/wftools/mirror.py", None),
        ("keycloak", "tools/tests/test_openldap_entrypoint.py", None),
        ("keycloak", "tools/tests/dockerdaemon.py", None),
        ("keycloak", "tools/tests/imageguard.py", None),
        ("keycloak", "tools/src/wftools/mirror.py", None),
        ("keycloak", "backend/tests/test_keycloak_sign_in.py", "backend/tests/test_keycloak_*.py"),
        ("keycloak", "backend/tests/keycloak_support.py", None),
        ("keycloak", "backend/tests/realm.py", None),
        ("keycloak", "docs/exploitation/anonymisation.md", None),
        ("keycloak", "docs/exploitation/mise-a-jour.md", None),
        ("keycloak", "docs/exploitation/rattacher-une-personne-de-l-annuaire.md", None),
        # The plugin the test of the earlier backup is played with, its helpers alone left asleep.
        ("migrations", "tools/src/wftools/unexecuted.py", None),
        ("migrations", "tools/src/wftools/marks.py", None),
        # The files the tests compare, of the marked tests alone for a mark.
        ("chart", "deploy/compose/Caddyfile.prod", None),
        ("chart", "backend/src/waterfall/api/drain.py", None),
        ("chart", "frontend/Dockerfile", None),
        ("tools", "docs/measures/processes.json", None),
        ("tools", "docs/exploitation/chiffrement-chart.md", "docs/exploitation/**"),
        ("tools", "backend/src/waterfall/platform/metrics.py", None),
        ("tools", "frontend/pnpm-workspace.yaml", None),
        ("back", "deploy/compose/compose.prod.yaml", None),
        ("back", "frontend/messages/enums.en.json", None),
        ("back", "frontend/messages/enums.fr.json", None),
    ],
)
def test_what_a_family_judges_by_taken_out_of_its_paths_is_named(
    name: str, path: str, entry: str | None
) -> None:
    # [US-5580] The guard above fails for each of them, one entry taken out at a time.
    declaration = paths.read()
    taken = entry or path
    family = next(family for family in declaration.families if family.name == name)
    assert taken in family.paths
    kept = tuple(each for each in family.paths if each != taken)
    narrowed = dataclasses.replace(family, paths=kept)
    assert f"{name}: {path}" in unwoken(dataclasses.replace(declaration, families=(narrowed,)))


@pytest.mark.story("US-5580")
def test_the_tests_a_family_plays_are_read_from_its_marks_and_their_imports() -> None:
    # [US-5580] The guard above is only as good as what it reads.
    by_name = {family.name: family for family in paths.read().families}
    assert runs_of_pytest(by_name["chart"]) == {("tools", "chart")}
    assert runs_of_pytest(by_name["keycloak"]) == {("tools", "openldap"), ("backend", "keycloak")}
    assert runs_of_pytest(by_name["tools"]) == {("tools", None)}
    assert runs_of_pytest(by_name["back"]) == {("backend", None)}
    chart = played_tests(by_name["chart"])
    # One test of the file is marked; one of its helpers is a file of tests played elsewhere.
    assert {"tools/tests/test_isolated.py", "tools/tests/test_supervision.py", CONFTEST} <= chart
    assert "tools/tests/test_chartreplay.py" not in chart
    keycloak = played_tests(by_name["keycloak"])
    assert {"backend/tests/realm.py", "backend/tests/conftest.py", CONFTEST} <= keycloak
    assert "backend/tests/examples/conftest.py" not in keycloak
    assert "backend/tests/examples/conftest.py" in played_tests(by_name["back"])


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("project", ["tools", "backend"])
def test_a_mark_a_project_leaves_out_is_played_by_a_family(project: str) -> None:
    # [US-5580] The tests of the tools leave out those of the chart: were no family to select them,
    # they would be played nowhere.
    spared = left_out(project)
    runs = {run for family in paths.read().families for run in runs_of_pytest(family)}
    assert spared
    assert {(project, mark) for mark in spared} <= runs
    # A mark written in a helper would escape the reading of the files of tests.
    helpers = files_of_tests(project) - marked(project, None)
    assert [file for file in sorted(helpers) if written(file).marks & spared] == []


@pytest.mark.story("US-5580")
def test_what_is_left_asleep_is_still_there_to_leave() -> None:
    # [US-5580] An exception that no longer excepts anything goes.
    declaration = paths.read()
    by_name = {family.name: family for family in declaration.families}
    for name in ASLEEP_BY_CHOICE:
        family = by_name[name]
        woken = {file for file in played_tests(family) if wakes(declaration, family, file)}
        assert PLAYED_BY_A_MODULE[name][1] in woken
        assert helpers_left_asleep(family) - woken
    for name, path in NOT_READ:
        assert path in judged(by_name[name])
    taken = written(CONFTEST).tools
    for name, module in NOT_RELIED_ON:
        assert CONFTEST in played_tests(by_name[name])
        assert module in taken


@pytest.mark.story("US-5580")
def test_what_is_declared_read_otherwise_is_read_no_other_way() -> None:
    # [US-5580] A file the reading comes to find, a test no longer played or a file gone: it goes.
    by_name = {family.name: family for family in paths.read().families}
    for (name, test), files in READ_OTHERWISE.items():
        ((project, mark),) = [run for run in runs_of_pytest(by_name[name]) if run[0] in test]
        assert test in marked(project, mark)
        assert set(files) <= tracked()
        assert set(files) & readings(project, test, mark) == set()


@pytest.mark.story("US-5580")
def test_a_file_a_module_only_speaks_of_is_not_one_it_judges_by() -> None:
    # [US-5580] upgradeknown.py says it works as migrations-known.toml does, and reads its own.
    module = TOOLS / "upgradeknown.py"
    assert "migrations-known.toml" in module.read_text(encoding="utf-8")
    assert named(module) == {"tools/upgrade-known.toml"}


@pytest.mark.story("US-5270")
@pytest.mark.parametrize(
    "path",
    [
        "deploy/keycloak/realm/waterfall.yaml",
        "deploy/keycloak/extension/pom.xml",
        # The page whose command the upgrade plays before its rollback (`chartpolicy.PAGE`).
        "docs/exploitation/mise-a-jour.md",
    ],
)
def test_what_a_rollback_of_keycloak_depends_on_wakes_the_upgrade_of_the_chart(path: str) -> None:
    # #7815: a policy of the realm that calls an executor the version N has not broke the rollback,
    # which the family of the chart alone plays, and it slept.
    assert path in tracked()
    assert {"chart", "keycloak"} <= {family.name for family in paths.read().touched([path])}


# The jobs of ci.yml that act on every family: one selects them, the other judges them.
CHAIN_JOBS = ("changes", "gate")


@functools.cache
def tracked() -> frozenset[str]:
    """Return the files git follows, and those it would once added."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    return frozenset(name for name in listed.stdout.split("\0") if name)


def deciding(chain: dict[Any, Any] | None = None) -> set[str]:
    """Return the files that select the families and judge them all.

    The chain, the local actions its two jobs take, the Makefile they call, the modules those
    targets run with the package that holds them, the project uv runs them in with the interpreter
    it names, and the declaration they read. The chain is ci.yml, unless another is given.
    """
    jobs = (chain or workflow(WORKFLOWS / "ci.yml"))["jobs"]
    steps = [step for name in CHAIN_JOBS for step in jobs[name]["steps"]]
    targets = [
        target
        for step in steps
        for target in re.findall(r"\bmake ([a-z][a-z0-9-]*)", step.get("run", ""))
    ]
    actions = [
        step["uses"].removeprefix("./") for step in steps if step.get("uses", "").startswith("./")
    ]
    modules, scripts = reached(targets)
    _, variables, _ = makefile()
    projects = re.findall(r"--project (\S+)", expand("$(WFTOOLS)", variables))
    package = (TOOLS / "__init__.py").relative_to(REPOSITORY).as_posix()
    return {
        ".github/workflows/ci.yml",
        "Makefile",
        paths.DECLARATION.relative_to(REPOSITORY).as_posix(),
        package,
        *closure(modules, scripts),
        *scripts,
        *(f"{action}/action.yml" for action in actions),
        *(
            f"{project}/{name}"
            for project in projects
            for name in ("pyproject.toml", "uv.lock", ".python-version")
        ),
    }


def asleep(declaration: paths.Declaration) -> list[str]:
    """Return the deciding files whose change would leave a family asleep."""
    return sorted(
        path for path in deciding() if declaration.touched([path]) != declaration.families
    )


def superfluous(declaration: paths.Declaration) -> list[str]:
    """Return the entries of `shared` that match another file than the deciding ones, or none.

    One deciding file among those an entry matches does not make it right: `tools/**` holds
    most of them, and would wake every family on each of the tools.
    """
    decided = deciding()
    found: list[str] = []
    for entry in declaration.shared:
        matched = {path for path in tracked() if paths.matches(path, [entry])}
        if not matched or not matched <= decided:
            found.append(entry)
    return found


@pytest.mark.story("US-5580")
def test_shared_holds_what_selects_and_judges_every_family_and_nothing_else() -> None:
    # [US-5580] #6997: a file one family relies on goes among the paths of that family, not here.
    declaration = paths.read()
    assert asleep(declaration) == []
    assert superfluous(declaration) == []


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("entry", paths.read().shared)
def test_an_entry_taken_out_of_shared_leaves_a_family_asleep(entry: str) -> None:
    # [US-5580] The guard above fails for each entry of the list, the tools family waking or not.
    declaration = paths.read()
    kept = tuple(other for other in declaration.shared if other != entry)
    assert entry in asleep(dataclasses.replace(declaration, shared=kept))


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    "added",
    [
        "tools/src/wftools/roadmap.py",
        "tools/src/wftools/*.py",
        "tools/**",
        ".github/**",
        "**",
        "tools/absent.py",
    ],
)
def test_an_entry_of_shared_wider_than_what_decides_is_named(added: str) -> None:
    # [US-5580] The code of one check, put back in `shared`, would wake them all again: alone, or in
    # a pattern that matches a deciding file too.
    declaration = paths.read()
    widened = dataclasses.replace(declaration, shared=(*declaration.shared, added))
    assert superfluous(widened) == [added]


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("job", CHAIN_JOBS)
def test_a_local_action_of_the_jobs_that_select_and_judge_decides(job: str) -> None:
    # [US-5580] Neither job takes one today: the first to do so must bring it into `shared`.
    chain = workflow(WORKFLOWS / "ci.yml")
    action = ".github/actions/pnpm-store/action.yml"
    assert action not in deciding(chain)
    chain["jobs"][job]["steps"].append({"uses": "./.github/actions/pnpm-store"})
    assert deciding(chain) - deciding() == {action}


READ_ONLY_MOUNT = re.compile(
    r"^\s*- (\.{1,2}/[^:\s]+):[^:\s]+:(?:[^:\s]*,)?ro\b[^\n]*$", re.MULTILINE
)


def read_only(text: str) -> list[str]:
    """Return what a Compose file mounts read-only from a relative path, `ro` at any place."""
    return READ_ONLY_MOUNT.findall(text)


def mounted() -> list[str]:
    """Return what compose.service.yaml mounts read-only from the repository."""
    compose = REPOSITORY / "deploy" / "compose"
    text = (compose / "compose.service.yaml").read_text(encoding="utf-8")
    return sorted(
        (compose / name).resolve().relative_to(REPOSITORY.resolve()).as_posix()
        for name in read_only(text)
    )


@pytest.mark.story("US-2800")
def test_a_mount_is_read_only_whatever_the_place_of_ro_in_its_options() -> None:
    # [US-2800] #3911: `ro` leads the options, follows another, or is the one; a mount that is
    # writable, or only named `rotate`, is not taken.
    text = """
    volumes:
      - ./a.sql:/a.sql:ro
      - ./b.sql:/b.sql:z,ro
      - ../c.sql:/c.sql:delegated,ro
      - ./d.sql:/d.sql:ro,z
      - ./e.sql:/e.sql:rw
      - ./f.sql:/f.sql:rotate
      - data:/var/lib:ro
    """
    assert read_only(text) == ["./a.sql", "./b.sql", "../c.sql", "./d.sql"]


@pytest.mark.story("US-2480")
def test_what_the_service_platform_mounts_wakes_a_family_that_starts_it() -> None:
    declaration = paths.read()
    callers = [
        family
        for family in declaration.families
        if "deploy/compose/compose.service.yaml" in family.paths
    ]
    assert callers
    missing = [
        path
        for path in mounted()
        if not any(wakes(declaration, family, path) for family in callers)
    ]
    assert missing == []


@pytest.mark.story("US-2480")
def test_each_family_wakes_on_its_workflows_and_the_local_actions_they_take() -> None:
    declaration = paths.read()
    missing: list[str] = []
    for family in declaration.families:
        for name in families_of_the_chain().get(family.name, []):
            taken = [name]
            for job in workflow(REPOSITORY / name)["jobs"].values():
                taken += [
                    step["uses"].removeprefix("./") + "/action.yml"
                    for step in job.get("steps", [])
                    if step.get("uses", "").startswith("./")
                ]
            missing += [
                f"{family.name}: {path}" for path in taken if not wakes(declaration, family, path)
            ]
    assert missing == []


@pytest.mark.story("US-2480")
def test_the_reading_sees_what_it_must() -> None:
    # The guard above is only as good as what it reads: what each family is known to run.
    declaration = paths.read()
    by_name = {family.name: family for family in declaration.families}
    front = closure(*reached(entries(by_name["front"])))
    assert {"tools/src/wftools/catalogs.py", "tools/src/wftools/mock.py"} <= front
    contract = reached(entries(by_name["contract"]))
    assert "docs/api/tools/inventory.py" in contract[1]
    assert "tools/src/wftools/projection.py" in closure(*contract)
    assert "tools/src/wftools/codecoverage.py" in closure(*reached(["check-keycloak"]))
    # What check-chart runs is named by variables it lets the chain set (`CHART_CHECKS ?=`).
    assert {"lint-chart", "test-chart", "chart-trial", "chart-upgrade"} <= played(["check-chart"])
    # The scripts run by `python3 $(CURDIR)/…`, and the tools the launcher runs.
    launched = reached(["check-back"])[1]
    assert {"tools/src/wftools/launch.py", "tools/src/wftools/slots.py"} <= launched
    for target in ("check-service", "check-keycloak", "check-front-image"):
        assert {"tools/src/wftools/launch.py", "tools/src/wftools/slots.py"} <= reached([target])[1]
    assert {
        "deploy/compose/garage.toml",
        "deploy/compose/storage-buckets.sh",
        "fixtures/api",
        "deploy/keycloak/development",
    } <= set(mounted())
    assert families_of_the_chain()["front"] == [
        ".github/workflows/front.yml",
        ".github/workflows/e2e.yml",
    ]


@pytest.mark.story("US-4830")
def test_the_tools_family_wakes_on_the_paths_whose_durations_its_tests_hold() -> None:
    # test_e2eparts.py reads the specifications of frontend/e2e/ and the configuration of Playwright
    # that lists them: a path added without its duration must fail the pull request that adds it,
    # not the next one that touches the tools (#6518). Their helpers, which it does not read, and
    # the rest of the front, do not pay for the tools.
    declaration = paths.read()
    tools = next(family for family in declaration.families if family.name == "tools")
    woken = [
        "frontend/e2e/service/added-path.spec.ts",
        "frontend/e2e/added-shared-path.spec.ts",
        "frontend/e2e/reference/added.spec.ts",
        HARNESS,
    ]
    assert [path for path in woken if not wakes(declaration, tools, path)] == []
    spared = [
        "frontend/e2e/entry-picker.ts",
        "frontend/e2e/service/shared.ts",
        "frontend/src/app/page.tsx",
        "frontend/src/components/grid.test.tsx",
    ]
    assert [path for path in spared if wakes(declaration, tools, path)] == []
    read = sorted((REPOSITORY / "frontend" / "e2e").rglob("*.spec.ts"))
    assert read
    assert [
        path
        for path in read
        if not wakes(declaration, tools, path.relative_to(REPOSITORY).as_posix())
    ] == []


@pytest.mark.story("US-5530")
def test_the_tools_family_wakes_on_what_node_loads_in_the_server_of_the_browser() -> None:
    # test_e2ebrowser.py plays e2e-run-server, where Node loads this file by stripping its types:
    # what Vitest and Playwright take and Node does not must fail the pull request that writes it.
    declaration = paths.read()
    tools = next(family for family in declaration.families if family.name == "tools")
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    code = re.search(r"^e2e-run-server = (.*)$", makefile, re.MULTILINE)
    assert code is not None
    loaded = [f"frontend/{name}" for name in re.findall(r'resolve\("(e2e/[^"]+)"\)', code.group(1))]
    assert loaded == ["frontend/e2e/door-name.ts"]
    assert [path for path in loaded if not wakes(declaration, tools, path)] == []


# The directories the tests of the tools go through, which `testreadings.py` does not follow: the
# test, what it writes, and a file it would read there, there already or not (#7385). The guard sees
# only the directories declared here by hand: a new one a test goes through is not noticed.
GONE_THROUGH = [
    ("test_exporters.py", '"migrations" / "versions"', "migrations/versions/9999_added.py"),
    ("test_data_origin.py", '"waterfall" / "witness"', "witness/added.py"),
    ("test_chain.py", 'CORE.glob("*/__init__.py")', "core/added/__init__.py"),
]


@pytest.mark.story("US-5580")
def test_the_tools_family_wakes_on_the_directories_its_tests_go_through() -> None:
    declaration = paths.read()
    tools = next(family for family in declaration.families if family.name == "tools")
    tests = REPOSITORY / "tools" / "tests"
    for test, says, _ in GONE_THROUGH:
        assert says in (tests / test).read_text(encoding="utf-8")
    images_read = (tests / "test_images.py").read_text(encoding="utf-8")
    roots_read = re.search(r"^ROOTS = \((.*)\)$", images_read, re.MULTILINE)
    assert roots_read is not None
    named_roots = re.findall(r'"([^"]+)"', roots_read.group(1))
    assert {"docs/dev", "docs/exploitation"} <= set(named_roots)
    read = [f"backend/src/waterfall/{path}" for *_, path in GONE_THROUGH]
    read += [file for file in tracked() if file.startswith(tuple(f"{r}/" for r in named_roots))]
    read += [*files_of_tests("backend"), "backend/tests/added_support.py"]
    assert [path for path in sorted(read) if not wakes(declaration, tools, path)] == []


# What a file of the front reads out of frontend/ by a path written in several pieces. These are
# declared by hand, and `read_by_the_front` sees only a path written in one piece: a new reading in
# pieces is not noticed.
READ_IN_PIECES = {
    "frontend/src/help/help.test.ts": ("docs/spec/waterfall-spec.md",),
    "frontend/src/components/ui/color-tint.test.ts": ("fixtures/planning/label_ink_cases.json",),
    "frontend/e2e/exchanges.spec.ts": ("fixtures/msproject/14-calendar-gap-seven-hours.xml",),
    "frontend/src/theme/brand.test.ts": ("docs/assets/waterfall_logo.svg",),
    "frontend/src/api/server.test.ts": ("deploy/compose/compose.prod.yaml",),
}


def read_by_the_front() -> set[str]:
    """Return what the code of the front names out of frontend/, but the paths of the service."""
    sources = [
        path
        for path in tracked()
        if path.startswith("frontend/")
        and not path.startswith("frontend/e2e/service/")
        and path.endswith((".ts", ".tsx", ".mts", ".mjs"))
    ]
    above = re.compile(r"\.\./((?:docs|deploy|fixtures|backend|tools)/[\w./-]*[\w-])")
    found = {
        name
        for path in sources
        for name in above.findall((REPOSITORY / path).read_text(encoding="utf-8"))
    }
    # A directory is read through one of its files, whichever it is.
    return {f"{name}/added" if (REPOSITORY / name).is_dir() else name for name in found}


@pytest.mark.story("US-5580")
def test_the_front_family_wakes_on_what_its_tests_read_out_of_the_front() -> None:
    declaration = paths.read()
    front = next(family for family in declaration.families if family.name == "front")
    found = read_by_the_front()
    # The reading sees what it must.
    assert {
        "fixtures/entries.json",
        "fixtures/duration-suffixes.json",
        "fixtures/api/added",
        "docs/assets/added",
        "deploy/compose/compose.dev.yaml",
    } <= found
    for path, files in READ_IN_PIECES.items():
        text = (REPOSITORY / path).read_text(encoding="utf-8")
        for file in files:
            assert file in tracked()
            assert Path(file).name in text, f"{path} no longer reads {file}"
            found.add(file)
    assert [path for path in sorted(found) if not wakes(declaration, front, path)] == []
