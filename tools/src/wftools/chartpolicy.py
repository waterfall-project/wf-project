# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The client policy of the realm an operator takes out before going back to the 0.4.0 (US-5270).

The realm of the 0.4.1 has a policy and a profile, ``waterfall-contract-client``, that call an
executor of the extension of Keycloak. They live in its database and outlive a rollback to a
version whose image has no such executor: Keycloak then answers 500 to every sign-in (#7815).
``docs/exploitation/mise-a-jour.md`` gives the command that takes them out, which
``wftools.chartupgrade`` plays before its rollback, as the page writes it: read there, never copied
here, its placeholder alone filled in.

A version N whose realm has the policy knows its executor: its rollback takes nothing out.
"""

import json
import re
import shlex
from typing import TYPE_CHECKING, Any

from wftools import REPOSITORY, chart
from wftools.chartversion import UpgradeError
from wftools.production import ProductionError, check_signed_in, sign_in

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from wftools.production import Browser, Platform

PAGE = REPOSITORY / "docs" / "exploitation" / "mise-a-jour.md"
SECTION = "Avant un retour à la 0.4.0, retirer la politique des clients du contrat"
NAME = "waterfall-contract-client"
"""The policy, and its profile, that a version without the executor must not find in its base."""
LISTS = ("policies", "profiles")
LOOP = "\n  for list in "
"""What follows, in the script of the page, the session of ``kcadm`` it opens."""
READ = """
  for list in policies profiles; do
    kcadm get client-policies/$list -r waterfall --compressed
    echo
  done
"""

type Policies = dict[str, list[dict[str, Any]]]


def commands(page: str) -> dict[str, list[str]]:
    """Return the commands of the section of the page, by the program each starts, as typed."""
    found = re.search(rf"^## {re.escape(SECTION)}\n(.*?)^## ", page, re.MULTILINE | re.DOTALL)
    blocks = re.findall(r"^```sh\n(.*?)^```", found[1], re.MULTILINE | re.DOTALL) if found else []
    words = [shlex.split(block.replace("<installation>", chart.RELEASE)) for block in blocks]
    return {typed[0]: typed for typed in words}


def gesture(kubectl: list[str]) -> list[str]:
    """Return the command of the page for the chart, by the ``kubectl`` of the trial."""
    typed = commands(PAGE.read_text(encoding="utf-8")).get("kubectl")
    if typed is None:
        message = f"{PAGE.name} gives no command of kubectl under « {SECTION} »"
        raise UpgradeError(message)
    return [*kubectl, *typed[1:]]


def reading(kubectl: list[str]) -> list[str]:
    """Return the command that reads both lists of the realm, in the session the page opens."""
    *command, script = gesture(kubectl)
    session, loop, _ = script.partition(LOOP)
    if not loop:
        message = f"the command of {PAGE.name} no longer goes through the lists of the realm"
        raise UpgradeError(message)
    return [*command, session + READ]


def policies_of(said: str) -> Policies:
    """Read the policies and the profiles of the realm, one list a line."""
    found: Policies = {}
    for line in said.splitlines():
        if line.startswith("{"):
            found |= json.loads(line)
    if set(LISTS) - found.keys():
        message = f"the client policies of the realm are not read: {said.strip()!r}"
        raise UpgradeError(message)
    return {name: found[name] for name in LISTS}


def has_policy(policies: Mapping[str, list[dict[str, Any]]]) -> bool:
    """Tell whether the realm has the policy or its profile."""
    return any(item["name"] == NAME for name in LISTS for item in policies[name])


def without(policies: Mapping[str, list[dict[str, Any]]]) -> Policies:
    """Return the lists but the policy and its profile: what the command of the page must leave."""
    return {name: [item for item in policies[name] if item["name"] != NAME] for name in LISTS}


def check_applied(policies: Policies, passage: str) -> None:
    """Hold that a passage to the branch left the realm with the policy and its profile."""
    for name in LISTS:
        if NAME not in {item["name"] for item in policies[name]}:
            message = f"after {passage}, {NAME} is not among the client {name} of the realm"
            raise UpgradeError(message)
    print(f"  after {passage}, the realm has {NAME}", flush=True)


def take_out(read: Callable[[], Policies], play: Callable[[], None]) -> None:
    """Play the command of the page, and hold that it takes out the policy, its profile, no more."""
    before = read()
    check_applied(before, "the upgrade")
    play()
    after = read()
    if after != without(before):
        message = f"the command of {PAGE.name} left {after}, not {without(before)}"
        raise UpgradeError(message)
    kept = ", ".join(item["name"] for name in LISTS for item in after[name]) or "nothing else"
    print(
        f"  the command of {PAGE.name} took {NAME} out of the realm, and left {kept}",
        flush=True,
    )


def check_sign_in(browser: Browser, platform: Platform, email: str, passage: str) -> None:
    """Hold that the first administrator opens a session after a passage, in a new browser."""
    try:
        sign_in(browser, platform, email, browser.password)
        check_signed_in(browser, platform, email)
    except ProductionError as error:
        message = f"after {passage}, no session opens: {error}"
        raise UpgradeError(message) from error
    print(f"  after {passage}, the first administrator signs in", flush=True)
