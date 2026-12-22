# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the listing of numeric examples and of the fixtures that cite them."""

import json
import re
from typing import TYPE_CHECKING

import pytest

from wftools import examples, projection
from wftools.examples import Example

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.requirement("WF-QUA-0020-A")

BLOCK = """\
```yaml exigence
section: "3.4"
id: "{identifier}"
titre: "Titre"
flexibilite: "F0"
fbs: "FBS-2.1"
pbs: "PBS-2.3"
corps: "Corps."
motif: "Motif."
verification: "{verification}"
```
"""


def requirements(**verifications: str) -> tuple[projection.Requirement, ...]:
    """Read requirements made of these Vérif fields, keyed by identifier."""
    text = "".join(
        BLOCK.format(identifier=identifier.replace("_", "-"), verification=verification)
        for identifier, verification in verifications.items()
    )
    return projection.parse(text)


@pytest.mark.parametrize(
    ("sentence", "numeric"),
    [
        ("Une offre à 40 % et 100 000 de devis contribue pour 40 000.", True),
        ("Un montant de 0,10 additionné dix fois donne exactement 1,00.", True),
        ("Un projet passé à Perdu le 15 mars compte parmi les offres closes.", True),
        ("La règle de WF-ARC-0010-A s'applique, comme au §4.4.1.", False),
        ("La fonction FBS-4.3.2 et le composant PBS-2.3 sont concernés.", False),
        ("Une exigence F0 est couverte par un test.", False),
        ("Deux projets sont comparés.", False),
    ],
)
def test_a_numeric_example_carries_a_number_that_is_no_code(sentence: str, numeric: bool) -> None:
    assert examples.is_numeric(sentence) is numeric


