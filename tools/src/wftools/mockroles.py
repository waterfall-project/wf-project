# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The resource roles of the three hundred projects of the portfolio, beside the witness's (#6168).

The service draws the roles of its reference set apart from those of the witness
(``waterfall.witness.reference_draw``), and loads its drawn projects on them. So does the fake
back: the generated projects of ``getPortfolioProjects`` (``wftools.mockportfolio``) work on two
roles of their own, sized to them, and the witness alone on its three, sized to its twelve projects
(US-4440). Two are enough for the labour a generated project parts (``role_shares``); each copies
what a role of the witness is attached to — its node, its category, so its hourly rate, its
calendar —, and nothing else of it.

``resource_roles_reference.json``, the first example of ``listResourceRoles``, gives the roles of
the witness (``resource_roles``, written by hand, which the loader of the witness reads and the
service answers) and these two, as the installation that holds the three hundred projects lists
them. ``getPortfolioWorkload`` reads its roles and their capacities here, so that the two answers
name the same ones.

Nothing here reads the clock or draws at random, nor a file the same command writes.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast

from wftools import mocktext
from wftools.mockids import universe
from wftools.mockreference import page
from wftools.mockstructure import CENT, JsonObject, JsonValue, draw
from wftools.mockwitness import COMMISSIONING_TECHNICIAN, ENGINEER, calendars, fixture

if TYPE_CHECKING:
    from collections.abc import Sequence

DESIGNER, COMMISSIONER = universe(458), universe(459)
"""The two roles of the generated projects: who studies them, who puts them in service."""

_OWN = (
    (DESIGNER, "REF-R001", "Chargé d'études", 3800, ENGINEER),
    (COMMISSIONER, "REF-R002", "Metteur en service", 2800, COMMISSIONING_TECHNICIAN),
)
"""Each role of the generated projects: its identifier, code, label and headcount, at the size of
the load of the three hundred projects, and the role of the witness whose attachments it takes."""


def monthly_hours(headcount: int, calendar_id: str) -> Decimal:
    """Return the hours a month of a headcount on a calendar, fifty-two weeks a year (WF-REF-0100).

    Rounded once, for the whole headcount, as the service calculates them (US-2410).
    """
    return (headcount * calendars()[calendar_id].weekly * 52 / 12).quantize(CENT)


def roles() -> list[JsonObject]:
    """Return every role of the installation, by label in code points, then identifier (#4507)."""
    witness = cast("list[JsonObject]", fixture("resource_roles")["items"])
    known = {role["resource_role_id"]: role for role in witness}
    own: list[JsonObject] = [
        {
            **known[model],
            "resource_role_id": identifier,
            "code": code,
            "label": label,
            "capacity": {
                "monthly_hours": str(
                    monthly_hours(headcount, cast("str", known[model]["calendar_id"]))
                ),
                "headcount": str(headcount),
            },
        }
        for identifier, code, label, headcount, model in _OWN
    ]
    return sorted(
        [*witness, *own], key=lambda role: (str(role["label"]), str(role["resource_role_id"]))
    )


def role_shares(project_id: JsonValue) -> dict[str, Decimal]:
    """Part the labour of a generated project between its two roles, by a share drawn for it.

    The designer from 55 to 80 %, the commissioner the rest.
    """
    designer = Decimal(draw(f"roles/{project_id}/engineer", 55, 80)) / 100
    return {DESIGNER: designer, COMMISSIONER: 1 - designer}


def examples() -> dict[str, JsonObject]:
    """Return the roles of the installation that holds the three hundred projects, by file name."""
    listed = roles()
    own = [
        f"le {label.lower()} ({mocktext.count(headcount)} personnes)"
        for _, _, label, headcount, _ in _OWN
    ]
    return {
        "resource_roles_reference.json": mocktext.example(
            f"Les {mocktext.count(len(listed))} rôles de ressources de l'installation qui porte "
            f"les trois cents projets du portefeuille, lus avec les désactivés (include_inactive) "
            f"par une session qui peut modifier les paramètres de ressources : ceux du projet "
            f"témoin (resource_roles) et les deux rôles propres aux autres projets, à la mesure "
            f"de leur charge, {mocktext.listed(own)}. Le plan de charge agrégé "
            f"(portfolio_workload) porte ceux qui sont actifs, sous le même identifiant, le même "
            f"libellé et la même capacité ; les autres lectures des rôles, et ce qu'une écriture "
            f"du référentiel en nomme, sont celles des seuls rôles du projet témoin "
            f"(WF-REF-0090, WF-REF-0100, WF-PTF-0060 ; #6168).",
            page(cast("Sequence[JsonValue]", listed), mocktext.PAGE, 0),
        )
    }
