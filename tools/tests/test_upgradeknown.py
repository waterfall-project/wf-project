# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade under load admits the restart of Redis for the version that announces it (US-5110).

An entry of ``tools/upgrade-known.toml`` names the version, 0.4.0: as long as N is older, a passage
whose pod of Redis is rendered anew admits its replacement and the requests signed out, until the
first administrator signs in again, and nothing else; once N is that version, the entry is stale and
the trial fails. Played on the fake cluster of ``test_chartupgrade``.
"""

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

import pytest
from test_chartupgrade import OF_BRANCH, OF_N, Cluster, a_pod, front, upgrade_on

from wftools import REPOSITORY, chartconsole, chartload, charttrial, chartupgrade, upgradeknown
from wftools.chartload import ANSWERED, LED_TO_SIGN_IN, SIGNED_OUT, Tally
from wftools.charttrial import Trial
from wftools.production import Answer, Browser, Platform, ProductionError
from wftools.upgradeknown import Known, KnownError

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping
    from pathlib import Path

pytestmark = pytest.mark.story("US-5110")

REDIS = Known("0.4.0", "redis", "#6682", "la 0.4.0 refait le pod de Redis")
SIGNED = f"{SIGNED_OUT}: https://waterfall.localhost/account, 'Waterfall'"
# The session lost, as the front gives it (#7063): a 307 to the sign-in page, not a 500.
LOST = f"{LED_TO_SIGN_IN}: 307 /login?next=%2Faccount"
LOST_500 = f"{ANSWERED} 500, digest WATERFALL_SESSION_LOST"
LOST_PAGE = (
    f"{SIGNED_OUT}: https://waterfall.localhost/account, 'Erreur', digest WATERFALL_SESSION_LOST"
)
UNREACHABLE = (
    f"{SIGNED_OUT}: https://waterfall.localhost/account, 'Erreur', digest WATERFALL_API_UNREACHABLE"
)
# The account while Redis is being replaced says the cache unavailable: what a passage that makes
# Redis anew sees (#6682).
CACHE = (
    f"{SIGNED_OUT}: https://waterfall.localhost/account, 'Mon compte — Waterfall', "
    "digest WATERFALL_COMPONENT_UNAVAILABLE;cache"
)
CACHE_500 = f"{ANSWERED} 500, digest WATERFALL_COMPONENT_UNAVAILABLE;cache"
ENTRY = 'version = "0.4.0"\ncomponent = "redis"\nissue = "#6682"\nreason = "une phrase"\n'


def a_redis(template: str, **changes: Any) -> dict[str, Any]:
    """Return a pod of Redis of the Deployment, rendered from ``template``."""
    pod = a_pod(f"waterfall-redis-{template}-x", OF_N, "2026-12-21T09:00:00Z", **changes)
    pod["metadata"]["labels"] = {chartload.COMPONENT: "redis", upgradeknown.TEMPLATE: template}
    return pod


@dataclass
class RedisCluster(Cluster):
    """A cluster whose pod of Redis is rendered anew by each passage, when ``rendered_anew``."""

    rendered_anew: bool = True

    def renewed(self) -> list[dict[str, Any]]:
        template = "n" if not self.rendered_anew or self.digests == OF_N else "branch"
        return [a_redis(template)]


@dataclass
class Signed:
    """What the trial did after each passage: the sign-ins again."""

    again: list[str] = field(default_factory=list[str])


@pytest.fixture
def signed(monkeypatch: pytest.MonkeyPatch) -> Signed:
    """Hold each passage under requests some of which were signed out, and record the sign-ins."""
    done = Signed()

    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=[SIGNED, LOST])

    def hold(_trial: Trial, _email: str, _console: object) -> Browser:
        return Browser(unsent)

    def sign_in_again(_browser: Browser, _platform: Platform, email: str) -> None:
        done.again.append(email)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(chartconsole, "check_console_not_served", nothing)
    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(Trial, "sender", nothing)
    monkeypatch.setattr(upgradeknown, "sign_in_again", sign_in_again)
    return done


def unsent(*_: object) -> Answer:
    pytest.fail("no request is sent but by the load")


def nothing(*_: object) -> None:
    return None


def known_upgrade(cluster: Cluster, folder: Path, known: tuple[Known, ...]) -> chartupgrade.Upgrade:
    upgrade = upgrade_on(cluster, folder)
    return chartupgrade.Upgrade(
        upgrade.trial, upgrade.version, upgrade.chart_n, upgrade.images_n, upgrade.images, known
    )


@pytest.mark.requirement("WF-EXP-0030-A")
def test_an_entry_admits_redis_made_anew_and_its_users_signed_out_through_the_three_passages(
    tmp_path: Path, signed: Signed, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = RedisCluster()
    known_upgrade(cluster, tmp_path, (REDIS,)).hold({})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    # Signed in again after each passage: the next one holds a session of its own.
    assert signed.again == [charttrial.ADMIN] * 3
    said = capsys.readouterr().out
    assert said.count("2 requests no longer named the first administrator") == 3
    assert said.count("replaced waterfall-redis-n-x, as tools/upgrade-known.toml admits") == 2
    assert said.count("replaced waterfall-redis-branch-x, as tools/upgrade-known.toml admits") == 1


@pytest.mark.requirement("WF-EXP-0030-A")
def test_without_an_entry_redis_made_anew_fails_the_trial(tmp_path: Path, signed: Signed) -> None:
    with pytest.raises(ProductionError, match=r"2 of 50 requests failed during the passage"):
        known_upgrade(RedisCluster(), tmp_path, ()).hold({})
    assert signed.again == []


@pytest.mark.requirement("WF-EXP-0030-A")
def test_with_an_entry_a_redis_rendered_the_same_admits_no_request_signed_out(
    tmp_path: Path, signed: Signed
) -> None:
    with pytest.raises(ProductionError, match=r"2 of 50 requests failed during the passage"):
        known_upgrade(RedisCluster(rendered_anew=False), tmp_path, (REDIS,)).hold({})
    assert signed.again == []


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize(
    "failure", ["the account answered 502", UNREACHABLE, "connection refused by the door"]
)
def test_an_entry_admits_the_signed_out_alone_not_another_failure(
    tmp_path: Path, signed: Signed, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=[SIGNED, failure])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    with pytest.raises(ProductionError, match=rf"1 of 50 requests failed .*: {re.escape(failure)}"):
        known_upgrade(RedisCluster(), tmp_path, (REDIS,)).hold({})
    assert signed.again == []


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("signed")
def test_an_entry_does_not_spare_postgresql_restarted_by_the_passage(tmp_path: Path) -> None:
    cluster = RedisCluster(restarts_data="upgrade")
    with pytest.raises(ProductionError, match="waterfall-postgres-0 was restarted"):
        known_upgrade(cluster, tmp_path, (REDIS,)).hold({})


def test_the_pods_of_redis_are_those_that_run_with_their_template() -> None:
    listing = {
        "items": [
            a_redis("a"),
            a_redis("b", phase="Pending"),
            a_redis("c", ending=True),
            a_pod("waterfall-postgres-0", OF_N, "2026-12-21T09:00:00Z"),
        ]
    }
    assert upgradeknown.templates(listing) == {"waterfall-redis-a-x": "a"}


@pytest.mark.parametrize(
    ("known", "before", "after", "renewed"),
    [
        ((REDIS,), {"r-1": "a"}, {"r-2": "b"}, {"r-1"}),
        ((REDIS,), {"r-1": "a"}, {"r-1": "a"}, set[str]()),
        ((REDIS,), {"r-1": "a"}, {"r-2": "a"}, set[str]()),
        ((REDIS,), {"r-1": "a"}, {}, set[str]()),
        ((), {"r-1": "a"}, {"r-2": "b"}, set[str]()),
    ],
)
def test_redis_is_renewed_only_rendered_anew_and_with_an_entry(
    known: tuple[Known, ...],
    before: Mapping[str, str],
    after: Mapping[str, str],
    renewed: set[str],
) -> None:
    assert upgradeknown.renewed(known, before, after) == renewed


@pytest.mark.parametrize(
    ("failure", "admitted"),
    [
        (SIGNED, True),
        (LOST, True),
        (LOST_500, False),
        (LOST_PAGE, False),
        (f"{LED_TO_SIGN_IN}: 302 /login", False),
        (UNREACHABLE, False),
        (CACHE, False),
        ("the account answered 502", False),
        ("the account answered 500", False),
        (f"{ANSWERED} 500, digest WATERFALL_API_UNREACHABLE", False),
        ("GET /account did not answer: refused, digest WATERFALL_SESSION_LOST", False),
        (f"{ANSWERED} 502, digest WATERFALL_SESSION_LOST", False),
        (f"{ANSWERED} 503, digest WATERFALL_SESSION_LOST", False),
    ],
)
def test_a_request_signed_out_is_a_page_not_the_account_without_another_error(
    failure: str, admitted: bool
) -> None:
    assert upgradeknown.signed_out(failure) is admitted


@pytest.mark.parametrize(
    ("failure", "admitted"),
    [
        (CACHE, True),
        (CACHE_500, True),
        (f"{ANSWERED} 502, digest WATERFALL_COMPONENT_UNAVAILABLE;cache", False),
        (f"{ANSWERED} 503, digest WATERFALL_COMPONENT_UNAVAILABLE;cache", False),
        (UNREACHABLE, False),
        (LOST_500, False),
    ],
)
def test_the_cache_unavailable_is_a_page_or_a_500_and_no_other_status(
    failure: str, admitted: bool
) -> None:
    assert upgradeknown.restarting(failure) is admitted


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize("cache", [CACHE, CACHE_500])
def test_an_entry_admits_the_cache_unavailable_while_redis_is_replaced_then_its_sessions_lost(
    tmp_path: Path, signed: Signed, monkeypatch: pytest.MonkeyPatch, cache: str
) -> None:
    # The failure of the queue of 2026-12-21 (#7049): the old pod gone, the front says the cache
    # unavailable for a few seconds, then, Redis back, every request finds its session lost and
    # the front redirects it to the sign-in page.
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=[cache, cache, LOST, cache, *[LOST] * 3, SIGNED])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    known_upgrade(RedisCluster(), tmp_path, (REDIS,)).hold({})
    assert signed.again == [charttrial.ADMIN] * 3


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize(
    "failed",
    [
        [LOST, CACHE],
        [CACHE, CACHE],
        [SIGNED, LOST, CACHE_500],
        [CACHE, CACHE, SIGNED],
        [*[CACHE] * 5, LOST, *[SIGNED] * 10],
        [*[CACHE] * 3, *[LOST] * 3],
    ],
    ids=[
        "after the last session lost",
        "never back",
        "after the sign-in page",
        "before the sign-in page alone",
        "longer than Redis was back",
        "as long as Redis was back",
    ],
)
def test_a_cache_unavailable_that_no_session_lost_follows_is_not_admitted(
    tmp_path: Path, signed: Signed, monkeypatch: pytest.MonkeyPatch, failed: list[str]
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=failed)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    with pytest.raises(ProductionError, match=r"of 50 requests failed .*;cache"):
        known_upgrade(RedisCluster(), tmp_path, (REDIS,)).hold({})
    assert signed.again == []


def test_the_requests_redis_made_anew_explains_are_counted_and_removed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    tally = Tally(sent=60, failed=[CACHE, UNREACHABLE, CACHE_500, LOST, SIGNED, LOST, LOST, CACHE])
    kept = upgradeknown.unexplained(tally)
    assert (kept.sent, kept.failed) == (60, [UNREACHABLE, CACHE])
    assert (
        "4 requests no longer named the first administrator, 3 of them on a "
        "session lost, and 2 of 2 that said the cache unavailable before Redis came back were "
        "admitted"
    ) in capsys.readouterr().out


def test_caches_unavailable_as_many_as_the_sessions_lost_are_all_kept(
    capsys: pytest.CaptureFixture[str],
) -> None:
    tally = Tally(sent=60, failed=[CACHE, CACHE_500, LOST, SIGNED, LOST])
    kept = upgradeknown.unexplained(tally)
    assert kept.failed == [CACHE, CACHE_500]
    assert "and 0 of 2 that said the cache" in capsys.readouterr().out


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.story("US-5170")
def test_a_session_lost_answered_500_is_admitted_from_pods_of_n_not_from_the_branch(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The rejection of the queue of 2026-12-22 (#7211): the front of the base, N, lacks the fix of
    # #7063 and answers a session lost 500.
    tally = Tally(sent=60, failed=[LOST_500, LOST, SIGNED, LOST_500])
    assert upgradeknown.unexplained(tally, n_serves=True).failed == []
    assert "pods of N served in this passage" in capsys.readouterr().out
    assert upgradeknown.unexplained(tally).failed == [LOST_500, LOST_500]
    assert upgradeknown.signed_out(LOST_500, n_serves=True)
    assert not upgradeknown.signed_out(LOST_500)
    for other in (
        f"{ANSWERED} 500, digest WATERFALL_API_UNREACHABLE",
        f"{ANSWERED} 502, digest WATERFALL_SESSION_LOST",
    ):
        assert not upgradeknown.signed_out(other, n_serves=True)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.story("US-5170")
def test_the_trial_admits_the_500_of_a_session_lost_while_pods_of_n_serve(
    tmp_path: Path, signed: Signed, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=[LOST_500, LOST_500, SIGNED])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    known_upgrade(RedisCluster(), tmp_path, (REDIS,)).hold({})
    assert signed.again == [charttrial.ADMIN] * 3


@dataclass
class BranchOnly(RedisCluster):
    """A cluster that serves the branch before and after the passage, never N."""

    passed: bool = False

    def renewed(self) -> list[dict[str, Any]]:
        return [a_redis("after" if self.passed else "before")]


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.story("US-5170")
def test_the_500_of_a_session_lost_is_refused_when_only_pods_of_the_branch_serve(
    tmp_path: Path, signed: Signed, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=[LOST_500, SIGNED])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    cluster = BranchOnly(digests=OF_BRANCH)

    def passage() -> None:
        cluster.passed = True

    upgrade = known_upgrade(cluster, tmp_path, (REDIS,))
    with pytest.raises(ProductionError, match=r"1 of 50 requests failed .*WATERFALL_SESSION_LOST"):
        upgrade.under_load(Browser(unsent), passage, "the passage")
    assert signed.again == []


def test_pods_of_n_serve_when_one_runs_the_front_of_n(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    n, branch = front(OF_N), front(OF_BRANCH)
    assert upgrade.n_serves({"a": ("t", branch)}, {"b": ("t", n)})
    assert upgrade.n_serves({"a": ("t", n)})


def test_pods_of_the_branch_alone_or_none_do_not_serve_n(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    assert not upgrade.n_serves({"a": ("t", front(OF_BRANCH))})
    assert not upgrade.n_serves({}, {})
    assert not upgrade.n_serves()


def test_a_pod_of_mixed_images_does_not_serve_n(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    mixed = front(OF_N) | front(OF_BRANCH)
    assert not upgrade.n_serves({"a": ("t", mixed)})


def test_a_pod_of_n_that_is_not_the_front_does_not_serve_n(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    api = chartupgrade.designations({"waterfall": OF_N["waterfall"]})
    assert not upgrade.n_serves({"a": ("t", api)})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.story("US-5170")
def test_the_500_of_a_session_lost_counts_with_the_sessions_lost_against_the_caches(
    capsys: pytest.CaptureFixture[str],
) -> None:
    tally = Tally(sent=60, failed=[CACHE, CACHE, CACHE, LOST_500, LOST_500])
    kept = upgradeknown.unexplained(tally, n_serves=True)
    # 3 caches are not fewer than 2 sessions lost: none is admitted.
    assert kept.failed == [CACHE, CACHE, CACHE]
    said = capsys.readouterr().out
    assert "2 sessions lost answered 500" in said
    assert "and 0 of 3 that said the cache" in said


def test_nothing_is_said_of_pods_of_n_when_no_500_was_admitted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    upgradeknown.unexplained(Tally(sent=60, failed=[LOST, SIGNED]), n_serves=True)
    assert "pods of N served" not in capsys.readouterr().out


def test_the_entry_of_the_repository_names_the_0_4_0_and_redis() -> None:
    (entry,) = upgradeknown.read()
    assert (entry.version, entry.component, entry.issue) == ("0.4.0", "redis", "#6682")
    assert upgradeknown.KNOWN == REPOSITORY / "tools" / "upgrade-known.toml"


def test_a_file_without_entries_admits_nothing(tmp_path: Path) -> None:
    path = tmp_path / "upgrade-known.toml"
    path.write_text("# rien\n", encoding="utf-8")
    assert upgradeknown.read(path) == ()


@pytest.mark.parametrize(
    ("entry", "said"),
    [
        (ENTRY.replace('issue = "#6682"\n', ""), r"lacks \['issue'\]"),
        (f'{ENTRY}until = "0.5.0"\n', r"does not know \['until'\]"),
        (ENTRY.replace('"0.4.0"', '"v0.4.0"'), "the version is X.Y.Z"),
        (ENTRY.replace('"redis"', '"postgres"'), "the component is one of redis"),
        (ENTRY.replace('"#6682"', '"6682"'), "the issue is #n"),
        (ENTRY.replace('"une phrase"', '" "'), "none empty"),
        ("[[known]\n", "cannot be read"),
    ],
)
def test_a_malformed_entry_is_refused_naming_it(tmp_path: Path, entry: str, said: str) -> None:
    path = tmp_path / "upgrade-known.toml"
    path.write_text(f"[[known]]\n{entry}" if "[[" not in entry else entry, encoding="utf-8")
    with pytest.raises(KnownError, match=said):
        upgradeknown.read(path)


@pytest.mark.parametrize("n", ["the base", "b" * 40, "v0.3.0", "v0.3.9"])
def test_an_entry_holds_while_n_is_older_than_the_version_it_names(
    n: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgradeknown.judged((REDIS,), n) == (REDIS,)
    assert "admits the restart of redis until 0.4.0 (#6682)" in capsys.readouterr().out


@pytest.mark.parametrize("n", ["v0.4.0", "v0.4.1", "v1.0.0"])
def test_once_the_version_it_names_is_published_the_entry_is_stale_and_fails(n: str) -> None:
    with pytest.raises(
        KnownError, match=f"stale, N is {n}, published: remove the restart of redis"
    ):
        upgradeknown.judged((REDIS,), n)


SET = "Trial-set-by-the-link"
"""What the first administrator set by the link, in the trial."""
PAGE = '<form action="/auth/realms/waterfall/login-actions/authenticate">'


@dataclass
class Door:
    """The front and Keycloak, played: the sign-in by Keycloak's session, or by its form."""

    form: bool
    asked: list[tuple[str, str, bytes | None]] = field(
        default_factory=list[tuple[str, str, bytes | None]]
    )

    def send(
        self, method: str, url: str, body: bytes | None, _headers: Mapping[str, str]
    ) -> Answer:
        self.asked.append((method, url, body))
        address = "https://waterfall.localhost"
        if url.endswith("/login"):
            target = "/auth/realms/waterfall/protocol/openid-connect/auth"
            return Answer(307, (("Location", f"{address}{target}"),), "")
        if url.endswith("/auth") and self.form:
            return Answer(200, (), PAGE)
        if url.endswith(("/auth", "/authenticate")):
            return Answer(302, (("Location", f"{address}/"),), "")
        if url.endswith("/account"):
            return Answer(200, (), f"<main>{charttrial.ADMIN}</main>")
        return Answer(200, (), "<main>Accueil</main>")


