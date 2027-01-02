# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The task ``portfolio_warm``: write the cache the views of the portfolio read (US-5390, #5164).

The worker, at its start and at each sweep, and the schedule deposit it while no key says the
current day warmed (``waterfall.worker.schedule``): after a start on an empty Redis, after a
restoration, on the next day, and once the key has expired. It computes every entry again, even one
still kept (``RefreshingCache``), then writes the key, which expires ``MARGIN`` before the first of
them: an entry lives ``indicators_cache_ttl`` seconds, ten minutes by default, and is written again
before it expires, in the order of the time before. A warming that did not go to its end, or whose
entries Redis did not take, writes no key, and another is deposited; after one that failed,
``LEAST`` seconds later at the soonest.

The reading is a transaction of its own, frozen and read only (``frozen_reading``): it holds the
locks of a reading, which no request waits for, and a revision abandoned meanwhile does not stop it.
A project written since is computed by the view that reads it: its entry is under another key.
"""

import math
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from redis.exceptions import RedisError

from waterfall.core.portfolio import interface as portfolio_interface
from waterfall.core.projects import interface as projects_interface
from waterfall.platform.cache import RefreshingCache, keep_warmed
from waterfall.platform.database import frozen_reading, utc_now
from waterfall.platform.errors import UnavailableError
from waterfall.platform.installation import COMPONENT_UNAVAILABLE
from waterfall.platform.logs import get_logger
from waterfall.platform.queue import DEPOSIT_TIMEOUT, TaskQueue

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import SecretStr
    from sqlalchemy.orm import Session

    from waterfall.platform.settings import Settings
    from waterfall.platform.tasks import Task

# How long before the first entry the key expires, in seconds: a sweep of the worker, a minute after
# the one before at most, a read of its queue, and as long for a task it runs first.
MARGIN = 120
# The shortest time between two warmings, in seconds: under a validity of LEAST + MARGIN, the
# entries expire before they are written again, rather than the worker do nothing else. It spaces
# too a warming from one that failed (``waterfall.worker.schedule``).
LEAST = 300

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class WarmTask:
    """Warm the views of the portfolio, in the Redis of the platform, for ``ttl`` seconds."""

    redis_url: SecretStr
    ttl: int

    @classmethod
    def of(cls, settings: Settings) -> WarmTask:
        """Write the entries as the API does: in its Redis, for ``indicators_cache_ttl``."""
        return cls(settings.redis_url, settings.indicators_cache_ttl)

    def __call__(self, session: Session, _task: Task) -> Mapping[str, Any]:
        """Write every entry of the day, then the key of the day, and say how many projects."""
        started = time.monotonic()
        at = utc_now()
        queue = TaskQueue.connect(self.redis_url.get_secret_value(), timeout=DEPOSIT_TIMEOUT)
        try:
            with frozen_reading(session) as frozen:
                cache = RefreshingCache(queue.client, self.ttl)
                projects = portfolio_interface.warm_day(frozen, cache, at)
            seconds = time.monotonic() - started
            # Counted from the start, before the first entry is written.
            left = max(self.ttl - MARGIN, LEAST) - math.ceil(seconds)
            if left > 0:
                keep_warmed(queue.client, projects_interface.current_day(at), left)
        except RedisError as error:
            logger.warning("portfolio_warm.cache_unavailable", message=str(error))
            raise UnavailableError(COMPONENT_UNAVAILABLE, {"component": "cache"}) from error
        finally:
            queue.close()
        logger.info("portfolio_warm.done", projects=projects, seconds=round(seconds, 1))
        return {"projects": projects}
