# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activities of the demonstration set, and their own hourly rates.

``activities.json``: each activity is created under the identifier the description imposes, then
each of its own rates, over the default ones of the grid (WF-REF-0200, WF-REF-0210), by the
interface of the cost settings; after the categories the rates name. A slice as those of the
witness: nothing written when the platform holds them all. As for the default rates, the years
after ``until`` are not written: a platform does not know the rates of the years to come.
"""

from typing import TYPE_CHECKING

from waterfall.core.cost_settings.interface import (
    ActivityDraft,
    RateKey,
    activities_named,
    create_activity,
    set_hourly_rate,
)
from waterfall.demo.description import ACTIVITIES_FILE, DemoActivities
from waterfall.witness.description import is_loaded

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from waterfall.witness.description import Witness


def load(session: Session, source: Witness, until: int | None = None) -> bool:
    """Write the activities unless the platform holds them; tell whether it wrote."""
    activities = source.read(ACTIVITIES_FILE, DemoActivities).activities
    imposed = {each.activity_id for each in activities}
    if is_loaded(imposed, set(activities_named(session, imposed))):
        return False
    for each in activities:
        draft = ActivityDraft(each.code, each.label)
        create_activity(session, draft, source.act, identifier=each.activity_id)
        for rate in each.own_rates:
            for year, amount in sorted(rate.amounts.items()):
                if until is not None and year > until:
                    continue
                key = RateKey(rate.cost_category_id, year, each.activity_id)
                set_hourly_rate(session, key, amount, None, source.act)
    return bool(activities)
