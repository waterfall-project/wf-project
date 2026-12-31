# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the chart on a cluster of kind, and the tools it pins (US-2800).

The cluster is made, the chart installed and the first administrator signed in by ``make
chart-trial`` in the full tier of the chain; these tests hold what the trial and the installation of
Helm, kind and kubectl decide by themselves, without a cluster nor a download.
"""

import ast
import base64
import copy
import hashlib
import io
import re
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from wftools import (
    chart,
    chartauthority,
    chartconsole,
    chartdata,
    chartimages,
    chartk3s,
    chartreplay,
    charttrial,
    kubetools,
    rediscommand,
)
from wftools.chartrun import TrialError
from wftools.charttrial import ADMIN, Tools, Trial, hold_the_rest
from wftools.kubetools import Binary, ToolError
from wftools.production import Answer, Browser, Platform, ProductionError
from wftools.productiondoor import DISGUISED, GRAFANA_HEALTH, GRAFANA_METRICS, HIDDEN

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

pytestmark = [pytest.mark.requirement("WF-ARC-0050-A"), pytest.mark.story("US-2800")]

PLATFORM = Platform("waterfall.localhost", 41443, 0)


def archive(member: str, content: bytes) -> bytes:
    """Return a gzipped tarball holding one file."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as written:
        info = tarfile.TarInfo(member)
        info.size = len(content)
        written.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def test_a_tool_is_taken_from_its_archive_at_the_digest_pinned() -> None:
    payload = archive("linux-amd64/helm", b"the binary")
    binary = Binary(
        "helm",
        "1",
        "https://x/helm.tar.gz",
        hashlib.sha256(payload).hexdigest(),
        "linux-amd64/helm",
    )
    assert kubetools.extracted(binary, payload) == b"the binary"


def test_a_tool_that_is_the_release_itself_is_taken_as_it_is() -> None:
    binary = Binary("kind", "1", "https://x/kind", hashlib.sha256(b"kind").hexdigest())
    assert kubetools.extracted(binary, b"kind") == b"kind"


def test_a_download_of_another_digest_is_refused() -> None:
    binary = Binary("kind", "1", "https://x/kind", "0" * 64)
    with pytest.raises(ToolError, match="not the one pinned"):
        kubetools.extracted(binary, b"another")


def test_each_tool_lives_in_a_folder_of_its_version(tmp_path: Path) -> None:
    assert (
        kubetools.location(kubetools.BINARIES["helm"], tmp_path) == tmp_path / "helm-4.3.2" / "helm"
    )
    assert kubetools.cache({"XDG_CACHE_HOME": str(tmp_path)}) == tmp_path / "waterfall" / "bin"
    assert all(re.fullmatch(r"[0-9a-f]{64}", tool.sha256) for tool in kubetools.BINARIES.values())


def test_every_secret_is_drawn_in_the_form_it_is_asked() -> None:
    drawn = charttrial.drawn_secrets()
    assert set(drawn) == set(chart.SECRET_KEYS)
    # A password written in a URL holds letters and digits alone.
    assert drawn["WATERFALL_REDIS_PASSWORD"].isalnum()
    assert len(base64.b64decode(drawn["WATERFALL_SERVER_ACTIONS_KEY"])) == 32
    assert re.fullmatch(r"[0-9a-f]{64}", drawn["WATERFALL_STORAGE_RPC_SECRET"])
    assert charttrial.drawn_secrets() != drawn


def test_the_cluster_publishes_https_on_the_loopback_alone(tmp_path: Path) -> None:
    configuration = charttrial.cluster_configuration(41443, None)
    (node,) = configuration["nodes"]
    assert node["extraPortMappings"] == [
        {"containerPort": charttrial.NODE_PORT, "hostPort": 41443, "listenAddress": "127.0.0.1"}
    ]
    assert "extraMounts" not in node
    (node,) = charttrial.cluster_configuration(41443, tmp_path / "config.json")["nodes"]
    assert node["extraMounts"] == [
        {"hostPath": str(tmp_path / "config.json"), "containerPath": "/var/lib/kubelet/config.json"}
    ]


