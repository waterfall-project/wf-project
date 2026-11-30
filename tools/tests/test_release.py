# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The publication of a version: images, paths, then the tag of the version (US-2990/L4).

« L'échec de l'un empêche la publication. » (WF-QUA-0050-A). ``images.yml`` publishes the images,
keeps the archive of the reference set, plays the paths of the version on the images published,
then poses the tag of the version (``wftools.release``). The order of its jobs and the condition
of the tag are held on the workflow, by a model of how GitHub runs a job whose needs failed or were
skipped: a job whose ``if`` holds no function of status runs only when every job it needs
succeeded, and ``!cancelled()`` lets it run whatever they ended.
"""

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY, images, release, releasepaths

if TYPE_CHECKING:
    from collections.abc import Mapping

pytestmark = pytest.mark.story("US-2990")

WORKFLOWS = REPOSITORY / ".github" / "workflows"
VERSION = "0.4.0"
DIGESTS = {image.name: f"sha256:{index:064x}" for index, image in enumerate(images.IMAGES, 1)}
OTHER = f"sha256:{'f' * 64}"
LACKING = (1, "ERROR: ghcr.io/waterfall-project/wf-project-frontend:0.4.0: not found")
FORBIDDEN = (1, "ERROR: unexpected status: 403 Forbidden")
CACHED = "~/.local/share/waterfall/reference"
# A function of status in the `if` of a job: without one, GitHub adds success() of its needs.
STATUS = re.compile(r"\b(?:success|failure|always|cancelled)\(\)")
# The words of an expression of the workflow: a string, a call, a parenthesis, an operator, a name.
TOKEN = re.compile(r"\s*('[^']*'|\(\)|[()]|&&|\|\||==|!=|!|[\w.-]+)")


def evaluated(expression: str, values: Mapping[str, str]) -> bool:
    """Evaluate the `if` of a job as GitHub would, the names it reads given their values.

    Bounded to the operators the workflow uses, and refusing any other: `||` over `&&` over `!`,
    `==` and `!=` between a name and a string, parentheses, the calls ``cancelled()`` (false: no
    run of the model is cancelled) and the literal ``true``. A function (``success()``,
    ``contains(...)``, ``failure()``), an operator (``<``, ``>=``) or a character outside these
    fails the test, rather than being read as something else.
    """
    text = expression.strip().removeprefix("${{").removesuffix("}}").strip()
    words: list[str] = []
    while text:
        found = TOKEN.match(text)
        assert found, f"the model evaluates no such expression: {expression!r} at {text!r}"
        words.append(found[1])
        text = text[found.end() :].strip()

    def either() -> bool:
        found = both()
        while words and words[0] == "||":
            words.pop(0)
            found = both() or found
        return found

    def both() -> bool:
        found = single()
        while words and words[0] == "&&":
            words.pop(0)
            found = single() and found
        return found

    def single() -> bool:
        word = words.pop(0)
        if word == "!":
            return not single()
        if word == "(":
            found = either()
            assert words.pop(0) == ")", expression
            return found
        if word == "cancelled":
            assert words.pop(0) == "()", expression
            return False
        if word == "true":
            return True
        assert word in values, f"the model knows no name {word!r}: {expression!r}"
        operator, other = words.pop(0), words.pop(0).strip("'")
        assert operator in {"==", "!="}, f"the model knows no operator {operator!r}: {expression!r}"
        return (values[word] == other) == (operator == "==")

    found = either()
    assert not words, expression
    return found


def workflow() -> dict[Any, Any]:
    return yaml.safe_load((WORKFLOWS / "images.yml").read_text(encoding="utf-8"))


def jobs() -> dict[str, dict[str, Any]]:
    return workflow()["jobs"]


def needs(job: Mapping[str, Any]) -> list[str]:
    given = job.get("needs", [])
    return [given] if isinstance(given, str) else list(given)


def runs(event: str, version: str = "", failing: frozenset[str] = frozenset()) -> dict[str, str]:
    """Play the jobs of the workflow as GitHub would: the result of each, a failure as told.

    The steps are not run: a job is a success unless ``failing`` names it, whatever its ``make``
    would say. What a recipe does is the test of that recipe's.
    """
    results: dict[str, str] = {}
    for name, job in jobs().items():
        condition = str(job.get("if", "true"))
        values = {
            "github.event_name": event,
            # GitHub keeps the outputs of a job that failed, for the steps that ran: a publication
            # that fails after its step `pending` still says its version.
            "needs.publish.outputs.version": (
                version if results.get("publish") in {"success", "failure"} else ""
            ),
            **{f"needs.{need}.result": results[need] for need in needs(job)},
        }
        chosen = evaluated(condition, values)
        if not STATUS.search(condition):
            chosen = chosen and all(results[need] == "success" for need in needs(job))
        results[name] = ("failure" if name in failing else "success") if chosen else "skipped"
    return results


def steps(name: str) -> list[dict[str, Any]]:
    return list(jobs()[name]["steps"])


def runs_of(name: str) -> list[str]:
    return [step["run"] for step in steps(name) if "run" in step]


def uses(name: str, action: str) -> list[dict[str, Any]]:
    return [step for step in steps(name) if step.get("uses", "").startswith(f"{action}@")]


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_publication_orders_the_images_the_paths_then_the_tag_of_the_version() -> None:
    found = jobs()
    assert needs(found["reference"]) == ["publish"]
    assert needs(found["paths"]) == ["publish", "reference"]
    assert "paths" in needs(found["version"])
    assert runs_of("paths")[-1] == "make e2e-release"
    assert runs_of("version") == ["make release-version", "make release-assets"]
    posing = [name for name in found if "make release-version" in runs_of(name)]
    assert posing == ["version"]
    writing = [name for name, job in found.items() if job["permissions"].get("packages") == "write"]
    assert writing == ["publish", "version"]


@pytest.mark.requirement("WF-QUA-0050-A")
def test_a_path_that_fails_stops_the_publication_and_no_tag_is_posed() -> None:
    # « L'échec de l'un empêche la publication. »
    assert not STATUS.search(jobs()["version"]["if"])
    assert jobs()["version"]["if"] == (
        "github.event_name == 'push' && needs.publish.outputs.version != ''"
    )
    failed = runs("push", VERSION, frozenset({"paths"}))
    assert failed["version"] == "skipped"
    for stage in ("publish", "reference"):
        assert runs("push", VERSION, frozenset({stage}))["version"] == "skipped"
    assert runs("push", VERSION)["version"] == "success"


@pytest.mark.requirement("WF-QUA-0050-A")
def test_a_publication_that_fails_after_its_version_was_decided_plays_nothing_after_it() -> None:
    # GitHub keeps the outputs of a failed job: its version is still said, and must not be read.
    failed = runs("push", VERSION, frozenset({"publish"}))
    assert failed["publish"] == "failure"
    for stage in ("reference", "paths", "version"):
        assert failed[stage] == "skipped"


@pytest.mark.parametrize(
    "expression", ["success()", "contains(a, 'b')", "a.b < 'c'", "a.b >= 'c'", "a.b == 'c' ; x"]
)
def test_the_model_refuses_an_expression_it_does_not_evaluate(expression: str) -> None:
    with pytest.raises(AssertionError):
        evaluated(expression, {"a.b": "c"})


@pytest.mark.requirement("WF-QUA-0050-A")
def test_a_version_raised_on_main_plays_the_paths_before_its_tag() -> None:
    played = runs("push", VERSION)
    assert [name for name, result in played.items() if result == "success"] == list(jobs())


@pytest.mark.requirement("WF-QUA-0050-A")
def test_a_merge_that_raises_no_version_plays_no_paths() -> None:
    # Never at each merge into main: an hour of runner each time (decision of the author, #4122).
    played = runs("push")
    later = ("reference", "paths", "floor", "coverage", "measures", "version")
    assert {name: played[name] for name in later} == dict.fromkeys(later, "skipped")
    assert played["publish"] == played["trial"] == "success"


@pytest.mark.requirement("WF-QUA-0050-A")
def test_by_hand_the_same_flow_is_played_on_images_built_here_and_no_tag_is_posed() -> None:
    # The model plays each job as the success it is told to be: it says which jobs are played by
    # hand, not that they pass. The measures do not, on the repository as it stands: it is at 0.3.0
    # (backend/pyproject.toml) and docs/measures/ holds the report of 0.4.0 alone (US-3000).
    played = runs("workflow_dispatch")
    assert played == {
        "publish": "skipped",
        "trial": "skipped",
        "cache": "skipped",
        "reference": "success",
        "paths": "success",
        "floor": "success",
        "coverage": "success",
        "measures": "success",
        "version": "skipped",
    }
    dispatched = [
        step["run"]
        for step in steps("paths")
        if step.get("if") == "github.event_name == 'workflow_dispatch'" and "run" in step
    ]
    # Built, never pushed to ghcr.io: make e2e-release pushes them to a registry of the run.
    assert dispatched == ["make images"]
    published = [step for step in steps("paths") if step.get("if") == "github.event_name == 'push'"]
    assert published[-1]["run"].startswith("grep '^WATERFALL_DIGEST_' .waterfall/digests/")
    # A job that fails by hand stops what follows it, the measures as the others.
    failed = runs("workflow_dispatch", failing=frozenset({"measures"}))
    assert (failed["measures"], failed["version"]) == ("failure", "skipped")


def test_the_version_the_publication_decided_is_what_the_jobs_after_it_read() -> None:
    publish = jobs()["publish"]
    assert publish["outputs"] == {"version": "${{ steps.pending.outputs.version }}"}
    pending = next(step for step in publish["steps"] if step.get("id") == "pending")
    assert pending["run"] == f'cat .waterfall/digests/{images.PENDING} >> "$GITHUB_OUTPUT"'


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_cache_of_the_archive_is_keyed_by_its_name_and_engendered_when_absent() -> None:
    key = "${{ steps.key.outputs.key }}"
    reference = steps("reference")
    assert next(step for step in reference if step.get("id") == "key")["run"] == (
        'make release-reference-key >> "$GITHUB_OUTPUT"'
    )
    (looked,) = uses("reference", "actions/cache/restore")
    (saved,) = uses("reference", "actions/cache/save")
    assert looked["with"] == {"path": CACHED, "key": key, "lookup-only": True}
    assert saved["with"] == {"path": CACHED, "key": key}
    missing = "steps.kept.outputs.cache-hit != 'true'"
    engendered = [
        step.get("run") or step["uses"] for step in reference if step.get("if") == missing
    ]
    assert engendered[1:] == [
        "make service-up",
        "make service-install",
        "make service-reference",
        "make service-reference-backup",
        "make release-reference-held",
        saved["uses"],
    ]
    assert jobs()["reference"]["outputs"] == {"key": key}
    (restored,) = uses("paths", "actions/cache/restore")
    assert restored["with"] == {
        "path": CACHED,
        "key": "${{ needs.reference.outputs.key }}",
        "fail-on-cache-miss": True,
    }


def test_the_folder_cached_is_the_one_the_archive_is_written_in_and_restored_from() -> None:
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert "REFERENCE_ARCHIVES ?= $(HOME)/.local/share/waterfall/reference" in makefile
    assert Path(CACHED).expanduser() == releasepaths.ARCHIVES


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_archive_is_engendered_and_restored_under_the_same_public_secrets_of_the_chain() -> (
    None
):
    # Never a workstation's archive: the secrets of the chain, visible, those of production.yml.
    production = yaml.safe_load((WORKFLOWS / "production.yml").read_text(encoding="utf-8"))
    chain = production["jobs"]["trial"]["env"]
    engendered, played = jobs()["reference"]["env"], jobs()["paths"]["env"]
    assert set(releasepaths.GIVEN) <= set(played)
    assert {name: engendered[name] for name in played} == played
    assert {name: chain[name] for name in played} == played


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_key_of_the_cache_is_the_name_the_back_gives_the_archive() -> None:
    # waterfall.witness.reference_archive.archive_name, field for field.
    back = REPOSITORY / "backend" / "src" / "waterfall" / "witness" / "reference_archive.py"
    written = re.search(r'return f"(reference-[^"]+)"', back.read_text(encoding="utf-8"))
    assert written is not None
    fields = {
        "__version__": "version",
        "SEED": "seed",
        "wanted": "projects",
        "history.marked": "revisions",
        "history.cost_lines": "cost_lines",
    }
    assert re.sub(r"\{([^}]+)\}", lambda name: f"{{{fields[name[1]]}}}", written[1]) == release.NAME
    volumes = release.Volumes.of({})
    assert release.archive_key(VERSION, release.seed(), volumes) == (
        f"reference-{VERSION}-2950-300-180-18000"
    )
    asked = release.Volumes.of({"REFERENCE_PROJECTS": "600", "REFERENCE_COST_LINES": "10"})
    assert release.archive_key(VERSION, "7", asked) == f"reference-{VERSION}-7-600-180-10"


def test_a_volume_that_is_not_a_count_is_refused() -> None:
    with pytest.raises(release.ReleaseError, match="not a count"):
        release.Volumes.of({"REFERENCE_PROJECTS": "300; rm"})


def test_a_seed_that_is_not_written_is_said(tmp_path: Path) -> None:
    source = tmp_path / "draw.py"
    source.write_text("SEED = os.environ['X']\n", encoding="utf-8")
    with pytest.raises(release.ReleaseError, match="no seed"):
        release.seed(source)


def test_the_key_is_printed_for_the_output_of_the_job(capsys: pytest.CaptureFixture[str]) -> None:
    assert release.main(["key"], {"REFERENCE_PROJECTS": "30"}) == 0
    said = capsys.readouterr().out.strip()
    assert said == f"key=reference-{images.version()}-{release.seed()}-30-180-18000"


@pytest.mark.requirement("WF-QUA-0050-A")
def test_an_archive_held_under_another_name_than_the_key_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    key = release.archive_key(images.version(), release.seed(), release.Volumes.of({}))
    (tmp_path / f"{key}.tar").write_bytes(b"")
    assert release.main(["held", "--into", str(tmp_path)], {}) == 1
    error = capsys.readouterr().err
    assert f"does not hold {key}.manifest.json, the key of the cache" in error
    (tmp_path / f"{key}.manifest.json").write_text("{}", encoding="utf-8")
    assert release.main(["held", "--into", str(tmp_path)], {}) == 0
    assert release.main(["held", "--into", str(tmp_path / "absent")], {}) == 1
    assert "it holds nothing" in capsys.readouterr().err


class Registry:
    """A registry that answers each inspection of a tag of the version as told, and records."""

    def __init__(self, held: Mapping[str, tuple[int, str]], *, refusing: bool = False) -> None:
        self.held = dict(held)
        self.refusing = refusing
        self.commands: list[list[str]] = []

    def read(self, command: list[str]) -> tuple[int, str]:
        self.commands.append(command)
        if command[3] == "create":
            if self.refusing:
                return 1, "denied"
            tagged, source = command[5], command[6]
            self.held[tagged] = (0, f"Name: {tagged}\nDigest:    {source.split('@')[1]}\n")
            return 0, ""
        return self.held.get(command[-1], LACKING)

    def posed(self) -> list[list[str]]:
        return [command for command in self.commands if command[3] == "create"]


def tag(name: str) -> str:
    return images.reference(images.image_of(name), VERSION)


def holds(digest: str) -> tuple[int, str]:
    return 0, f"Name: …\nMediaType: application/vnd.oci.image.index.v1+json\nDigest:  {digest}\n"


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_version_is_posed_on_the_digests_the_paths_played() -> None:
    registry = Registry({})
    posed = release.pose(VERSION, DIGESTS, registry.read)
    assert posed == [tag(image.name) for image in images.IMAGES]
    assert registry.posed() == [
        [
            *("docker", "buildx", "imagetools", "create", "--tag", tag(image.name)),
            f"{images.REGISTRY}/{image.package}@{DIGESTS[image.name]}",
        ]
        for image in images.IMAGES
    ]


def test_a_run_taken_up_poses_the_version_on_the_images_that_lack_it_alone() -> None:
    registry = Registry({tag("front"): holds(DIGESTS["front"])})
    assert release.pose(VERSION, DIGESTS, registry.read) == [tag("waterfall"), tag("keycloak")]


@pytest.mark.parametrize(
    ("held", "said"),
    [
        ({"keycloak": holds(OTHER)}, "holds 0.4.0 on other images for keycloak"),
        ({"waterfall": FORBIDDEN}, "did not say what"),
    ],
)
def test_a_version_held_elsewhere_or_unclear_is_posed_on_no_image(
    held: Mapping[str, tuple[int, str]], said: str
) -> None:
    registry = Registry({tag(name): answer for name, answer in held.items()})
    with pytest.raises(release.ReleaseError, match=said):
        release.pose(VERSION, DIGESTS, registry.read)
    assert registry.posed() == []


def test_a_tag_refused_or_read_back_on_another_digest_fails() -> None:
    with pytest.raises(release.ReleaseError, match="could not be posed"):
        release.pose(VERSION, DIGESTS, Registry({}, refusing=True).read)

    class Moved(Registry):
        def read(self, command: list[str]) -> tuple[int, str]:
            code, said = super().read(command)
            if command[3] == "create" and command[5] == tag("keycloak"):
                self.held[command[5]] = holds(OTHER)
            return code, said

    with pytest.raises(release.ReleaseError, match=r"is posed, but on another digest.*keycloak"):
        release.pose(VERSION, DIGESTS, Moved({}).read)


@pytest.mark.parametrize("version", ["0.3.0", "1.0", "0.4.0+main"])
def test_no_version_is_posed_but_one_after_the_renaming(version: str) -> None:
    registry = Registry({})
    with pytest.raises(release.ReleaseError, match="not a version the publication poses"):
        release.pose(version, DIGESTS, registry.read)
    assert registry.commands == []


def written(folder: Path, version: str) -> Path:
    images.write_digests("a" * 40, DIGESTS, folder)
    images.write_pending(version, folder, posed=bool(version))
    return folder


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_tag_poses_what_the_publication_wrote(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    registry = Registry({})
    assert release.main(["pose"], {}, registry.read, written(tmp_path, VERSION)) == 0
    assert [command[5] for command in registry.posed()] == [
        tag(image.name) for image in images.IMAGES
    ]
    assert f"{VERSION} posed on 3 images" in capsys.readouterr().out


def test_no_tag_is_posed_when_the_publication_wrote_no_version(tmp_path: Path) -> None:
    registry = Registry({})
    assert release.main(["pose"], {}, registry.read, written(tmp_path, "")) == 0
    assert registry.commands == []


@pytest.mark.parametrize(
    ("files", "said"),
    [
        ({}, "the images of this run were not published"),
        ({images.PENDING: "0.4.0\n"}, "does not say version="),
        (
            {images.PENDING: "version=0.4.0\n", images.ENVIRONMENT: "WATERFALL_DIGEST_FRONT=x\n"},
            "gives no digest for wf-project-frontend",
        ),
    ],
)
def test_a_publication_not_written_whole_poses_nothing(
    tmp_path: Path, files: Mapping[str, str], said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    registry = Registry({})
    assert release.main(["pose"], {}, registry.read, tmp_path) == 1
    assert said in capsys.readouterr().err
    assert registry.commands == []
