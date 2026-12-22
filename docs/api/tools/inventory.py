#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Regenerate INVENTORY.md from the contract.

One row per operation, with the requirements its own summary and description cite
— not those its parameters, bodies or responses happen to mention — then the
coverage: how many requirements of the specification the contract cites, and
which ones it does not, with for each domain the reason it has no reason to.

Fails when a component of the contract — schema, response, parameter, example — is referred to
by nothing (CTA-07); when an operation cites no requirement and is not declared below as one
that realises none, so that the traceability rule is checked and not merely asked
for in CONTRIBUTING; and, before writing anything, when a file of `paths/` is no
declared family, or a declared family has no file, so that no operation escapes it.

The document itself is written in French, like the specification it mirrors; only
this program and its console output are in English.
"""

import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

import yaml

from wftools import projection

if TYPE_CHECKING:
    from collections.abc import Iterator

ROOT = Path(__file__).resolve().parent.parent

FAMILIES: list[tuple[str, str]] = [
    ("system", "Système, métriques et traitements de fond"),
    ("me", "Compte courant, préférences et avatar"),
    ("access", "Comptes, rôles et permissions"),
    ("platform", "Sauvegarde et restauration"),
    ("audit", "Journal d'audit"),
    ("reference", "Référentiel commun"),
    ("projects", "Projets, cycle de vie, lotissement, contributeurs"),
    ("revisions", "Révisions, structures et arbre commun"),
    ("analysis", "Indicateurs de devis, de reste à engager et de projet"),
    ("risks", "Risques et provisions"),
    ("costs", "Coûts réels"),
    ("exchanges", "Échanges par fichier"),
    ("portfolio", "Portefeuille"),
]

# Why a whole requirement domain legitimately has no surface in the contract.
REASONS: dict[str, str] = {
    "ADM": "Le compte technique (WF-ADM-0210), ajouté par la spécification 1.0.16 : EP-47 écrit "
    "son contrat (US-5290), dont les issues s'ouvrent avec celles de ses lots.",
    "ARC": "Choix d'architecture interne : noyau unique, rôles des composants de données, "
    "empaquetage, autorité du serveur, absence d'état. Ils se vérifient sur le dépôt "
    "et le déploiement. Les clients du contrat (WF-ARC-0120), ajoutés par la spécification "
    "1.0.16 : EP-47 écrit ce que le contrat en dit (US-5320).",
    "CMP": "Compatibilité des navigateurs et largeurs d'affichage : propriété du front.",
    "DAT": "Partitionnement et migrations : propriétés du schéma, invisibles du contrat.",
    "EXP": "Exploitation : environnements, amorçage, mise à jour, perte maximale. Aucune "
    "n'est une opération d'API.",
    "DEV": "La page de chiffrage (WF-DEV-0110), ajoutée par la spécification 1.0.16 : EP-46 la "
    "réalise sur les opérations du devis et du reste à engager, et y écrit ce que le contrat "
    "en cite.",
    "IHM": "Invariants d'interface : navigation, accessibilité, aide en ligne. Ils vivent "
    "dans le front.",
    "IND": "La marque d'une survenance sur les courbes de valeur acquise (WF-IND-0140), ajoutée "
    "par la spécification 1.0.9 : EP-30 écrit son contrat (US-3120), dont les issues s'ouvrent "
    "avec celles de ses lots.",
    "INTF": "Les trois usages d'acteurs décrivent le contenu des rôles prédéfinis, servi par "
    "le catalogue des permissions ; la règle de traduction vit dans le front.",
    "RIS": "La mise à jour du devis propre d'un risque (WF-RIS-0070) et la gravité d'un risque "
    "(WF-RIS-0080), ajoutées par la spécification 1.0.9 : EP-30 écrit leur contrat (US-3090, "
    "US-3080), dont les issues s'ouvrent avec celles de ses lots.",
    "QUA": "Chaîne de vérification : tests, analyse statique, jeu de données, mesures. Elle "
    "s'exerce sur le contrat, elle n'y figure pas.",
}

# Operations that legitimately realise no requirement: they exist because HTTP or a
# supervision tool needs them, not because the specification asked for them.
NO_REQUIREMENT: dict[str, str] = {}

RE_OPERATION = re.compile(
    r"^  (get|post|put|patch|delete):\n(.*?)(?=\n  [a-z]+:\n|\Z)", re.DOTALL | re.MULTILINE
)
# The summary and the description of an operation, wherever they come among its keys: the key,
# then every line indented under it, the blank lines between the paragraphs of a folded
# description included, up to the next key at the indentation of the operation's own keys.
RE_OWN_WORDS = re.compile(
    r"^    (?:summary|description):[^\n]*(?:\n(?: {6}[^\n]*| *(?=\n|\Z)))*", re.MULTILINE
)
RE_REQUIREMENT = re.compile(r"WF-[A-Z]+-\d{4}")


@dataclass(frozen=True, slots=True)
class Operation:
    """An operation of the contract, and the requirements its own words cite."""

    family: str
    path: str
    method: str
    identifier: str
    operation: str
    requirements: tuple[str, ...]


def _first(pattern: str, text: str) -> str:
    found = re.search(pattern, text)
    return found.group(1) if found else ""


def _hidden(path: Path) -> bool:
    """Say whether a file of `paths/` is hidden, or under a hidden directory: an editor's own."""
    return any(part.startswith(".") for part in path.relative_to(ROOT / "paths").parts)