def test_the_node_pulls_with_the_credentials_of_docker_only_from_the_mirror(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    mirror = {
        "WATERFALL_MIRROR": "ghcr.io/waterfall-project/mirror/",
        "DOCKER_CONFIG": str(tmp_path),
    }
    assert charttrial.docker_config_of(mirror) == tmp_path / "config.json"
    assert charttrial.docker_config_of({"DOCKER_CONFIG": str(tmp_path)}) is None
    assert charttrial.docker_config_of({**mirror, "DOCKER_CONFIG": str(tmp_path / "none")}) is None


def test_the_front_reaches_the_published_name_at_the_ingress_inside_the_cluster() -> None:
    drawn = charttrial.drawn_secrets()
    digests = {"front": "sha256:" + "1" * 64}
    values = charttrial.chart_values(
        digests, PLATFORM, "10.96.0.7", {"WATERFALL_MIRROR": "m/"}, drawn
    )
    assert values["secrets"] == {"values": drawn}
    assert values["platform"] == {"domain": "waterfall.localhost", "httpsPort": "41443"}
    assert values["images"] == {"digests": digests, "mirror": "m/"}
    assert values["front"]["hostAliases"] == [
        {"ip": "10.96.0.7", "hostnames": ["waterfall.localhost"]}
    ]
    assert values["ingress"] == {"className": "traefik", "tlsSecret": charttrial.CERTIFICATE}
    assert values["transport"] == {"authority": charttrial.AUTHORITY}


@pytest.mark.parametrize(
    ("tool", "method", "what"),
    [
        ("kubectl", "prepare", "create the namespace"),
        ("helm", "install", "install the chart"),
        ("kind", "create", "create the cluster"),
        ("helm", "ingress", "install Traefik"),
        ("kubectl", "provide", "pose the data components of the operator"),
        ("kubectl", "pods", "list the pods of the platform"),
        ("kind", "load", "load the images into the cluster"),
    ],
    ids=["namespace", "helm install", "kind create", "traefik", "operator data", "pods", "load"],
)
def test_a_failed_command_is_named_by_what_it_was_for_not_by_its_words(
    tmp_path: Path, tool: str, method: str, what: str
) -> None:
    arguments: dict[str, tuple[object, ...]] = {
        "install": ({},),
        "create": ("cluster", None),
        "provide": (charttrial.drawn_secrets(), ""),
        "load": ("cluster", "abc"),
    }

    def run(command: list[str]) -> int:
        return 1 if command[0] == tool else 0

    def read(command: list[str]) -> tuple[int, str]:
        return (1, "") if command[0] == tool else (0, "")

    trial = Trial(
        Tools(["kind"], ["kubectl", "--kubeconfig", "k"], ["helm", "--kubeconfig", "k"]),
        run,
        read,
        tmp_path,
        PLATFORM,
    )
    # The last words of a command are its flags and its values: the message says what it was for.
    with pytest.raises(TrialError, match=rf"^{what} failed \(1\)$"):
        getattr(trial, method)(*arguments.get(method, ()))


def test_traefik_is_pulled_by_the_digest_of_its_artifact() -> None:
    assert re.search(r"@sha256:[0-9a-f]{64}$", charttrial.TRAEFIK)


def test_the_trial_holds_that_the_console_and_the_master_realm_are_not_served(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[str, tuple[str, ...]]] = []
    metrics: list[str] = []

    def nothing(*_: object, **__: object) -> None:
        return None

    def link(*_: object) -> str:
        return "link"

    def sender(_: Platform) -> Callable[[Path], object]:
        return lambda _ca: object()

    def browser(sent: object) -> object:
        return sent

    def hidden(_browser: object, platform: Platform, paths: tuple[str, ...]) -> None:
        seen.append((platform.domain, paths))

    def metrics_hidden(_browser: object, platform: Platform) -> None:
        metrics.append(platform.domain)

    for name in (
        "check_liveness",
        "set_password",
        "sign_in",
        "check_signed_in",
    ):
        monkeypatch.setattr(charttrial, name, nothing)
    monkeypatch.setattr(charttrial, "installation_link", link)
    monkeypatch.setattr(charttrial, "sender", sender)
    monkeypatch.setattr(charttrial, "Browser", browser)
    monkeypatch.setattr(charttrial, "check_console_not_served", hidden)
    monkeypatch.setattr(charttrial, "check_metrics_hidden", metrics_hidden)
    trial = Trial(
        Tools(["kind"], ["kubectl"], ["helm"]), lambda _: 0, lambda _: (0, "x"), tmp_path, PLATFORM
    )
    trial.hold("a@b.test")
    assert seen == [("waterfall.localhost", (*HIDDEN, *DISGUISED))]
    assert metrics == ["waterfall.localhost"]


@pytest.mark.story("US-5650")
@pytest.mark.story("US-5700")
def test_the_trial_asks_the_ingress_for_the_metrics_of_grafana_without_a_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked: list[tuple[str, Mapping[str, str]]] = []
    status = [302]
    health = [404]

    def send(_method: str, url: str, _body: object, headers: Mapping[str, str]) -> Answer:
        asked.append((url, headers))
        if url.removeprefix(PLATFORM.address) in GRAFANA_HEALTH:
            return Answer(health[0], (), "")
        return Answer(status[0], (("Location", "/grafana/login"),), "")

    def sender(_: Platform) -> Callable[[Path], object]:
        return lambda _ca: send

    monkeypatch.setattr(charttrial, "sender", sender)
    trial = Trial(
        Tools(["kind"], ["kubectl"], ["helm"]), lambda _: 0, lambda _: (0, "x"), tmp_path, PLATFORM
    )
    trial.hold_grafana_metrics()
    paths = (*GRAFANA_METRICS, *GRAFANA_HEALTH)
    assert [url for url, _ in asked] == [f"{PLATFORM.address}{path}" for path in paths]
    assert not [headers for _, headers in asked if "Cookie" in headers]
    said = capsys.readouterr().out
    assert "send to /grafana/login at the ingress: ok" in said
    assert "/grafana/api/%68ealth answer 404 at the ingress: ok" in said
    health[0] = 200
    with pytest.raises(ProductionError, match="/grafana/api/health answered 200"):
        trial.hold_grafana_metrics()
    status[0] = 200
    with pytest.raises(ProductionError, match="/grafana/metrics answered 200"):
        trial.hold_grafana_metrics()


def _console_browser(answers: dict[str, Answer]) -> Browser:
    def send(_method: str, url: str, _body: object, _headers: object) -> Answer:
        return answers[url]

    return Browser(send)


SOFT = '<meta name="robots" content="noindex"/>'
LOGIN = "/auth/realms/master/protocol/openid-connect/auth"
CONSOLE = "/auth/admin/master/console/"


def _answers(path: str, *steps: tuple[str, Answer]) -> dict[str, Answer]:
    # The steps last: a path of the list another one is redirected to answers as the step says.
    base = PLATFORM.address
    return {
        f"{base}{other}": Answer(404, (), "") for other in (*HIDDEN, *DISGUISED) if other != path
    } | {f"{base}{where}": answer for where, answer in steps}


def _moved(to: str) -> Answer:
    return Answer(308, (("Location", to),), "")


@pytest.mark.parametrize("path", HIDDEN)
@pytest.mark.parametrize(
    "steps",
    [
        [("", Answer(404, (), ""))],
        [("", _moved("{bare}")), ("{bare}", Answer(404, (), ""))],
        [("", _moved("{bare}")), ("{bare}", Answer(200, (), SOFT))],
        [
            ("", _moved("{bare}")),
            ("{bare}", Answer(200, (), '<meta content="noindex" name="robots">')),
        ],
    ],
    ids=["404", "308 then 404", "308 then soft 404", "attributes in any order"],
)
def test_the_console_behind_the_front_is_hidden_once_its_redirection_is_followed(
    path: str, steps: list[tuple[str, Answer]]
) -> None:
    bare = path.rstrip("/")
    filled = [
        (where.replace("{bare}", bare) or path, _fill(answer, bare)) for where, answer in steps
    ]
    answers = _answers(path, *filled)
    chartconsole.check_console_not_served(_console_browser(answers), PLATFORM)


def _fill(answer: Answer, bare: str) -> Answer:
    return Answer(
        answer.status, tuple((k, v.replace("{bare}", bare)) for k, v in answer.headers), answer.body
    )


@pytest.mark.parametrize("path", HIDDEN)
@pytest.mark.parametrize(
    ("steps", "ends"),
    [
        (
            [
                ("", _moved(LOGIN)),
                (LOGIN, Answer(200, (), '<meta name="robots" content="noindex, nofollow">')),
            ],
            f"ends on 200 at {PLATFORM.address}{LOGIN}",
        ),
        (
            [("", _moved(CONSOLE)), (CONSOLE, Answer(200, (), SOFT))],
            f"ends on 200 at {PLATFORM.address}{CONSOLE}",
        ),
        (
            [("", _moved(LOGIN)), (LOGIN, Answer(404, (), ""))],
            f"ends on 404 at {PLATFORM.address}{LOGIN}",
        ),
        ([("", Answer(200, (), "console"))], "ends on 200 at"),
        ([("", Answer(200, (), "<p>noindex</p>"))], "ends on 200 at"),
        (
            [("", Answer(200, (), '<meta name="description" content="noindex">'))],
            "ends on 200 at",
        ),
        ([("", Answer(200, (), '<meta name="robots" content="index, follow">'))], "ends on 200 at"),
        ([("", Answer(401, (), ""))], "ends on 401 at"),
        ([("", Answer(403, (), SOFT))], "ends on 403 at"),
        ([("", Answer(500, (), ""))], "ends on 500 at"),
    ],
    ids=[
        "redirected to the login of master",
        "redirected to the console",
        "redirected elsewhere then 404",
        "200 without noindex",
        "noindex in the text",
        "noindex of another meta",
        "robots that index",
        "401",
        "403 with noindex",
        "500",
    ],
)
def test_the_console_served_or_the_redirection_elsewhere_is_refused(
    path: str, steps: list[tuple[str, Answer]], ends: str
) -> None:
    filled = [(where or path, answer) for where, answer in steps]
    answers = _answers(path, *filled)
    with pytest.raises(ProductionError, match=rf"^{re.escape(path)} {ends}.*it is served$"):
        chartconsole.check_console_not_served(_console_browser(answers), PLATFORM)


@pytest.mark.parametrize("path", HIDDEN)
@pytest.mark.parametrize(
    "ending", [Answer(404, (), ""), Answer(200, (), SOFT)], ids=["404", "soft"]
)
def test_a_redirection_to_another_host_is_refused_whatever_it_ends_on(
    path: str, ending: Answer
) -> None:
    # The same path on another host: only the host tells it from the platform.
    other = f"https://elsewhere.example:41443{path}"
    answers = _answers(path, (path, _moved(other)))
    answers[other] = ending
    with pytest.raises(ProductionError, match=r"at https://elsewhere\.example.*it is served$"):
        chartconsole.check_console_not_served(_console_browser(answers), PLATFORM)


@pytest.mark.parametrize("path", HIDDEN)
def test_a_soft_404_at_the_path_asked_is_accepted_without_any_redirection(path: str) -> None:
    answers = _answers(path, (path, Answer(200, (), SOFT)))
    chartconsole.check_console_not_served(_console_browser(answers), PLATFORM)


LABEL_AT = 2
LEAST_COMMANDS = 20
LEAST_WORDS = 2


def _labelled_calls() -> list[tuple[str, ast.expr | None]]:
    """List every call of `must` and `output` of the trial and its modules, with their label."""
    found: list[tuple[str, ast.expr | None]] = []
    for module in (charttrial, chartk3s, chartauthority):
        tree = ast.parse(Path(module.__file__ or "").read_text(encoding="utf-8"))
        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"must", "output"}
        ]
        found += [
            (
                f"{module.__name__}:{call.lineno}",
                call.args[LABEL_AT] if len(call.args) > LABEL_AT else None,
            )
            for call in sorted(calls, key=lambda each: each.lineno)
        ]
    return found


