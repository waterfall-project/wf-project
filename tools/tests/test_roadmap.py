# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the confrontation of the roadmap with the requirements of the document."""

import subprocess
from typing import TYPE_CHECKING

import pytest

from wftools import projection, roadmap

if TYPE_CHECKING:
    from pathlib import Path

BLOCK = """\
```yaml exigence
section: "4.7"
id: "{identifier}"
titre: "Titre"
flexibilite: "F0"
fbs: "FBS-4"
pbs: "PBS-5.2"
corps: "Corps."
motif: "Motif."
verification: "Le rapport cite chaque exigence. Le retrait d’un test la découvre."
```
"""

EPIC = """\
---
id: EP-09
titre: Un EPIC d'essai
statut: {status}
depend_de: rien
famille: {family}
issue:
---

# EP-09 — Essai

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-QUA-0010-A` | Titre | {scope} | US-0900 |

---

## US-0900 — Une US d'essai

- **statut** : à faire
- **exigences** : {cited}
- **opérations** : aucune

**Critères d'acceptation.**

- `WF-QUA-0010-A` — « Le rapport cite chaque exigence. »
- écart : « Le retrait d'un test la
  découvre. » attend un autre EPIC.
"""


def document(*identifiers: str) -> tuple[projection.Requirement, ...]:
    """Read requirements with these identifiers and the same Vérif field."""
    return projection.parse("".join(BLOCK.format(identifier=i) for i in identifiers))


def epic(
    status: str = "en cours",
    scope: str = "entière",
    cited: str = "`WF-QUA-0010-A`",
    text: str = EPIC,
    family: str = "front, back",
) -> roadmap.Epic:
    """Read the sample epic, with some of its fields replaced."""
    filled = text.format(status=status, scope=scope, cited=cited, family=family)
    return roadmap.parse_epic("EP-09", filled)


def problems(*epics: roadmap.Epic, identifiers: tuple[str, ...] = ("WF-QUA-0010-A",)) -> list[str]:
    """Confront epics with a document of these requirements."""
    return roadmap.confront(epics, document(*identifiers)).problems


def test_an_epic_is_read() -> None:
    read = epic()
    assert (read.identifier, read.status) == ("EP-09", "en cours")
    assert read.families == ("front", "back")
    assert read.rows == (roadmap.Row("WF-QUA-0010-A", closes=True, title="Titre", scope="entière"),)
    assert [(s.identifier, s.requirements) for s in read.stories] == [
        ("US-0900", ("WF-QUA-0010-A",))
    ]


def test_a_coherent_epic_passes() -> None:
    assert problems(epic()) == []


def test_a_sentence_quoted_across_lines_and_apostrophes_is_found() -> None:
    assert problems(epic()) == []  # « d'un » in the story, « d’un » in the document


def test_an_unknown_identifier_fails() -> None:
    found = problems(epic(cited="`WF-QUA-0099-A`"))
    assert "US-0900: cites WF-QUA-0099-A, unknown" in found


def test_an_outdated_revision_fails() -> None:
    found = problems(epic(), identifiers=("WF-QUA-0010-B",))
    assert "EP-09 table: cites WF-QUA-0010-A, now WF-QUA-0010-B" in found


def test_a_missing_sentence_fails_naming_story_requirement_and_sentence() -> None:
    text = EPIC.replace("- `WF-QUA-0010-A` — « Le rapport cite chaque exigence. »\n", "")
    found = problems(epic(text=text))
    assert found == [
        "US-0900: WF-QUA-0010-A: missing or truncated: « Le rapport cite chaque exigence. »"
    ]


def test_a_truncated_sentence_fails() -> None:
    text = EPIC.replace("« Le rapport cite chaque exigence. »", "« Le rapport cite chaque »")
    assert len(problems(epic(text=text))) == 1


def test_a_requirement_of_the_table_no_story_cites_fails() -> None:
    found = problems(epic(cited="aucune — outil du dépôt"))
    assert "EP-09: WF-QUA-0010-A is in the table but no story cites it" in found


def test_an_epic_to_plan_may_have_no_story_yet() -> None:
    assert problems(epic(status=roadmap.TO_PLAN, cited="aucune — outil du dépôt")) == []