def test_only_the_numeric_sentences_of_product_requirements_are_listed() -> None:
    found = examples.examples(
        requirements(
            WF_PTF_0020_A="Le pipeline est pondéré. Une offre à 40 % pèse 40 000.",
            WF_EXA_0010_A="Un écran liste 10 utilisateurs.",
        )
    )
    assert found == [Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")]


def test_the_key_is_the_requirement_and_the_fingerprint_of_the_text() -> None:
    example = Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")
    assert example.key.startswith("WF-PTF-0020-A#")
    assert example.key != Example("WF-PTF-0020-A", "Une offre à 50 % pèse 50 000.").key


def test_inserting_a_sentence_keeps_the_keys_of_the_others() -> None:
    before = examples.examples(requirements(WF_PTF_0020_A="Une offre à 40 % pèse 40 000."))
    after = examples.examples(
        requirements(WF_PTF_0020_A="Une offre à 10 % pèse 10 000. Une offre à 40 % pèse 40 000.")
    )
    assert before[0].key == after[1].key


def test_the_listing_is_stable_json() -> None:
    found = [Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")]
    document = json.loads(examples.listing(found))
    assert document["examples"] == [
        {"key": found[0].key, "requirement": "WF-PTF-0020-A", "sentence": found[0].sentence}
    ]
    assert examples.listing(found) == examples.listing(list(found))


@pytest.fixture
def fixtures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the tool at an empty fixtures directory inside a sample repository."""
    directory = tmp_path / "fixtures"
    directory.mkdir()
    monkeypatch.setattr(examples, "REPOSITORY", tmp_path)
    monkeypatch.setattr(examples, "FIXTURES", directory)
    monkeypatch.setattr(examples, "LISTING", directory / "examples.json")
    return directory


def test_a_fixture_cites_keys(fixtures: Path) -> None:
    (fixtures / "portfolio.json").write_text('{"examples": ["K#1"], "offers": []}')
    (fixtures / "api.json").write_text('{"projects": []}')
    assert examples.cited(fixtures) == {"fixtures/portfolio.json": ["K#1"]}


def test_an_example_of_the_contract_cites_keys_under_its_extension(fixtures: Path) -> None:
    # An Example Object of OpenAPI admits no `examples` key: it cites under `x-examples`.
    (fixtures / "api").mkdir()
    (fixtures / "api" / "risk.json").write_text(
        '{"summary": "", "x-examples": ["K#2"], "value": {}}', encoding="utf-8"
    )
    assert examples.cited(fixtures) == {"fixtures/api/risk.json": ["K#2"]}


def test_a_fixture_with_malformed_examples_is_refused(fixtures: Path) -> None:
    (fixtures / "bad.json").write_text('{"examples": "K#1"}')
    with pytest.raises(ValueError, match="must be a list of keys"):
        examples.cited(fixtures)


@pytest.mark.usefixtures("fixtures")
def test_a_key_that_is_gone_is_a_problem() -> None:
    found = [Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")]
    examples.LISTING.write_text(examples.listing(found), encoding="utf-8")
    problems = examples.check(found, {"fixtures/portfolio.json": [found[0].key, "WF-PTF-0020-A#0"]})
    expected = "fixtures/portfolio.json: cites WF-PTF-0020-A#0, which is no sentence"
    assert problems == [f"{expected} of the document any more"]


@pytest.mark.usefixtures("fixtures")
def test_an_outdated_listing_is_a_problem() -> None:
    found = [Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")]
    examples.LISTING.write_text("{}\n", encoding="utf-8")
    assert examples.check(found, {}) == ["fixtures/examples.json is outdated: run make fixtures"]


def test_the_listing_of_the_repository_is_up_to_date() -> None:
    assert examples.main([]) == 0


SENTENCE = Example("WF-PTF-0020-A", "Une offre à 40 % pèse 40 000.")
OUT = examples.OutOfHarness(SENTENCE.key, "front: a reason", "EP-07")


def test_the_harness_cites_the_keys_its_tests_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = tmp_path / "backend" / "tests" / "examples"
    harness.mkdir(parents=True)
    monkeypatch.setattr(examples, "REPOSITORY", tmp_path)
    key = SENTENCE.key
    (harness / "test_value.py").write_text(f'example("{key}")\nexample("{key}")\n')
    (harness / "conftest.py").write_text('example("WF-PTF-0050-A#000000000000")\n')
    assert examples.harness_citations(harness) == {key: ["backend/tests/examples/test_value.py"]}


def test_a_key_in_a_comment_a_docstring_or_a_message_is_no_designation_of_an_example(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = tmp_path / "backend" / "tests" / "examples"
    harness.mkdir(parents=True)
    monkeypatch.setattr(examples, "REPOSITORY", tmp_path)
    key = SENTENCE.key
    (harness / "test_value.py").write_text(
        f'"""The example {key}."""\n'
        f"# the sentence of {key}\n"
        f'pytest.raises(ValueError, match="{key}")\n'
        f'message = "{key}"\n'
        f'parametrize("key", ["{key}"])\n'
    )
    assert list(examples.harness_citations(harness)) == [key]
    (harness / "test_value.py").write_text(
        f'"""The example {key}."""\n# the sentence of {key}\nmessage = "{key}"\n'
        f'pytest.raises(ValueError, match="{key}")\n'
    )
    assert examples.harness_citations(harness) == {}


@pytest.mark.parametrize(
    ("source", "designates"),
    [
        ('example(key="{key}")', True),
        ('parametrize(argnames="key", argvalues=["{key}"])', True),
        # The limits the docstring of ``_passed_keys`` says: the example falls without a test.
        ('KEY = "{key}"\nexample(KEY)', False),
        ('parametrize(("key", "rank"), [("{key}", 1)])', False),
    ],
)
def test_a_key_given_by_the_name_of_its_argument_designates_and_a_constant_or_nested_one_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, designates: bool
) -> None:
    harness = tmp_path / "backend" / "tests" / "examples"
    harness.mkdir(parents=True)
    monkeypatch.setattr(examples, "REPOSITORY", tmp_path)
    (harness / "test_value.py").write_text(source.replace("{key}", SENTENCE.key) + "\n")
    assert (SENTENCE.key in examples.harness_citations(harness)) is designates


def test_the_tally_puts_each_example_in_one_class_and_adds_up_to_the_listing() -> None:
    # An example a fixture alone cites has no test: it is not covered, and the sum holds (#6612).
    found = [Example("WF-PTF-0020-A", f"Une offre à {rate} % pèse.") for rate in range(5)]
    tested, out, waiting, uncovered, twice = found
    counted = examples.tally(
        found,
        {tested.key: ["test_value.py"], twice.key: ["test_value.py"]},
        (examples.OutOfHarness(out.key, "front: a reason", "EP-07"),),
        tuple(
            examples.Pending(each.key, "computed in SQL alone", "US-4730/L3")
            for each in (waiting, twice)
        ),
    )
    assert counted == examples.Tally([tested], [out], [waiting, twice], [uncovered])


def test_the_tally_printed_adds_up_to_the_number_of_examples(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert examples.main([]) == 0
    total, *classes = map(int, re.findall(r"\d+", capsys.readouterr().out.splitlines()[0]))
    assert (len(classes), sum(classes)) == (4, total)


def test_an_example_neither_tested_nor_declared_out_of_the_harness_is_a_problem() -> None:
    assert examples.check_tests([SENTENCE], {}, (), ()) == [
        f"{SENTENCE.key}: no test of the harness cites it, nor is it declared out of it"
    ]


def test_an_example_tested_or_declared_out_of_the_harness_is_no_problem() -> None:
    assert examples.check_tests([SENTENCE], {SENTENCE.key: ["test_value.py"]}, (), ()) == []
    assert examples.check_tests([SENTENCE], {}, (OUT,), ()) == []


def test_an_example_both_tested_and_declared_out_of_the_harness_is_a_problem() -> None:
    assert examples.check_tests([SENTENCE], {SENTENCE.key: ["test_value.py"]}, (OUT,), ()) == [
        f"{SENTENCE.key}: cited by test_value.py, and declared out of the harness"
    ]


def test_a_declaration_of_a_sentence_gone_or_made_twice_is_a_problem() -> None:
    gone = examples.OutOfHarness("WF-PTF-0020-A#000000000000", "front: gone", "EP-11")
    assert examples.check_tests([SENTENCE], {}, (OUT, OUT, gone), ()) == [
        f"{SENTENCE.key}: declared out of the harness twice",
        f"{gone.key}: declared out of the harness, but no sentence of the document any more",
    ]


def test_each_example_out_of_the_harness_is_no_calculation_and_names_the_epic_that_proves_it() -> (
    None
):
    # « exploitation, observabilité, front » (US-4730), each with its reason and its EPIC.
    for each in examples.OUT_OF_HARNESS:
        kind, _, reason = each.reason.partition(": ")
        assert kind in {"exploitation", "observability", "front"}, each.key
        assert reason, each.key
        assert re.fullmatch(r"EP-\d{2}", each.epic), each.key


WAITING = examples.Pending(SENTENCE.key, "computed in SQL alone", "US-4730/L3")
FROZEN = frozenset({SENTENCE.key})


def test_an_example_pending_without_a_test_is_no_problem_while_the_frozen_list_holds_it() -> None:
    assert examples.check_tests([SENTENCE], {}, (), (WAITING,), FROZEN) == []


def test_a_pending_example_the_frozen_list_does_not_hold_is_a_problem() -> None:
    assert examples.check_tests([SENTENCE], {}, (), (WAITING,), frozenset()) == [
        (
            f"{SENTENCE.key}: pending, but not in the frozen list (FROZEN_PENDING): an example of "
            "the core receives its test, only a decision of the author adds to that list"
        )
    ]


def test_a_pending_example_that_has_its_test_now_is_a_problem() -> None:
    assert examples.check_tests(
        [SENTENCE], {SENTENCE.key: ["test_value.py"]}, (), (WAITING,), FROZEN
    ) == [f"{SENTENCE.key}: cited by test_value.py: take it out of the pending list"]


def test_a_pending_example_also_out_of_the_harness_is_a_problem() -> None:
    assert examples.check_tests([SENTENCE], {}, (OUT,), (WAITING,), FROZEN) == [
        f"{SENTENCE.key}: pending, and declared out of the harness"
    ]


def test_a_pending_example_gone_from_the_document_or_pending_twice_is_a_problem() -> None:
    gone = examples.Pending("WF-PTF-0020-A#000000000000", "computed in SQL alone", "US-4730/L3")
    frozen = FROZEN | {gone.key}
    assert examples.check_tests([SENTENCE], {}, (), (WAITING, WAITING, gone), frozen) == [
        f"{SENTENCE.key}: pending twice",
        f"{gone.key}: pending, but no sentence of the document any more",
    ]


def test_the_pending_list_is_within_the_frozen_one_and_each_entry_names_the_lot_that_tests_it() -> (
    None
):
    # The list « en attente » of US-4730/L1, less what L2, L3 and L4 tested: the examples EP-45
    # delivered, which US-4730c gives their test, and those of EP-46 and EP-48, which each takes out
    # with the story that delivers it.
    keys = [each.key for each in examples.PENDING]
    assert set(keys) <= examples.FROZEN_PENDING
    assert len(keys) == len(set(keys))
    awaited = {
        "attend EP-46 (US-5240)": "US-5240",
        "attend EP-46 (US-5250)": "US-5250",
        "attend EP-48 (US-5350)": "US-5350",
    }
    for each in examples.PENDING:
        if each.reason.startswith("attend "):
            assert each.lot == awaited[each.reason], each.key
        else:
            assert each.reason.startswith("livré par EP-45 (US-"), each.key
            assert each.lot == "US-4730c", each.key
    assert not set(keys) & {each.key for each in examples.OUT_OF_HARNESS}


def test_the_frozen_list_holds_at_most_the_pending_examples_the_lot_left_and_only_shrinks() -> None:
    # Adding a key to PENDING and to FROZEN_PENDING at once is no way round the freeze: the size
    # of the frozen list is pinned at the value US-4730/L1 reached (33), plus the seven examples
    # of EP-45 added when main was taken back into epic/EP-36 on 2026-12-19 (decision of the
    # author on #4596): 39; less the mark of a forecast date overdue, given its test by US-4820
    # (#6608): 38; less the nine US-4730/L2 gave their test: 29; less the filtered export, whose
    # test came with EP-45 (US-4730b): 28; plus the six examples main brought with EP-45 and the
    # specification 1.0.16, added by decision of the author on 2026-12-22 (#7101): one of US-4950,
    # which US-4730c tests, four of EP-46 and one of EP-48: 34; less the ten
    # US-4730/L3 gave their test, the update, the merge and the occurrence: 24; less the twelve
    # US-4730/L4 gave theirs, the rates, the activity, the capacity, the probability and the
    # severity: 12.
    assert len(examples.FROZEN_PENDING) <= 12