def test_every_command_of_the_trial_is_named_by_what_it_is_for() -> None:
    calls = _labelled_calls()
    # A guard against the walk finding nothing: the module runs more than twenty such commands.
    assert len(calls) >= LEAST_COMMANDS
    for line, label in calls:
        assert label is not None, f"{line}: the command has no label"
        # A literal, or an f-string whose literal parts are the words of the label.
        if isinstance(label, ast.Constant):
            words = str(label.value).split()
        else:
            assert isinstance(label, ast.JoinedStr), f"{line}: the label is computed"
            words = " ".join(
                str(part.value) for part in label.values if isinstance(part, ast.Constant)
            ).split()
        assert len(words) >= LEAST_WORDS, f"{line}: {words} does not say what it is for"
        assert words[0] not in {"kubectl", "helm", "kind", "openssl", "docker"}, f"line {line}"


@pytest.mark.parametrize(
    ("distribution", "kind"), [("kind", ["kind"]), ("k3s", None)], ids=["kind", "k3s"]
)
def test_the_images_are_loaded_by_the_tool_of_kind_and_by_none_on_k3s(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, distribution: str, kind: list[str] | None
) -> None:
    seen: list[tuple[list[str] | None, str, str, bool]] = []

    def load(
        _: object, tool: list[str] | None, name: str, tag: str, *, former: bool
    ) -> dict[str, str]:
        seen.append((tool, name, tag, former))
        return {"front": "sha256:x"}

    monkeypatch.setattr(chartimages, "load", load)
    trial = Trial(
        Tools(["kind"], ["kubectl"], ["helm"]),
        lambda _: 0,
        lambda _: (0, ""),
        tmp_path,
        PLATFORM,
        distribution=distribution,
    )
    assert trial.load("cluster", "abc") == {"front": "sha256:x"}
    assert trial.load("cluster", "abc", former=True) == {"front": "sha256:x"}
    assert seen == [(kind, "cluster", "abc", False), (kind, "cluster", "abc", True)]


