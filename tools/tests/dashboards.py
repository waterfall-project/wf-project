# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the supervision share: the production Compose and the dashboards it serves."""

import json
from typing import Any

from wftools import REPOSITORY

COMPOSE = REPOSITORY / "deploy" / "compose"
PRODUCTION = COMPOSE / "compose.prod.yaml"
DASHBOARDS = {
    name: COMPOSE / f"grafana-dashboard-{name}.json"
    for name in ("platform", "storage", "identity", "postgresql", "redis")
}
"""The dashboards the platform delivers, by the name of their file, which Grafana loads from."""


def board(name: str) -> dict[str, Any]:
    """Read a dashboard the platform delivers, by its name."""
    return json.loads(DASHBOARDS[name].read_text(encoding="utf-8"))