@pytest.mark.parametrize(
    ("scopes", "closers"),
    [
        (("début — close en EP-10",), "no epic"),
        (("entière", "fin — amorcée en EP-09"), "EP-09, EP-10"),
    ],
)
def test_a_requirement_closed_by_no_epic_or_by_two_fails(
    scopes: tuple[str, ...], closers: str
) -> None:
    epics = [epic(scope=scope) for scope in scopes]
    epics = [
        roadmap.Epic(f"EP-{9 + n:02d}", e.status, e.rows, e.stories, e.families)
        for n, e in enumerate(epics)
    ]
    assert f"WF-QUA-0010-A: closed by {closers}, and by one epic only" in problems(*epics)


@pytest.mark.parametrize("family", ["front", "back", "plateforme", "front, back, plateforme"])
def test_an_epic_declares_one_family_or_several(family: str) -> None:
    assert problems(epic(family=family)) == []


@pytest.mark.parametrize(
    ("family", "problem"),
    [
        ("", "EP-09: its front matter declares no famille (front, back, plateforme)"),
        ("front, métier", "EP-09: famille « métier » is unknown (front, back, plateforme)"),
        ("back, front, back", "EP-09: famille « back » is declared more than once"),
    ],
)
def test_a_missing_unknown_or_repeated_family_fails(family: str, problem: str) -> None:
    assert problems(epic(family=family)) == [problem]


def test_an_epic_without_a_family_field_fails() -> None:
    text = EPIC.replace("famille: {family}\n", "")
    assert problems(epic(text=text)) == [
        "EP-09: its front matter declares no famille (front, back, plateforme)"
    ]


def test_uncited_requirements_are_listed_without_failing() -> None:
    findings = roadmap.confront((epic(),), document("WF-QUA-0010-A", "WF-QUA-0020-A"))
    assert findings.uncited == ["WF-QUA-0020-A"]
    assert findings.problems == ["WF-QUA-0020-A: closed by no epic, and by one epic only"]


def test_the_example_of_the_document_is_left_out() -> None:
    findings = roadmap.confront((epic(),), document("WF-QUA-0010-A", projection.EXAMPLE_IDENTIFIER))
    assert findings.problems == []
    assert findings.uncited == []


MAKEFILE = """\
check: ## Run what the change touches
\t@echo check

lint-back: ## Lint
\t@echo lint
"""


def test_the_targets_of_a_makefile_are_read() -> None:
    assert roadmap.targets(MAKEFILE) == {"check", "lint-back"}


def test_a_command_an_agent_cites_must_exist() -> None:
    texts = {
        ".claude/agents/a.md": "Lance `make check`, puis `make lint-back` et `make lint-fron`."
    }
    assert roadmap.missing_commands(texts, roadmap.targets(MAKEFILE)) == [
        ".claude/agents/a.md: cites `make lint-fron`, which the Makefile does not define"
    ]


def test_a_command_with_arguments_is_read_by_its_target() -> None:
    texts = {
        "docs/dev/agents.md": "`make check BASE=origin/epic/EP-nn` et `make check-back TIER=full`"
    }
    assert roadmap.missing_commands(texts, {"check"}) == [
        "docs/dev/agents.md: cites `make check-back`, which the Makefile does not define"
    ]


@pytest.mark.parametrize(
    ("text", "target"),
    [
        ("`TIER=full make check-back`", "check-back"),
        ("`cd tools && make -s lint-tools`", "lint-tools"),
        ("`make -C .. mock`", "mock"),
        ("```bash\nmake e2e\n```", "e2e"),
    ],
)
def test_commands_are_found_in_any_code(text: str, target: str) -> None:
    assert roadmap.cited_targets(text) == {target}


def test_options_that_read_two_ways_do_not_backtrack() -> None:
    # Before the fix, this string ran for days: `-C -A` was a directory or two options.
    assert roadmap.cited_targets("`make " + "-C -A " * 40 + "!`") == set()
    assert roadmap.cited_targets("`make -C -A check`") == {"check"}


def test_a_pattern_of_targets_is_not_a_command() -> None:
    assert roadmap.cited_targets("`make check-<famille>`") == set()


def test_the_word_make_in_prose_is_not_a_command() -> None:
    assert roadmap.cited_targets("On make sure que tout passe, sans code.") == set()