@pytest.mark.story("US-5060")
@pytest.mark.parametrize(
    ("path", "steps"),
    [
        ("//auth/admin/", [("//auth/admin/", _moved("/auth/admin")), ("/auth/admin", SOFT)]),
        (
            "/auth/realms/waterfall/%2e%2e/master/",
            [
                ("/auth/realms/waterfall/%2e%2e/master/", _moved("/auth/realms/master")),
                ("/auth/realms/master", SOFT),
            ],
        ),
        ("/auth/admin%3B/", [("/auth/admin%3B/", _moved("/auth/admin;")), ("/auth/admin;", SOFT)]),
        ("/auth/realms/waterfall/..;/master/", [("/auth/realms/waterfall/..;/master/", 400)]),
        ("/auth/resources/..\\admin/", [("/auth/resources/..\\admin/", 404)]),
        (
            "/auth/realms/waterfall/..;/master/",
            [
                ("/auth/realms/waterfall/..;/master/", _moved("/auth/realms/master")),
                ("/auth/realms/master", SOFT),
            ],
        ),
        (
            "/auth/resources/..;/admin/master/console/",
            [
                ("/auth/resources/..;/admin/master/console/", _moved("/auth/admin/master/console")),
                ("/auth/admin/master/console", SOFT),
            ],
        ),
    ],
    ids=[
        "slashes resolved",
        "dots escaped",
        "escape decoded",
        "refused by keycloak",
        "404",
        "dots with a parameter resolved by the controller",
        "dots with a parameter before the console",
    ],
)
def test_a_disguised_path_answered_by_the_front_or_refused_by_keycloak_is_not_served(
    path: str, steps: list[tuple[str, Answer | int | str]]
) -> None:
    # « l'essai du chart le constate sur la console, le royaume master et leurs variantes » : the
    # front reached by another spelling of the same path, or Keycloak refusing it (400 or 404).
    filled = [(where, step if isinstance(step, Answer) else _ending(step)) for where, step in steps]
    chartconsole.check_console_not_served(_console_browser(_answers(path, *filled)), PLATFORM)


