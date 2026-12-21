# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The one reader of the Compose files the tests of the tools share, which knows their merge tags.

A plain ``yaml.safe_load`` refuses ``!reset`` and ``!override``: two readers had been written for
the same two tags (#5025), which could drift. Every test that reads a file of Compose with these
tags reads it here.
"""

from typing import cast

import yaml


class ComposeLoader(yaml.SafeLoader):
    """A safe loader that knows Compose's `!reset` and `!override` tags.

    `!reset` is read as None (compose.keycloak-loaded.yaml), `!override` of a list as the list
    (compose.paths.yaml).
    """


ComposeLoader.add_constructor("!reset", lambda _loader, _node: None)
ComposeLoader.add_constructor(
    "!override",
    lambda loader, node: loader.construct_sequence(cast("yaml.SequenceNode", node), deep=True),
)