def test_the_agents_read_the_tracked_guides_and_agents_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # What the repository's agents cite, make check-roadmap holds on the repository itself (#2157).
    def git(*arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=tmp_path, check=True, capture_output=True)

    for path in (".claude/agents/python-developer.md", "docs/dev/python.md", "docs/README.md"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("`make check`", encoding="utf-8")
    git("init", "--quiet")
    git("add", ".")
    (tmp_path / "docs/dev/python-fastapi-expert.md").write_text("`make nope`", encoding="utf-8")
    monkeypatch.setattr(roadmap, "REPOSITORY", tmp_path)
    assert sorted(roadmap.agent_texts()) == [
        ".claude/agents/python-developer.md",
        "docs/dev/python.md",
    ]


def test_a_wrapped_requirements_field_is_read_whole() -> None:
    text = EPIC.format(status="en cours", scope="entière", cited="x", family="back").replace(
        "- **exigences** : x",
        "- **exigences** : `WF-QUA-0010-A`,\n  `WF-QUA-0020-A`\n- **autre** : champ suivant",
    )
    (story,) = roadmap.parse_epic("EP-09", text).stories
    assert story.requirements == ("WF-QUA-0010-A", "WF-QUA-0020-A")


def test_the_skills_are_read_with_the_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """US-2470 (PLC-14): a skill is read, and a command it cites that the Makefile lacks fails."""
    path = ".claude/skills/pilote/SKILL.md"
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_text("Lis `make slots`, puis `make nope`.", encoding="utf-8")
    for arguments in (["init", "--quiet"], ["add", "."]):
        subprocess.run(["git", *arguments], cwd=tmp_path, check=True, capture_output=True)
    monkeypatch.setattr(roadmap, "REPOSITORY", tmp_path)
    assert ".claude/skills/**/*.md" in roadmap.AGENT_FILES
    texts = roadmap.agent_texts()
    assert list(texts) == [path]
    assert roadmap.missing_commands(texts, {"slots"}) == [
        f"{path}: cites `make nope`, which the Makefile does not define"
    ]


BEGINS = "début — close en EP-10"


def other(
    identifier: str, scope: str, text: str = EPIC, status: str = "à planifier"
) -> roadmap.Epic:
    """Read the sample epic under another identifier, with this « Portée » and no story."""
    read = epic(status=status, scope=scope, cited="aucune", text=text)
    return roadmap.Epic(identifier, read.status, read.rows, (), read.families)


def scopes(*rows: tuple[str, str]) -> list[str]:
    """Return what the « Portée » of one requirement across these epics fail on."""
    return roadmap.scope_problems(tuple(other(identifier, scope) for identifier, scope in rows))


@pytest.mark.story("US-3490")
@pytest.mark.parametrize(
    "rows",
    [
        (("EP-09", "entière"),),
        (("EP-09", BEGINS), ("EP-10", "fin — amorcée en EP-09")),
        (
            ("EP-08", "début — close en EP-10, amorcée aussi en EP-09"),
            ("EP-09", "début — close en EP-10, amorcée aussi en EP-08"),
            ("EP-10", "fin — amorcée en EP-09, EP-08"),
        ),
        # « amorcée aussi en » is only a help: it need not name every other epic that begins.
        (("EP-08", BEGINS), ("EP-09", BEGINS), ("EP-10", "fin — amorcée en EP-08, EP-09")),
    ],
)
def test_the_three_forms_of_a_scope_that_answer_each_other_pass(
    rows: tuple[tuple[str, str], ...],
) -> None:
    assert scopes(*rows) == []


@pytest.mark.story("US-3490")
@pytest.mark.parametrize(
    "scope",
    [
        "début — la recette, en EP-41",
        "fin — amorcée en EP-15, poursuivie en EP-16",
        "entière, en recette",
        "début — close en EP-10 (voir EP-11)",
        "début - close en EP-10",
        "fin — amorcée en EP-09 et EP-08",
    ],
)
def test_a_scope_of_another_form_fails(scope: str) -> None:
    assert scopes(("EP-09", scope)) == [
        f"EP-09 table: WF-QUA-0010-A: « {scope} » is not a form of « Portée »"
    ]


@pytest.mark.story("US-3490")
def test_a_beginning_whose_named_epic_does_not_close_fails() -> None:
    found = scopes(("EP-09", BEGINS), ("EP-11", "fin — amorcée en EP-09"))
    assert found == ["EP-09 table: WF-QUA-0010-A: EP-10 does not close it"]


@pytest.mark.story("US-3490")
@pytest.mark.parametrize(
    ("listed", "begun_by"),
    [
        ("EP-08", "EP-08, EP-09"),  # one is missing
        ("EP-07, EP-08, EP-09", "EP-08, EP-09"),  # one too many
        ("EP-08, EP-08, EP-09", "EP-08, EP-09"),  # one twice
    ],
)
def test_the_list_of_an_end_is_that_of_the_beginnings(listed: str, begun_by: str) -> None:
    scope = f"fin — amorcée en {listed}"
    found = scopes(("EP-08", BEGINS), ("EP-09", BEGINS), ("EP-10", scope))
    assert found == [f"EP-10 table: WF-QUA-0010-A: « {scope} », but begun by {begun_by}"]


@pytest.mark.story("US-3490")
def test_an_end_that_no_epic_begins_fails() -> None:
    scope = "fin — amorcée en EP-09"
    assert scopes(("EP-10", scope)) == [
        f"EP-10 table: WF-QUA-0010-A: « {scope} », but begun by no epic"
    ]


@pytest.mark.story("US-3490")
def test_a_whole_requirement_that_another_epic_begins_fails() -> None:
    found = scopes(("EP-09", "début — close en EP-10"), ("EP-10", "entière"))
    assert found == ["EP-10 table: WF-QUA-0010-A: « entière », but begun by EP-09"]


@pytest.mark.story("US-3490")
def test_an_epic_named_as_beginning_too_without_a_beginning_fails() -> None:
    found = scopes(
        ("EP-09", "début — close en EP-10, amorcée aussi en EP-07"),
        ("EP-10", "fin — amorcée en EP-09"),
    )
    assert found == [
        "EP-09 table: WF-QUA-0010-A: named as beginning too, EP-07 has no « début » for it"
    ]


@pytest.mark.story("US-3490")
def test_the_confrontation_fails_on_a_scope_that_does_not_answer() -> None:
    found = problems(epic(scope="fin — amorcée en EP-08"))
    assert found == ["EP-09 table: WF-QUA-0010-A: « fin — amorcée en EP-08 », but begun by no epic"]


@pytest.mark.story("US-3490")
def test_a_title_that_is_not_the_one_of_the_document_fails() -> None:
    text = EPIC.replace("| Titre | {scope}", "| Ancien titre | {scope}")
    assert problems(epic(text=text)) == [
        "EP-09 table: WF-QUA-0010-A: title « Ancien titre », the document says « Titre »"
    ]


@pytest.mark.story("US-3490")
def test_a_title_is_compared_as_a_verif_sentence_is() -> None:
    block = BLOCK.format(identifier="WF-QUA-0010-A").replace('"Titre"', '"L’état d’un projet"')
    text = EPIC.replace("| Titre | {scope}", "| L'état\u00a0d'un  projet | {scope}")
    findings = roadmap.confront((epic(text=text),), projection.parse(block))
    assert findings.problems == []


def readmes(french: str, english: str) -> dict[str, str]:
    return {"README-fr.md": french, "README.md": english}


@pytest.mark.story("US-3490")
def test_the_number_of_requirements_of_the_readmes_leaves_the_example_out() -> None:
    requirements = document("WF-QUA-0010-A", "WF-QUA-0020-A", projection.EXAMPLE_IDENTIFIER)
    # The number may wrap away from its noun, as a paragraph of a README does.
    right = readmes("ce sont les 2\nexigences", "the 2 requirements")
    assert roadmap.count_problems(right, requirements) == []
    wrong = readmes("ce sont les 3 exigences", "the 212\nrequirements")
    assert roadmap.count_problems(wrong, requirements) == [
        "README-fr.md: states 3 requirements, the document has 2",
        "README.md: states 212 requirements, the document has 2",
    ]


@pytest.mark.story("US-3490")
def test_a_readme_that_states_no_number_of_requirements_fails() -> None:
    found = roadmap.count_problems(
        readmes("les exigences", "the 1 requirements"), document("WF-QUA-0010-A")
    )
    assert found == ["README-fr.md: states no « les 1 exigences »"]


@pytest.mark.story("US-3490")
def test_the_readmes_of_the_roadmap_are_read(tmp_path: Path) -> None:
    for name in roadmap.READMES:
        (tmp_path / name).write_text(name, encoding="utf-8")
    assert roadmap.read_readmes(tmp_path) == {name: name for name in roadmap.READMES}


@pytest.mark.story("US-3490")
def test_the_command_fails_on_a_wrong_number_of_requirements(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(projection, "read", lambda: document("WF-QUA-0010-A"))
    monkeypatch.setattr(roadmap, "read", lambda: (epic(),))
    monkeypatch.setattr(roadmap, "agent_texts", dict)
    monkeypatch.setattr(
        roadmap,
        "read_readmes",
        lambda: readmes("les 5 exigences", "the 1 requirements"),
    )
    assert roadmap.main() == 1
    assert "README-fr.md: states 5 requirements, the document has 1" in capsys.readouterr().err