def _ending(step: int | str) -> Answer:
    return Answer(step, (), "") if isinstance(step, int) else Answer(200, (), step)


@pytest.mark.story("US-5060")
@pytest.mark.parametrize("path", DISGUISED)
def test_a_disguised_path_served_or_sent_to_the_console_fails_the_trial(path: str) -> None:
    # Served as it is, or sent on to the console: either is the console served, and named.
    served = _answers(path, (path, Answer(200, (), "console")))
    named = rf"^{re.escape(path)} ends on 200 at "
    with pytest.raises(ProductionError, match=rf"{named}.*it is served$"):
        chartconsole.check_console_not_served(_console_browser(served), PLATFORM)
    # The console as Keycloak serves it: "..;" is resolved, and only its marks tell it.
    console = Answer(200, (("X-Robots-Tag", "none"),), SOFT)
    moved = _answers(path, (path, _moved(CONSOLE)), (CONSOLE, console))
    with pytest.raises(ProductionError, match=rf"{named}.*{CONSOLE}"):
        chartconsole.check_console_not_served(_console_browser(moved), PLATFORM)


@pytest.mark.story("US-5060")
@pytest.mark.parametrize(
    ("path", "plain"),
    [
        ("/auth/realms/waterfall/..;/master/", "/auth/realms/master"),
        ("/auth/realms/waterfall/..;x/master/", "/auth/realms/master"),
        ("/auth/realms/waterfall/.;/x", "/auth/realms/waterfall/x"),
        ("/auth/realms/waterfall/..;", "/auth/realms"),
        ("/auth/realms/master;a/.well-known", "/auth/realms/master;a/.well-known"),
        ("/auth/realms/waterfall/a..;/x", "/auth/realms/waterfall/a..;/x"),
    ],
    ids=["..;", "..;x", ".;", "..; last", "parameter of a name", "dots inside a name"],
)
def test_dots_with_a_parameter_resolve_as_the_controller_resolves_them(
    path: str, plain: str
) -> None:
    # #7000: Traefik 3.7 takes "..;" for "..", as Tomcat does, and routes the path it resolves; a
    # parameter after a name is no dot segment, and stays.
    assert chartconsole.resolved(path) == plain


