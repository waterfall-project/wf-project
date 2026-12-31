# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The application of the API service.

It serves the operations of the contract and nothing else: no documentation page, no
``openapi.json`` — the contract is written by hand and is the only description of the
interface (WF-ARC-0060). A path with a slash the contract does not write is not redirected.
"""

import weakref
from contextlib import AsyncExitStack, asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI

from waterfall import __version__, schema
from waterfall.api import (
    access_roles,
    activities,
    actual_cost_mapping,
    actual_costs,
    amendments,
    audit,
    avatars,
    backup_schedule,
    backups,
    calendars,
    comparison,
    contributors,
    cost_imports,
    cost_types,
    estimate_indicators,
    estimate_lines,
    exports,
    external_backup_locations,
    history,
    hourly_rates,
    identity_sync_schedule,
    identity_syncs,
    imports,
    index_history,
    indicator_curves,
    lifecycle,
    me,
    merges,
    milestone_tracking,
    nodes,
    org_nodes,
    portfolio_cost_curve,
    portfolio_cost_structure,
    portfolio_performance,
    portfolio_pilot_health,
    portfolio_projects,
    portfolio_risks,
    portfolio_value,
    portfolio_workload,
    progress,
    project_indicators,
    projects,
    rate_update,
    rebases,
    reference,
    reference_settings,
    remaining_indicators,
    remaining_lines,
    resource_roles,
    restores,
    revisions,
    risk_coverage,
    risk_occurrences,
    risk_provisions,
    risk_register,
    risk_reviews,
    risks,
    scheduling,
    skeleton,
    spending,
    startable_tasks,
    subprojects,
    system,
    tasks,
    timelines,
    uploads,
    users,
    work_breakdown,
    workload,
)
from waterfall.api.maintenance import MaintenanceMiddleware
from waterfall.api.middleware import BodyBoundMiddleware, CorrelationMiddleware
from waterfall.api.problems import install_problem_handlers
from waterfall.api.status import StatusSources
from waterfall.core.costs import interface as costs_interface
from waterfall.core.estimate import interface as estimate_interface
from waterfall.core.exchanges import interface as exchanges_interface
from waterfall.core.history import interface as history_interface
from waterfall.core.indicators import interface as indicators_interface
from waterfall.core.planning import interface as planning_interface
from waterfall.core.portfolio import interface as portfolio_interface
from waterfall.core.risks import interface as risks_interface
from waterfall.platform.metrics import Capacities

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable
    from contextlib import AbstractAsyncContextManager

    from waterfall.api.authentication import Services

    # What runs around the serving of an application: its start, then its stop.
    type Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]

# The single prefix of version the contract declares in its ``servers``.
PREFIX = "/api/v1"
# The modules that fill the registries of the others at the import of their interface (#2180):
# imported here whether or not a route reads them yet, so that no revision is copied, closed or
# designated, no reference changed, no import opened and no revision marked, without their part.
EXTENDING = (
    costs_interface,
    estimate_interface,
    exchanges_interface,
    history_interface,
    indicators_interface,
    planning_interface,
    portfolio_interface,
    risks_interface,
)


def create_app(
    services: Services,
    lifespan: Lifespan | None = None,
    capacities: Capacities | None = None,
    sources: StatusSources | None = None,
    *,
    metrics_apart: bool = False,
) -> FastAPI:
    """Build the application on its services: its routes, its correlation, its envelope of errors.

    Nothing is reached before a request needs it: a probe answers without the database or
    Keycloak. ``lifespan`` runs around the serving of the application: the process that opened
    the services closes them by it (``api.main``). Its metrics are its own, in a registry of the
    process; ``capacities`` is the space the deployment declares, none by default (WF-OBS-0010).
    ``sources`` is what the status screen reads besides the database: the operating parameters,
    shipped by default, and Prometheus, none by default (WF-ADM-0130). ``metrics_apart`` says the
    metrics are served on a port of their own, and then not by this application (US-5330).
    """
    schema.declared()
    observed = system.observed(services, capacities or Capacities(), sources or StatusSources())

    @asynccontextmanager
    async def around(application: FastAPI) -> AsyncGenerator[None]:
        # The connections of the observation close first, before the services' lifespan ends.
        async with AsyncExitStack() as stack:
            if lifespan is not None:
                await stack.enter_async_context(lifespan(application))
            stack.callback(observed.close)
            yield

    app = FastAPI(
        title="Waterfall API",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
        lifespan=around,
    )
    # An application served without its lifespan (tests) closes them when it is collected.
    weakref.finalize(app, observed.close)
    # Added first, run last: a refusal in maintenance, or of a body too large, carries the
    # correlation of its request; a body too large is refused before the platform is asked whether
    # it is held, and before any route authenticates its caller (US-4480).
    app.add_middleware(MaintenanceMiddleware, maintenance=services.maintenance)
    app.add_middleware(BodyBoundMiddleware)
    app.add_middleware(CorrelationMiddleware, metrics=observed.requests)
    install_problem_handlers(app)
    app.state.services = services
    app.state.observed = observed
    app.state.metrics_apart = metrics_apart
    app.include_router(system.router, prefix=PREFIX)
    app.include_router(me.router, prefix=PREFIX)
    app.include_router(avatars.router, prefix=PREFIX)
    app.include_router(users.router, prefix=PREFIX)
    app.include_router(identity_syncs.router, prefix=PREFIX)
    app.include_router(identity_sync_schedule.router, prefix=PREFIX)
    app.include_router(access_roles.router, prefix=PREFIX)
    app.include_router(tasks.router, prefix=PREFIX)
    app.include_router(audit.router, prefix=PREFIX)
    app.include_router(backups.router, prefix=PREFIX)
    app.include_router(backup_schedule.router, prefix=PREFIX)
    app.include_router(external_backup_locations.router, prefix=PREFIX)
    app.include_router(restores.router, prefix=PREFIX)
    app.include_router(uploads.router, prefix=PREFIX)
    # The reference (EP-05): a router per story, each registered here from the start.
    for reference_router in (
        reference.router,
        reference_settings.router,
        cost_types.router,
        activities.router,
        hourly_rates.router,
        org_nodes.router,
        resource_roles.router,
        calendars.router,
        actual_cost_mapping.router,
    ):
        app.include_router(reference_router, prefix=PREFIX)
    # The comparison of two revisions (US-1530) before the revisions: its path, ``/comparison``,
    # would else be read as the identifier of a revision by ``getRevision``.
    app.include_router(comparison.router, prefix=PREFIX)
    # The projects and their revisions (EP-04): a router per story, each registered here from the
    # start.
    for project_router in (
        projects.router,
        contributors.router,
        subprojects.router,
        work_breakdown.router,
        revisions.router,
        lifecycle.router,
    ):
        app.include_router(project_router, prefix=PREFIX)
    # The planning, its imports and its exports (EP-06): a router per story, each registered here
    # from the start.
    for planning_router in (
        nodes.router,
        scheduling.router,
        timelines.router,
        progress.router,
        imports.router,
        exports.router,
        history.router,
        skeleton.router,
    ):
        app.include_router(planning_router, prefix=PREFIX)
    # The estimate (EP-07): a router per story, each registered here from the start, the comparison
    # above.
    for estimate_router in (
        estimate_lines.router,
        rate_update.router,
        estimate_indicators.router,
        workload.router,
        spending.router,
    ):
        app.include_router(estimate_router, prefix=PREFIX)
    # The remaining to commit and the actual costs (EP-09): a router per story, each registered here
    # from the start.
    for costs_router in (
        remaining_lines.router,
        startable_tasks.router,
        remaining_indicators.router,
        cost_imports.router,
        actual_costs.router,
    ):
        app.include_router(costs_router, prefix=PREFIX)
    # The indicators (EP-10): a router per story, each registered here from the start.
    for indicators_router in (
        project_indicators.router,
        indicator_curves.router,
        index_history.router,
        milestone_tracking.router,
    ):
        app.include_router(indicators_router, prefix=PREFIX)
    # The amendments and the risks (EP-08): a router per story, each registered here from the start.
    for risks_router in (
        amendments.router,
        merges.router,
        # The update of a differential from the main structure (US-3050/L3).
        rebases.router,
        # The routes named under ``/risks`` (``matrix``, ``coverage``) before ``/risks/{risk_id}``.
        risk_register.router,
        risk_coverage.router,
        risks.router,
        risk_provisions.router,
        risk_reviews.router,
        risk_occurrences.router,
    ):
        app.include_router(risks_router, prefix=PREFIX)
    # The portfolio (EP-11): a router per view, each registered here from the start.
    for portfolio_router in (
        portfolio_projects.router,
        portfolio_value.router,
        portfolio_workload.router,
        portfolio_performance.router,
        portfolio_cost_structure.router,
        portfolio_risks.router,
        portfolio_cost_curve.router,
        portfolio_pilot_health.router,
    ):
        app.include_router(portfolio_router, prefix=PREFIX)
    return app
