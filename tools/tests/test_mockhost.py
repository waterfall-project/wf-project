# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""`make mock` serves the fake back on the loopback alone, as the compose of dev does (PLD-10).

[US-5120] The Makefile served Prism on every interface: the fake back, which answers any request
from the examples of the contract, was reachable from the network of the workstation. The harness
of the paths reaches it at 127.0.0.1, and the compose of dev builds its own image of Prism.
"""

import re

import pytest

from wftools import REPOSITORY

pytestmark = pytest.mark.story("US-5120")


def test_make_mock_serves_prism_on_the_loopback_alone() -> None:
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    recipe = re.search(r"^mock:.*\n\t(.*)\n", makefile, re.MULTILINE)
    assert recipe is not None
    host = re.search(r"--host (\S+)", recipe.group(1))
    assert host is not None
    assert host.group(1) == "127.0.0.1"