KEYCLOAK_PAGES = {
    "header of keycloak": Answer(200, (("X-Robots-Tag", "none"),), SOFT),
    "root of keycloak": Answer(
        200, (), '<html class="login-pf" lang="en"><meta name="robots" content="noindex, nofollow">'
    ),
    "root of keycloak in single quotes": Answer(
        200, (), "<html class='login-pf' lang='en'><meta name='robots' content='noindex'>"
    ),
}


@pytest.mark.story("US-5060")
@pytest.mark.parametrize("page", KEYCLOAK_PAGES.values(), ids=KEYCLOAK_PAGES.keys())
@pytest.mark.parametrize(
    ("path", "reached"),
    [
        ("/auth/realms/master", "/auth/realms/master"),
        ("/auth/realms/waterfall/..;/master/", "/auth/realms/master"),
    ],
    ids=["at the path asked", "after the controller resolved it"],
)
def test_a_page_of_keycloak_with_noindex_fails_the_trial_on_the_path_asked(
    path: str, reached: str, page: Answer
) -> None:
    # Keycloak says noindex on its pages too, the sign-in of master included: a 200 that bears its
    # marks is the realm master served, even on the path asked for, as resolved. This path alone is
    # asked, the page it reaches being another path of the list.
    steps = [(path, page)] if path == reached else [(path, _moved(reached)), (reached, page)]
    answers = _answers(path, *steps)
    named = rf"^{re.escape(path)} ends on 200 at "
    with pytest.raises(ProductionError, match=rf"{named}.*it is served$"):
        chartconsole.check_console_not_served(_console_browser(answers), PLATFORM, (path,))


