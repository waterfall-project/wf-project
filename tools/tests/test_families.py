# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Each family wakes on what its checks run: its workflow, its local actions, its tools.

A family of checks runs a target of the Makefile in its workflow, and whatever the workflow and the
harness of Playwright start besides; those targets run modules of wftools and scripts that import
them. Each module and each script must wake the family, or a pull request could weaken a check
without the chain running it (tools/paths.toml). So must what those checks judge by: the thresholds,
the tolerances and the rules they read. Read from the Makefile, the workflows, the imports and the
paths the modules name, never declared a second time, but for what a command finds by itself
(`FOUND_BY_ITSELF`).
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

from wftools import REPOSITORY, paths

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
        if defined := re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:?=\s*(.*)$", line):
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
    _, _, rules = makefile()
    pending, seen = list(targets), set[str]()
    while pending:
        target = pending.pop()
        if target in seen or target not in rules:
            continue
        seen.add(target)
        prerequisites, recipe = rules[target]
        pending += re.findall(r"[a-z][a-z0-9-]+", " ".join(prerequisites))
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


def named(path: Path) -> set[str]:
    """Return the files of tools/ a module names by their path, `REPOSITORY / "tools" / …`.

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
    return {name for name in found if name.startswith("tools/") and (REPOSITORY / name).is_file()}


def played_recipes(targets: list[str]) -> str:
    """Return the recipes the targets run, their variables replaced."""
    _, variables, rules = makefile()
    return expand(_recipes(rules, played(targets)), variables)


def settings(family: paths.Family) -> set[str]:
    """Return the thresholds, the tolerances and the rules the checks of a family judge by."""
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
    return {name for name in found if (family.name, name) not in NOT_READ}


def borrowed(family: paths.Family) -> set[str]:
    """Return the modules of wftools that the tests of the back a family plays take.

    Those it imports, and the plugins of Pytest it names.
    """
    if not re.search(r"cd backend &&.*\bpytest\b", played_recipes(entries(family))):
        return set()
    modules: set[str] = set()
    for path in sorted((REPOSITORY / "backend" / "tests").rglob("*.py")):
        if not family.is_touched_by(path.relative_to(REPOSITORY).as_posix()):
            continue
        modules |= set(imported(path))
        modules |= {
            node.value.removeprefix("wftools.")
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and re.fullmatch(r"wftools\.\w+", node.value)
        }
    return closure(modules, set())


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
    """Return what a family judges by, or its tests of the back take, that would not wake it."""
    return [
        f"{family.name}: {path}"
        for family in declaration.families
        for path in sorted(settings(family) | borrowed(family))
        if not wakes(declaration, family, path)
    ]


@pytest.mark.story("US-5580")
def test_each_family_wakes_on_what_its_checks_judge_by() -> None:
    # [US-5580] #6997: a threshold lowered, a tolerance added, a rule left out, a line of the back
    # that a test compares to a constant of the tools.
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
def test_a_file_a_module_only_speaks_of_is_not_one_it_judges_by() -> None:
    # [US-5580] upgradeknown.py says it works as migrations-known.toml does, and reads its own.
    module = TOOLS / "upgradeknown.py"
    assert "migrations-known.toml" in module.read_text(encoding="utf-8")
    assert named(module) == {"tools/upgrade-known.toml"}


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