def unknown_path_files() -> list[str]:
    """Return the YAML files of `paths/` no family declares, and the families without a file.

    Only the visible YAML files count: a file an editor leaves beside them — a swap file, a hidden
    backup — is no family.

    The inventory reads its families, each under its title, from the list above: a file of
    `paths/` it did not know would leave its operations out of the table and out of the check
    that each cites a requirement, without a word (#538).
    """
    present = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "paths").rglob("*")
        if path.is_file() and path.suffix in {".yaml", ".yml"} and not _hidden(path)
    }
    declared = {f"paths/{family}.yaml" for family, _ in FAMILIES}
    return sorted(present ^ declared)


RE_ROOT_REFERENCE = re.compile(
    r"^  (/[^\s:]*):\n    \$ref: \./paths/([\w/-]+)\.yaml#/(\S+)$", re.MULTILINE
)
"""A path of the root of the contract and the file and pointer of `paths/` that it refers to."""


def unreferenced_paths() -> list[str]:
    """Return the paths of `paths/` the root forgets, and its references to paths none writes.

    The contract is what the root reaches: Redocly lints it, the bundle carries it to the client
    of the front, the models of the service and the fake back. A path written in `paths/` and
    forgotten in the root escapes them all, while the inventory, which reads `paths/`, lists it
    (#845): `createPasswordSetupLink` stayed so for weeks.
    """
    written = {
        (family, header)
        for family, _ in FAMILIES
        if (ROOT / "paths" / f"{family}.yaml").exists()
        for header in re.findall(
            r"^(/[^\s:]*):",
            (ROOT / "paths" / f"{family}.yaml").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    }
    referenced = {
        (family, pointer.replace("~1", "/").replace("~0", "~"))
        for _, family, pointer in RE_ROOT_REFERENCE.findall(
            (ROOT / "openapi.yaml").read_text(encoding="utf-8")
        )
    }
    return sorted(
        [
            f"paths/{family}.yaml {path} is not referred to by openapi.yaml"
            for family, path in written - referenced
        ]
        + [
            f"openapi.yaml refers to {path} in paths/{family}.yaml, which has no such path"
            for family, path in referenced - written
        ]
    )


COMPONENT_FILES = (
    "components/common.yaml",
    "components/responses.yaml",
    "components/parameters.yaml",
)
"""The files of components besides `components/schemas/`: each top-level key is a component."""


NOT_EXAMPLES: dict[str, str] = {
    "project_state_transitions.json": "the chronology of the states of a project, read by the "
    "tests of the service and of the front",
    "witness_costs.json": "the witness of the costs, read by the tests of the importers",
    "witness_lines.json": "the witness of the lines of an estimate, read by the tests",
    "witness_risks.json": "the witness of the risks, read by the tests",
    "witness_structures.json": "the witness of the structures, read by the tests",
    "witness_tasks.json": "the witness of the tasks, read by the tests",
}
"""The files of `fixtures/api/` that are data of the tests, no example of the contract."""


def _component_files() -> list[Path]:
    """Return the files whose top-level keys are components, relative to nothing: absolute."""
    return [
        *(ROOT / name for name in COMPONENT_FILES),
        *sorted((ROOT / "components" / "schemas").glob("*.yaml")),
    ]


def _load(path: Path) -> dict[str, object]:
    """Parse a YAML file of the contract into its top-level mapping."""
    loaded: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        return {}
    return {str(key): value for key, value in cast("dict[object, object]", loaded).items()}


def _references(node: object) -> Iterator[str]:
    """Yield every `$ref` value, and every schema a `discriminator.mapping` names, under a node.

    A discriminator's mapping cites its schemas by a pointer, not by a `$ref`: a schema only a
    mapping names is not dead. OpenAPI also admits a bare schema name (`round: Round`): it is read
    as the schema of that name in the file the mapping is written in, as `#/Round` would be.
    """
    if isinstance(node, dict):
        for key, value in cast("dict[object, object]", node).items():
            if key == "$ref" and isinstance(value, str):
                yield value
            elif key == "discriminator" and isinstance(value, dict):
                found = cast("dict[object, object]", value)
                mapping = found.get("mapping")
                if isinstance(mapping, dict):
                    yield from (
                        each if "/" in each or "#" in each else f"#/{each}"
                        for each in cast("dict[object, object]", mapping).values()
                        if isinstance(each, str)
                    )
                yield from _references({k: v for k, v in found.items() if k != "mapping"})
            else:
                yield from _references(value)
    elif isinstance(node, list):
        for value in cast("list[object]", node):
            yield from _references(value)


def _target(source: Path, reference: str) -> tuple[Path, str | None]:
    """Return the file a reference points to and the first segment of its pointer, if any."""
    location, _, pointer = reference.partition("#")
    target = (source.parent / location).resolve() if location else source.resolve()
    first = pointer.lstrip("/").split("/")[0].replace("~1", "/").replace("~0", "~")
    return target, first or None


def unreferenced_components() -> list[str]:
    """Return the schemas, responses, parameters and examples that nothing refers to.

    A component nothing refers to is dead weight the contract carries, lints, bundles and
    generates a model of (CTA-07, CTB-14): `Conflict`, `ActiveFlag` and `ProjectSummary` stayed
    so for months. What counts is what the root reaches: the operations of `paths/`, then, from
    each component reached, the components it refers to. A component only another dead
    component refers to is dead too. An example is a file of `fixtures/api/`, cited by a `$ref`
    to its file.
    """
    parsed: dict[Path, dict[str, object]] = {}
    for path in _component_files():
        if not path.exists():
            continue
        parsed[path.resolve()] = _load(path)
    roots = [
        ROOT / "openapi.yaml",
        *(path for path in sorted((ROOT / "paths").rglob("*.yaml")) if not _hidden(path)),
    ]
    pending: list[tuple[Path, object]] = [(path, _load(path)) for path in roots]
    reached: set[tuple[Path, str]] = set()
    cited: set[Path] = set()
    while pending:
        source, node = pending.pop()
        for reference in _references(node):
            target, name = _target(source, reference)
            if target.suffix == ".json":
                cited.add(target)
            elif name is not None and (target, name) not in reached and target in parsed:
                reached.add((target, name))
                pending.append((target, parsed[target].get(name)))
    dead = [
        f"{path.relative_to(ROOT.resolve()).as_posix()} {name} is referred to by nothing"
        for path, components in parsed.items()
        for name in components
        if (path, name) not in reached
    ]
    fixtures = (ROOT / ".." / ".." / "fixtures" / "api").resolve()
    dead += [
        f"fixtures/api/{path.relative_to(fixtures).as_posix()} is referred to by nothing"
        for path in sorted(fixtures.rglob("*.json"))
        if path.resolve() not in cited and path.relative_to(fixtures).as_posix() not in NOT_EXAMPLES
    ]
    return sorted(dead)


def own_words(body: str) -> str:
    """Return what an operation says of itself: its summary and its whole description.

    Only the operation's own words count: a requirement cited by a parameter, a shared response
    or a schema says nothing about what this operation realises.
    """
    return "\n".join(RE_OWN_WORDS.findall(body))


def operations() -> Iterator[Operation]:
    """Yield every operation of the contract, by family then by path."""
    for family, _ in FAMILIES:
        path_file = ROOT / "paths" / f"{family}.yaml"
        for block in re.split(r"\n(?=/)", path_file.read_text(encoding="utf-8")):
            header = re.match(r"^(/[^\s:]*):", block)
            if not header:
                continue
            for found in RE_OPERATION.finditer(block):
                body = found.group(2)
                identifier = _first(r"operationId: (\w+)", body)
                yield Operation(
                    family=family,
                    path=header.group(1),
                    method=found.group(1).upper(),
                    identifier=identifier,
                    operation=_first(r"summary: (.*)", body).strip().strip("'") or identifier,
                    requirements=tuple(sorted(set(RE_REQUIREMENT.findall(own_words(body))))),
                )


def contract_sources() -> list[Path]:
    """Return the files the contract is written in, never a bundle built from them.

    `make build-openapi` writes the bundle beside them, ignored by git and embedding the
    examples of `fixtures/api/`: read with them, a requirement cited only by an example
    would count or not depending on whether a bundle, perhaps stale, lies on the machine.
    """
    return [
        ROOT / "openapi.yaml",
        *sorted((ROOT / "paths").rglob("*.yaml")),
        *sorted((ROOT / "components").rglob("*.yaml")),
    ]


def requirements_of_the_document() -> dict[str, str]:
    """Return the key and the title of every requirement, the example of §1.3.1 excepted."""
    return {r.key: r.title for r in projection.read() if not r.is_example}


def _table(ops: list[Operation]) -> list[str]:
    lines: list[str] = []
    for family, title in FAMILIES:
        of_family = [o for o in ops if o.family == family]
        counted = "opération" if len(of_family) == 1 else "opérations"
        lines += [
            f"## {title}",
            "",
            f"`paths/{family}.yaml` — {len(of_family)} {counted}",
            "",
            "| Méthode | Chemin | Opération | Exigences citées |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {o.method} | `{o.path}` | {o.operation} | {', '.join(o.requirements) or '—'} |"
            for o in of_family
        ]
        lines.append("")
    return lines


def _document(ops: list[Operation], cited: set[str], everything: dict[str, str]) -> list[str]:
    missing: dict[str, list[str]] = defaultdict(list)
    for identifier in sorted(set(everything) - cited):
        missing[identifier.split("-")[1]].append(identifier)
    lines = [
        "# Inventaire des endpoints",
        "",
        "Établi depuis `openapi.yaml` par `tools/inventory.py`, et régénérable par",
        "`make inventory`. La colonne « Exigences » ne donne que celles que l'opération",
        "cite dans ses propres mots, résumé ou description ; les paramètres, les corps et",
        "les réponses en citent d'autres, comptées dans la couverture ci-dessous mais pas",
        "dans le tableau.",
        "",
        (
            f"**{len(ops)} opérations sur {len({o.path for o in ops})} chemins, "
            f"dans {len(FAMILIES)} familles.**"
        ),
        (
            f"Le contrat cite **{len(cited & set(everything))} des {len(everything)} exigences** "
            "de la spécification."
        ),
        "",
        *_table(ops),
        "## Exigences que le contrat ne cite pas",
        "",
        (
            f"{sum(len(v) for v in missing.values())} sur {len(everything)}. Aucune n'est un "
            "oubli : ce sont celles qui n'ont pas de"
        ),
        "surface d'interface, et il vaut mieux qu'elles n'en aient pas.",
        "",
        "| Domaine | Exigences | Pourquoi aucune surface d'API |",
        "|---|---|---|",
    ]
    lines += [
        f"| {domain} | {', '.join(missing[domain])} | {REASONS.get(domain, 'à expliquer')} |"
        for domain in sorted(missing)
    ]
    return lines


def main() -> int:
    """Regenerate INVENTORY.md, and fail on an undeclared silence."""
    unknown = unknown_path_files()
    for name in unknown:
        print(f"  ! family and path file do not match: {name}", file=sys.stderr)
    if unknown:
        return 1
    loose = unreferenced_paths() + unreferenced_components()
    for message in loose:
        print(f"  ! {message}", file=sys.stderr)
    if loose:
        return 1
    if not projection.PROJECTION.exists():
        print(f"specification not found: {projection.PROJECTION}", file=sys.stderr)
        return 1
    ops = list(operations())
    contract = "".join(f.read_text(encoding="utf-8") for f in contract_sources())
    cited = set(RE_REQUIREMENT.findall(contract))
    everything = requirements_of_the_document()
    lines = _document(ops, cited, everything)
    (ROOT / "INVENTORY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"INVENTORY.md — {len(ops)} operations, "
        f"{len(cited & set(everything))}/{len(everything)} requirements cited"
    )
    uncited_domains = {identifier.split("-")[1] for identifier in set(everything) - cited}
    undeclared = sorted(domain for domain in uncited_domains if domain not in REASONS)
    silent = [o for o in ops if not o.requirements and o.identifier not in NO_REQUIREMENT]
    for domain in undeclared:
        print(f"  ! domain with no declared reason: {domain}", file=sys.stderr)
    for o in silent:
        print(
            f"  ! operation citing no requirement: {o.identifier} ({o.method} {o.path})",
            file=sys.stderr,
        )
    return 1 if undeclared or silent else 0


if __name__ == "__main__":
    sys.exit(main())