@pytest.mark.story("US-5060")
@pytest.mark.parametrize(
    ("path", "reached"),
    [
        ("/auth/realms/master", "/auth/realms/master"),
        ("/auth/realms/waterfall/..;/master/", "/auth/realms/master"),
    ],
    ids=["at the path asked", "after the controller resolved it"],
)
def test_the_screen_not_found_of_the_front_without_header_nor_mark_is_accepted(
    path: str, reached: str
) -> None:
    # #7013: the front may lose or never carry any `X-Robots-Tag` (an ingress strips it), and bears
    # no class of Keycloak: its noindex screen alone is accepted, at the path resolved.
    screen = Answer(200, (), SOFT)
    steps = [(path, screen)] if path == reached else [(path, _moved(reached)), (reached, screen)]
    browser = _console_browser(_answers(path, *steps))
    chartconsole.check_console_not_served(browser, PLATFORM, (path,))


@pytest.mark.story("US-5060")
def test_a_chart_older_than_us5060_is_held_on_the_console_alone_its_root_leading_to_it() -> None:
    # #7000: the ingress of a chart older than US-5060 sends all of /auth/ to Keycloak, whose root
    # leads to the console; it promised the console alone, which the base of an upgrade is held on.
    console = Answer(200, (("X-Robots-Tag", "none"),), SOFT)
    older = _console_browser(_answers("/auth/", ("/auth/", _moved(CONSOLE)), (CONSOLE, console)))
    chartconsole.check_console_not_served(older, PLATFORM, HIDDEN)
    named = rf"^/auth/ ends on 200 at {re.escape(PLATFORM.address)}{CONSOLE}, "
    with pytest.raises(ProductionError, match=rf"{named}.*it is served$"):
        chartconsole.check_console_not_served(older, PLATFORM)
    assert chartconsole.console_said(HIDDEN) == (
        "the console of Keycloak and its realm master are not served"
    )
    assert chartconsole.console_said(chartconsole.SPELT).endswith(
        f", nor {len(DISGUISED)} spellings of them"
    )


def _replay_trial(tmp_path: Path) -> Trial:
    tools = Tools(["kind"], ["kubectl"], ["helm"])
    return Trial(tools, lambda _: 0, lambda _: (0, ""), tmp_path, PLATFORM)


@pytest.mark.requirement("WF-EXP-0010-A")
@pytest.mark.story("US-5120")
@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"api": {"replicas": 2}}, {"api": {"replicas": 2}, "bootstrap": {"replay": True}}),
        (
            {"bootstrap": {"other": 1}},
            {"bootstrap": {"other": 1, "replay": True}},
        ),
    ],
    ids=["no bootstrap key", "bootstrap key"],
)
def test_the_replay_upgrades_the_chart_with_bootstrap_replay_true_and_keeps_the_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    values: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    # The upgrade of the trial carries `bootstrap.replay` true, as the document gives it, without
    # changing the values the trial goes on with.
    given: list[Any] = []
    trial = _replay_trial(tmp_path)

    def upgrade(_: Trial, upgraded: Mapping[str, Any], *, force_conflicts: bool = False) -> None:
        assert force_conflicts is True
        given.append(upgraded)

    def rolled_out(_: Trial) -> None:
        return None

    monkeypatch.setattr(Trial, "upgrade", upgrade)
    monkeypatch.setattr(Trial, "rolled_out", rolled_out)

    def hold(self: chartreplay.ReplayTrial, address: str) -> str:
        assert address == ADMIN
        self.upgrade()
        return ""

    monkeypatch.setattr(chartreplay.ReplayTrial, "hold", hold)
    original = copy.deepcopy(values)
    trial.hold_replay(values)
    assert len(given) == 1
    assert given[0]["bootstrap"]["replay"] is True
    assert given[0] == expected
    assert values == original