@pytest.mark.parametrize("form", [False, True])
def test_the_first_administrator_signs_in_again_by_keycloak_or_its_form(form: bool) -> None:
    door = Door(form)
    browser = Browser(door.send)
    browser.password = SET
    platform = Platform("waterfall.localhost", 443, 0)
    upgradeknown.sign_in_again(browser, platform, charttrial.ADMIN)
    posted = [body for method, _, body in door.asked if method == "POST"]
    filled = urlencode({"username": charttrial.ADMIN, "password": SET}).encode()
    assert posted == ([filled] if form else [])
    assert door.asked[-1][1] == "https://waterfall.localhost/account"


def test_a_sign_in_again_that_does_not_reach_the_account_fails() -> None:
    def send(_method: str, _url: str, _body: bytes | None, _headers: Mapping[str, str]) -> Answer:
        return Answer(200, (), "<main>Connexion</main>")

    with pytest.raises(ProductionError, match="does not name them"):
        upgradeknown.sign_in_again(
            Browser(send), Platform("waterfall.localhost", 443, 0), charttrial.ADMIN
        )


@pytest.mark.story("US-5170")
def test_a_session_lost_as_chartload_says_it_is_signed_out_for_upgradeknown() -> None:
    # The two ends of the message: what request_once writes, and what signed_out reads.
    platform = Platform("waterfall.localhost", 41443, 0)

    def send(*_: object) -> Answer:
        return Answer(307, (("Location", "/login?next=%2Faccount"),), "")

    failure = chartload.request_once(send, {}, platform, "admin@example.org")
    assert failure is not None
    assert upgradeknown.signed_out(failure)
    assert upgradeknown.lost(failure)
