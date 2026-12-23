# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the risks (FBS-4.6) offer to the API, the worker, the other modules and the witness.

One file per subject, each filled by the story that serves it and re-exported here: the names of a
file are imported in a statement of their own, below the comment that names the file, so that two
stories filling two files write two places of this one. Every function the design names (EP-08,
"Modules") — one by operation of the contract — is declared from US-2550/L1 on: it raises
``NotImplementedError`` naming the story that fills it. A name a story adds besides joins the
import of its file, below the comment that names it; a file a later epic adds (EP-11, the risks as
the portfolio reads them) takes a comment and imports of its own. Another module imports them from
here, never from the file.

The risks read the revisions, the planning, the estimate and the risk settings, none of which reads
them: what they must know of the risks goes through their registries, which the risks fill at the
import of this interface, each by the story that fills its part, below the imports — the copy and
the closing of a revision, and the counter of an own estimate (``register_copy``,
``register_closing``, ``register_own_estimate_counted``; US-2570/L1), the designation of
a reference and the coverage of the remaining to commit (``register_designation``,
``register_coverage``; US-2610/L1), the four kinds of entry of the history it undoes
(``register_undoable``; US-2590/L2), the subprojects the provisions designate, which the deletion
of a subproject asks (``register_risk_designations``; US-3060/L4), their own estimates brought up
to date before a marking or a merge (``register_before_marking``; US-3090/L3). The entry points
that open, close, mark or designate a revision — the API, the worker, the loader of the witness —
import this interface from US-2550/L1 on, so that none lacks their part once a story registers it
(#2180).
"""

# ``coverage`` (US-2550/L1; US-2610/L1): the reserve and the coverage of the risks.
# The registries the risks fill (US-2570/L1).
from waterfall.core.estimate.interface import register_coverage
from waterfall.core.history.interface import register_undoable
from waterfall.core.planning.interface import ProvisionOwners, register_provision_owners
from waterfall.core.projects.interface import RiskDesignations, register_risk_designations
from waterfall.core.revisions.interface import (
    register_before_marking,
    register_closing,
    register_copy,
    register_designation,
    register_own_estimate_counted,
)
from waterfall.core.risks.commands import state_named as state_named

# ``covering`` (US-4730/L1): the arithmetic of the coverage, pure, which the examples replay.
from waterfall.core.risks.covering import RiskFigures as RiskFigures
from waterfall.core.risks.covering import coverage_from as coverage_from
from waterfall.core.risks.designations import marked_designations, undesignate
from waterfall.core.risks.following import (
    close_evaluations,
    copy_evaluations,
    follow_own_estimate,
    follow_provision_lines,
    name_provision_owners,
)
from waterfall.core.risks.interface.coverage import (
    kept_coverage as kept_coverage,
)
from waterfall.core.risks.interface.coverage import (
    risk_coverage_of as risk_coverage_of,
)

# ``deletion`` (US-2550/L1; US-2590/L1): a risk deleted.
from waterfall.core.risks.interface.deletion import (
    RiskDeletion as RiskDeletion,
)
from waterfall.core.risks.interface.deletion import (
    delete_risk as delete_risk,
)

# ``matrix`` (US-2550/L1; US-2600/L2): the matrix of the risks of a project.
from waterfall.core.risks.interface.matrix import (
    risk_matrix as risk_matrix,
)

# ``occurrence`` (US-2650/L1): the occurrence of a risk of the witness, under its identifiers.
from waterfall.core.risks.interface.occurrence import (
    OccurrenceLoad as OccurrenceLoad,
)

# ``occurrence`` (US-2550/L1; US-2620/L1, US-2620/L2): the occurrence of a risk.
from waterfall.core.risks.interface.occurrence import (
    OccurrenceReport as OccurrenceReport,
)
from waterfall.core.risks.interface.occurrence import (
    OccurrenceRequest as OccurrenceRequest,
)
from waterfall.core.risks.interface.occurrence import (
    load_occurrence as load_occurrence,
)
from waterfall.core.risks.interface.occurrence import (
    occurred_risk_ids as occurred_risk_ids,
)
from waterfall.core.risks.interface.occurrence import (
    occurrence_report as occurrence_report,
)
from waterfall.core.risks.interface.occurrence import (
    run_occurrence as run_occurrence,
)
from waterfall.core.risks.interface.occurrence import (
    submit_occurrence as submit_occurrence,
)
from waterfall.core.risks.interface.portfolio import (
    not_reviewed_since as not_reviewed_since,
)

# ``portfolio`` (EP-11, US-2680/L3): the risks as the portfolio reads them.
from waterfall.core.risks.interface.portfolio import (
    outcomes_between as outcomes_between,
)
from waterfall.core.risks.interface.portfolio import (
    portfolio_risks as portfolio_risks,
)

# ``provisions`` (US-2550/L1; US-2580/L1): the provision of an identified risk changed.
from waterfall.core.risks.interface.provisions import (
    RiskProvisionChange as RiskProvisionChange,
)
from waterfall.core.risks.interface.provisions import (
    update_risk_provision as update_risk_provision,
)

# ``register`` (US-2550/L1; US-2600/L1): the register of the risks.
from waterfall.core.risks.interface.register import (
    list_risks as list_risks,
)

# ``reviews`` (US-2550/L1; US-2590/L1): the reviews of a risk and the changes of its state.
from waterfall.core.risks.interface.reviews import (
    list_risk_reviews as list_risk_reviews,
)
from waterfall.core.risks.interface.reviews import (
    review_risk as review_risk,
)
from waterfall.core.risks.interface.risks import (
    create_risk as create_risk,
)

# ``risks`` (US-2650/L1): a risk of the witness declared under the identifiers it imposes.
from waterfall.core.risks.interface.risks import (
    load_risk as load_risk,
)
from waterfall.core.risks.interface.risks import (
    read_risk as read_risk,
)
from waterfall.core.risks.interface.risks import (
    risk_counter_kept as risk_counter_kept,
)
from waterfall.core.risks.interface.risks import (
    risks_stamp as risks_stamp,
)
from waterfall.core.risks.interface.risks import (
    update_risk as update_risk,
)

# ``marking`` (US-3090/L3): the own estimates brought up to date before a marking or a merge,
# registered below.
from waterfall.core.risks.marking import update_own_estimates

# ``matrix``: the levels of an axis, as the portfolio writes them.
from waterfall.core.risks.matrixing import (
    levels_of as levels_of,
)

# ``rebasing``, beside the interface (US-3090/L1): the report of the update of an own estimate.
from waterfall.core.risks.rebasing import (
    OwnEstimateRebaseReport as OwnEstimateRebaseReport,
)
from waterfall.core.risks.rebasing import (
    OwnEstimateRecordError as OwnEstimateRecordError,
)
from waterfall.core.risks.rebasing import (
    own_estimate_rebase_report as own_estimate_rebase_report,
)
from waterfall.core.risks.sharing import write_shares
from waterfall.core.risks.stamping import (
    RisksStamp as RisksStamp,
)

# ``stepping``, beside the interface (US-3120): what the occurred risks did to the earned value.
from waterfall.core.risks.stepping import (
    OccurrenceStep as OccurrenceStep,
)
from waterfall.core.risks.stepping import (
    occurrence_steps as occurrence_steps,
)

# ``surveying``, beside the interface (EP-11, US-2680/L3): what ``portfolio`` gives.
from waterfall.core.risks.surveying import (
    PortfolioRisk as PortfolioRisk,
)
from waterfall.core.risks.surveying import (
    PortfolioRisks as PortfolioRisks,
)
from waterfall.core.risks.surveying import (
    ReviewWindow as ReviewWindow,
)
from waterfall.core.risks.surveying import (
    RiskOutcome as RiskOutcome,
)

# ``undoing``, beside the interface (US-2590/L2): the kinds of entry of the history the risks undo.
from waterfall.core.risks.undoing import (
    RISK_KINDS as RISK_KINDS,
)
from waterfall.core.risks.undoing import UNDOABLE
from waterfall.core.risks.views import (
    OMITTED as OMITTED,
)

# ``risks`` (US-2550/L1; US-2570/L1): a risk declared, read and renamed; ``register`` (US-2600/L1):
# what the register asks for and gives.
from waterfall.core.risks.views import (
    Bounds as Bounds,
)
from waterfall.core.risks.views import (
    FirstLine as FirstLine,
)
from waterfall.core.risks.views import (
    MatrixCell as MatrixCell,
)
from waterfall.core.risks.views import (
    MatrixLevel as MatrixLevel,
)
from waterfall.core.risks.views import (
    MatrixPoint as MatrixPoint,
)
from waterfall.core.risks.views import (
    Omitted as Omitted,
)
from waterfall.core.risks.views import (
    ProvisionTask as ProvisionTask,
)
from waterfall.core.risks.views import (
    ProvisionTotals as ProvisionTotals,
)
from waterfall.core.risks.views import (
    RiskColumn as RiskColumn,
)
from waterfall.core.risks.views import (
    RiskCommand as RiskCommand,
)
from waterfall.core.risks.views import (
    RiskEntry as RiskEntry,
)
from waterfall.core.risks.views import (
    RiskFilters as RiskFilters,
)
from waterfall.core.risks.views import (
    RiskIdentityChange as RiskIdentityChange,
)
from waterfall.core.risks.views import (
    RiskList as RiskList,
)
from waterfall.core.risks.views import (
    RiskLoad as RiskLoad,
)
from waterfall.core.risks.views import (
    RiskMatrix as RiskMatrix,
)
from waterfall.core.risks.views import (
    RiskMatrixCell as RiskMatrixCell,
)
from waterfall.core.risks.views import (
    RiskPage as RiskPage,
)
from waterfall.core.risks.views import (
    RiskReviewEntry as RiskReviewEntry,
)
from waterfall.core.risks.views import (
    RiskReviewView as RiskReviewView,
)
from waterfall.core.risks.views import (
    RiskSort as RiskSort,
)
from waterfall.core.risks.views import (
    RiskState as RiskState,
)
from waterfall.core.risks.views import (
    RiskTrend as RiskTrend,
)
from waterfall.core.risks.views import (
    RiskView as RiskView,
)

# The registrations, once, at the import: the copy of the evaluations after the structures and the
# nodes whose copies they name, the interfaces of the revisions and of the planning imported first;
# their deletion at an abandonment before the nodes and the structures they name (``evaluations``);
# the counter and the provision of a risk following its own estimate (US-2570/L1), and the risks
# that own the provision lines a deletion or an import moves (US-2580/L1), the shares of the reserve
# a designation writes and the coverage of the remaining to commit (US-2610/L1).
register_copy(copy_evaluations)
register_closing("evaluations", close_evaluations)
register_own_estimate_counted(follow_own_estimate)
register_provision_owners(ProvisionOwners(name_provision_owners, follow_provision_lines))
register_designation(write_shares)
register_coverage(risk_coverage_of)
# The four kinds of entry of the history the risks undo and redo (US-2590/L2).
for _kind in RISK_KINDS:
    register_undoable(_kind, UNDOABLE)
# The subprojects the provisions designate, cited by a marked revision, set to null in the current
# one by the deletion of a subproject (US-3060/L4, #4208).
register_risk_designations(RiskDesignations(marked_designations, undesignate))
# The own estimates brought up to date before a marking or the merge of an amendment writes, or the
# task refused naming the risks (US-3090/L3).
register_before_marking(update_own_estimates)