@pytest.mark.requirement("WF-EXP-0010-A")
@pytest.mark.story("US-5120")
def test_only_the_upgrade_of_the_replay_forces_the_conflicts_of_the_server_side_apply(
    tmp_path: Path,
) -> None:
    # On the release applied server-side, Helm 4 refuses to take back `suspend`, held by
    # `kubectl patch`; the upgrade of the replay asks for it, every other upgrade keeps the refusal.
    commands: list[list[str]] = []

    def run(command: list[str]) -> int:
        commands.append(command)
        return 0

    tools = Tools(["kind"], ["kubectl"], ["helm"])
    trial = Trial(tools, run, lambda _: (0, ""), tmp_path, PLATFORM)
    trial.upgrade({})
    trial.upgrade({}, force_conflicts=True)
    assert "--force-conflicts" not in commands[0]
    assert commands[1][-1] == "--force-conflicts"
    assert commands[1][:-1] == commands[0]


def _recorder(seen: list[str], name: str) -> Callable[..., None]:
    def record(*_: object, **__: object) -> None:
        seen.append(name)

    return record


@pytest.mark.requirement("WF-EXP-0010-A")
@pytest.mark.story("US-5120")
def test_the_replay_is_played_after_the_restore_test_and_before_the_removal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    for name in (
        "scale",
        "hold_stateless",
        "hold_restore_test",
        "hold_replay",
        "remove",
        "prepare",
        "provide",
        "install",
        "hold",
        "hold_grafana_metrics",
        "hold_provided",
    ):
        monkeypatch.setattr(Trial, name, _recorder(seen, name))

    def provided(values: Mapping[str, Any]) -> Mapping[str, Any]:
        return values

    def send(*_: object) -> Answer:
        return Answer(200, (), "")

    monkeypatch.setattr(chartdata, "provided_values", provided)
    browser = Browser(send)
    hold_the_rest(_replay_trial(tmp_path), {}, browser, ({}, {}, "t"))
    assert seen.index("hold_restore_test") < seen.index("hold_replay") < seen.index("remove")
    # US-5650: the chart beside the components of an operator is asked for its metrics too.
    assert seen[-3:] == ["hold", "hold_grafana_metrics", "hold_provided"]


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("distribution", charttrial.DISTRIBUTIONS)
def test_the_main_path_of_the_trial_plays_each_of_its_controls(
    monkeypatch: pytest.MonkeyPatch, distribution: str
) -> None:
    # #7531: a control taken out of `main` would leave the trials of kind and k3s green.
    seen: list[str] = []
    for name in (
        "create",
        "prepare",
        "install",
        "hold_grafana_metrics",
        "hold_network",
        "hold_transport",
        "hold_confined_at_start",
        "report",
        "delete",
    ):
        monkeypatch.setattr(Trial, name, _recorder(seen, name))

    def send(*_: object) -> Answer:
        return Answer(200, (), "")

    browser = Browser(send)

    def load(*_: object) -> dict[str, str]:
        seen.append("load")
        return {}

    def ingress(_: Trial) -> str:
        seen.append("ingress")
        return "10.96.0.7"

    def hold(_: Trial, email: str) -> Browser:
        assert email == ADMIN
        seen.append("hold")
        return browser

    def rest(*arguments: object) -> None:
        assert arguments[2] is browser
        seen.append("hold_the_rest")

    def tools(_: Path) -> Tools:
        return Tools(["kind"], ["kubectl"], ["helm"])

    monkeypatch.setattr(Trial, "load", load)
    monkeypatch.setattr(Trial, "ingress", ingress)
    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(charttrial, "tools_of", tools)
    monkeypatch.setattr(charttrial, "make_authority", _recorder(seen, "make_authority"))
    monkeypatch.setattr(rediscommand, "hold_cluster", _recorder(seen, "hold_cluster"))
    monkeypatch.setattr(charttrial, "hold_the_rest", rest)
    given = {"WATERFALL_CHART_DISTRIBUTION": distribution, "WATERFALL_IMAGE_TAG": "t"}
    assert charttrial.main(given) == 0
    assert seen == [
        "make_authority",
        "create",
        "load",
        "ingress",
        "prepare",
        "install",
        "hold",
        "hold_grafana_metrics",
        "hold_network",
        "hold_transport",
        "hold_cluster",
        "hold_confined_at_start",
        *(["hold_the_rest"] if distribution == charttrial.KIND else []),
        "delete",
    ]
