# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the revisions (FBS-4.1) offer to the API, the worker, the other modules and the witness.

One file per subject, each filled by the story that serves it and re-exported here. Every function
the design names (EP-04, "Modules") is declared from US-0910/L1 on, so that no story reopens this
file to fill its own: it raises ``NotImplementedError`` naming the story that fills it, but for the
few the design leaves silent. A name a story adds besides joins the import of its file, below the
comment that names it, in the order Ruff keeps. Another module imports them from here, never from
the file.

The later epics extend the revisions through fifteen ordered registries, without this module
importing theirs: ``register_copy`` the copy of a revision opened from a marked one (EP-06 the
tasks and their links, EP-07 the lines and the rates, EP-08 the structures it adds),
``register_copy_end`` what acts on the copy whole, after them (the redating of the copy, US-4060),
``register_tasks_and_lines`` the questions the designation asks, the tasks (EP-06) and the lines
(EP-07), of several revisions at once (US-5400),
``register_marking`` what a module keeps of a revision being marked (EP-07, the images and the
rates), ``register_indicators`` the indicators kept at the marking (EP-10),
``register_designation`` what follows the designation of a reference (EP-07, the budgeted amounts),
``register_merge`` the part of the planning and of the estimate in the merge of an amendment
(EP-08), and ``register_merge_end`` what is judged once all the parts are given (US-2560/L1),
``register_rebase`` and ``register_rebase_end`` the same for the update of a differential from the
main structure (US-3050/L3),
``register_rate_update`` whether the proposal of the rates of a revision presents a category
(EP-07), ``register_closing`` what a module does before a revision is marked or abandoned,
under its stage (EP-06), and, for the own estimate of a risk prepared as a differential (EP-30,
US-3070/L1), ``register_compose`` and ``register_prune`` its recomposition and its pruning, under
their stages, and ``register_before_marking`` what a module does before a marking or the merge of
an amendment writes. Each registers its own by a call in the ``__init__`` of its module's
interface (``waterfall.core.<module>.interface``), at its import: that interface imports this one
first, so its copy comes after the structures', which this module registers itself, and after the
copies of the modules it imports, whose rows its rows name. A registry holds nothing for a module
its process never imported: the entry points that open or mark a revision — the API, the worker,
the loader of the witness — import the interface of each such module, by what they serve or
explicitly.
``RevisionCopy`` is what a copy receives.
"""

# ``commands`` (US-2550/L4): the conditions a structure that is not a differential to abandon, or
# not the main one, lacks.
from waterfall.core.revisions.commands import (
    MAIN_STRUCTURE,
    OWN_ESTIMATE_UP_TO_DATE,
    OWN_ESTIMATE_WHOLE,
    UNMERGED_AMENDMENT_EXISTS,
)

# ``activity`` (US-4180/L1): the activity a revision keeps, and the current one seized for a change.
from waterfall.core.revisions.interface.activity import (
    KeptActivity,
    keep_activity,
    keep_project_activity,
    kept_activity,
    named_activity,
    seize_current_revision,
)

# ``base_sharing`` (US-4880/L2): the base of a state, shared by its branches, and its release.
from waterfall.core.revisions.interface.base_sharing import (
    BaseNamers,
    BaseState,
    SharedBase,
    SplitBase,
    base_left,
    base_namers,
    bases_to_split,
    release_base,
    shared_base,
    split_base,
)

# ``bases`` (US-3050/L2, US-4880/L1, US-4890/L1): the base of a branch, of a branch whole, the
# branches of a base; the bases left out of a count, of a reading.
from waterfall.core.revisions.interface.bases import (
    base_branches,
    branch_base,
    branch_bases,
    differential_up_to_date,
    holds_its_lineages,
    in_no_base,
    not_a_base,
    read_against_base,
    whole_base,
)

# ``closing`` (US-1380/L1): what the later modules do before a revision is marked or abandoned.
from waterfall.core.revisions.interface.closing import (
    CLOSING_STAGES,
    ClosingKind,
    ClosingStage,
    RevisionClosing,
    closers,
    register_closing,
)

# ``composing`` (US-3070/L5): the recomposition of an own estimate pruned, judged and opened.
from waterfall.core.revisions.interface.composing import (
    open_recomposition,
    recomposition_judged,
    structure_counter_kept,
)

# ``courses`` (US-4250/L1): the course of the differentials through the history.
from waterfall.core.revisions.interface.courses import (
    DifferentialCourse,
    DifferentialOutcome,
    differential_courses,
)

# ``inventory`` (US-2930/L1): the marked revisions a backup counts and samples; the current
# revisions, whose largest the business metrics measure (US-4420/L1).
from waterfall.core.revisions.interface.inventory import (
    count_marked_revisions,
    current_revisions,
    sampled_marked_revisions,
)

# ``marking`` (US-0970; what EP-07 keeps, US-1490/L1, US-1500/L2; the indicators, EP-10).
from waterfall.core.revisions.interface.marking import (
    KEPT,
    MarkingRequest,
    RevisionMarking,
    compute_indicators,
    designated_at_marking,
    keep_project_ratios,
    load_marking,
    mark_revision,
    reference_at_marking,
    register_indicators,
    register_marking,
    run_marking,
    submit_marking,
)

# ``merge_applying`` (US-2560/L2): the merge applied, as a task of the worker, and for the witness.
from waterfall.core.revisions.interface.merge_applying import (
    MergeRequest,
    load_merge_at,
    refuse_by_parts,
    refuse_by_report,
    run_merge,
    submit_merge,
)

# ``merging`` (US-2550/L1; US-2560): the parts of the modules in the merge of an amendment.
from waterfall.core.revisions.interface.merging import (
    AMENDMENT_MERGE,
    MERGE_MODES,
    OCCURRENCE_MERGE,
    MergeMode,
    MergePart,
    MergePartError,
    MergeReport,
    StructureMerging,
    merge_parts,
    merge_report,
    register_merge,
    register_merge_end,
)

# ``own_estimate_birth`` (US-3070/L3): the own estimate of a risk born whole, with its base.
from waterfall.core.revisions.interface.own_estimate_birth import (
    OwnEstimateKept,
    create_own_estimate,
)

# ``own_estimates`` (US-3070/L1): the states of an own estimate, what it abandons, the registries of
# its recomposition and of its pruning, and the one called before a marking or a merge; what a
# change of the reference leaves to its update, and puts out of date (US-3090/L4).
from waterfall.core.revisions.interface.own_estimates import (
    COMPOSE_STAGES,
    PRUNE_STAGES,
    Abandonment,
    BeforeMarking,
    ComposeStage,
    OwnEstimateComposing,
    OwnEstimatePruning,
    OwnEstimateState,
    PruneStage,
    abandonments_of,
    before_marking,
    compose_parts,
    left_to_update_in,
    locking_order,
    own_estimate_lacks,
    own_estimate_missing,
    own_estimate_state,
    own_estimate_state_of,
    own_estimate_states,
    prune_parts,
    pruned_against,
    put_out_of_date,
    record_abandonments,
    register_before_marking,
    register_compose,
    register_prune,
)

# ``portfolio`` (US-2670/L1; US-2670/L3): the revisions of several projects the portfolio retains.
from waterfall.core.revisions.interface.portfolio import (
    RetainedRevisions,
    last_marked_at_instant,
    marked_revisions_of,
)

# ``pruning`` (US-3070/L4): the own estimates of a revision pruned at its marking.
from waterfall.core.revisions.interface.pruning import (
    prune_consumed_own_estimate,
    prune_own_estimates,
)

# ``rates`` (US-1500/L1): the update of the rates of a revision, as the revision frames it.
from waterfall.core.revisions.interface.rates import (
    RatesToUpdate,
    RevisionRating,
    rate_update_available,
    register_rate_update,
    revision_rating,
    update_rates,
)

# ``rebasing`` (US-3050/L3): the parts of the modules in the update of a differential.
from waterfall.core.revisions.interface.rebasing import (
    RebasePart,
    RebaseReport,
    StructureRebasing,
    is_own_estimate,
    rebase_parts,
    rebase_report,
    rebased_structure,
    rebasing_of,
    register_rebase,
    register_rebase_end,
)

# ``reference`` (US-0980/L2; what follows a designation, US-1490/L1): the reference revision.
from waterfall.core.revisions.interface.reference import (
    ReferenceDesignated,
    ReferenceToDesignate,
    RevisionPart,
    designate_reference,
    main_structure_has_task,
    reference_correctable,
    reference_history,
    references_in_force,
    register_designation,
    register_main_task_question,
    register_tasks_and_lines,
    revision_has_tasks_and_lines,
    revisions_with_main_task,
    revisions_with_tasks_and_lines,
)

# ``revisions`` (US-0960; the partitions, US-0910/L1): the revisions of a project.
from waterfall.core.revisions.interface.revisions import (
    CopyImposed,
    RevisionAsked,
    RevisionCopy,
    RevisionDescribed,
    RevisionFilters,
    RevisionList,
    RevisionPage,
    RevisionRead,
    RevisionStatus,
    RevisionToAbandon,
    RevisionView,
    abandon_revision,
    create_project_partitions,
    create_revision,
    current_revision,
    inflation_rate_kept,
    last_marked_revision,
    last_marked_revisions,
    list_revisions,
    load_revision,
    marked_revisions,
    marked_revisions_at,
    open_revision_by_task,
    read_revision,
    read_revision_for,
    reference_year_of,
    register_copy,
    register_copy_end,
    request_revision,
    revision_draft,
    revision_marked_at,
    revision_project,
    revision_version_names,
    revisions_present,
    run_opening,
    update_revision_description,
)

# ``shared`` (US-1500/L2): the current revision held before its project is locked; a provision line
# written, which keeps the own estimates up to date (US-3070/L1).
from waterfall.core.revisions.interface.shared import (
    MAIN,
    NEVER_BORNE,
    hold_current_revision,
    provision_written,
)

# ``structures`` (US-0960; the facts the planning reads, US-1380/L2; written, US-1390/L2).
from waterfall.core.revisions.interface.structures import (
    CurrentStructure,
    DifferentialName,
    OpenedDifferential,
    OwnEstimateCounted,
    StructureFacts,
    StructureView,
    abandon_structure,
    aimed_structure,
    consume_own_estimate,
    copy_consumed_estimate,
    create_differential,
    current_structures,
    delete_own_estimate,
    list_cost_structures,
    main_structures_of,
    read_cost_structure,
    register_own_estimate_counted,
    rename_own_estimate,
    rename_own_estimates,
    revision_structures,
    structure_commands,
    structure_counted,
    structure_counters,
    structure_facts,
    structure_in_revision,
    structure_phase_conditions,
    structure_rescheduled,
    write_structure,
)

# ``tables`` (US-4800): the status of the current revision, whose definition the tables hold.
from waterfall.core.revisions.tables import DRAFT

__all__ = [
    "AMENDMENT_MERGE",
    "CLOSING_STAGES",
    "COMPOSE_STAGES",
    "DRAFT",
    "KEPT",
    "MAIN",
    "MAIN_STRUCTURE",
    "MERGE_MODES",
    "NEVER_BORNE",
    "OCCURRENCE_MERGE",
    "OWN_ESTIMATE_UP_TO_DATE",
    "OWN_ESTIMATE_WHOLE",
    "PRUNE_STAGES",
    "UNMERGED_AMENDMENT_EXISTS",
    "Abandonment",
    "BaseNamers",
    "BaseState",
    "BeforeMarking",
    "ClosingKind",
    "ClosingStage",
    "ComposeStage",
    "CopyImposed",
    "CurrentStructure",
    "DifferentialCourse",
    "DifferentialName",
    "DifferentialOutcome",
    "KeptActivity",
    "MarkingRequest",
    "MergeMode",
    "MergePart",
    "MergePartError",
    "MergeReport",
    "MergeRequest",
    "OpenedDifferential",
    "OwnEstimateComposing",
    "OwnEstimateCounted",
    "OwnEstimateKept",
    "OwnEstimatePruning",
    "OwnEstimateState",
    "PruneStage",
    "RatesToUpdate",
    "RebasePart",
    "RebaseReport",
    "ReferenceDesignated",
    "ReferenceToDesignate",
    "RetainedRevisions",
    "RevisionAsked",
    "RevisionClosing",
    "RevisionCopy",
    "RevisionDescribed",
    "RevisionFilters",
    "RevisionList",
    "RevisionMarking",
    "RevisionPage",
    "RevisionPart",
    "RevisionRating",
    "RevisionRead",
    "RevisionStatus",
    "RevisionToAbandon",
    "RevisionView",
    "SharedBase",
    "SplitBase",
    "StructureFacts",
    "StructureMerging",
    "StructureRebasing",
    "StructureView",
    "abandon_revision",
    "abandon_structure",
    "abandonments_of",
    "aimed_structure",
    "base_branches",
    "base_left",
    "base_namers",
    "bases_to_split",
    "before_marking",
    "branch_base",
    "branch_bases",
    "closers",
    "compose_parts",
    "compute_indicators",
    "consume_own_estimate",
    "copy_consumed_estimate",
    "count_marked_revisions",
    "create_differential",
    "create_own_estimate",
    "create_project_partitions",
    "create_revision",
    "current_revision",
    "current_revisions",
    "current_structures",
    "delete_own_estimate",
    "designate_reference",
    "designated_at_marking",
    "differential_courses",
    "differential_up_to_date",
    "hold_current_revision",
    "holds_its_lineages",
    "in_no_base",
    "inflation_rate_kept",
    "is_own_estimate",
    "keep_activity",
    "keep_project_activity",
    "keep_project_ratios",
    "kept_activity",
    "last_marked_at_instant",
    "last_marked_revision",
    "last_marked_revisions",
    "left_to_update_in",
    "list_cost_structures",
    "list_revisions",
    "load_marking",
    "load_merge_at",
    "load_revision",
    "locking_order",
    "main_structure_has_task",
    "main_structures_of",
    "mark_revision",
    "marked_revisions",
    "marked_revisions_at",
    "marked_revisions_of",
    "merge_parts",
    "merge_report",
    "named_activity",
    "not_a_base",
    "open_recomposition",
    "open_revision_by_task",
    "own_estimate_lacks",
    "own_estimate_missing",
    "own_estimate_state",
    "own_estimate_state_of",
    "own_estimate_states",
    "provision_written",
    "prune_consumed_own_estimate",
    "prune_own_estimates",
    "prune_parts",
    "pruned_against",
    "put_out_of_date",
    "rate_update_available",
    "read_against_base",
    "read_cost_structure",
    "read_revision",
    "read_revision_for",
    "rebase_parts",
    "rebase_report",
    "rebased_structure",
    "rebasing_of",
    "recomposition_judged",
    "record_abandonments",
    "reference_at_marking",
    "reference_correctable",
    "reference_history",
    "reference_year_of",
    "references_in_force",
    "refuse_by_parts",
    "refuse_by_report",
    "register_before_marking",
    "register_closing",
    "register_compose",
    "register_copy",
    "register_copy_end",
    "register_designation",
    "register_indicators",
    "register_main_task_question",
    "register_marking",
    "register_merge",
    "register_merge_end",
    "register_own_estimate_counted",
    "register_prune",
    "register_rate_update",
    "register_rebase",
    "register_rebase_end",
    "register_tasks_and_lines",
    "release_base",
    "rename_own_estimate",
    "rename_own_estimates",
    "request_revision",
    "revision_draft",
    "revision_has_tasks_and_lines",
    "revision_marked_at",
    "revision_project",
    "revision_rating",
    "revision_structures",
    "revision_version_names",
    "revisions_present",
    "revisions_with_main_task",
    "revisions_with_tasks_and_lines",
    "run_marking",
    "run_merge",
    "run_opening",
    "sampled_marked_revisions",
    "seize_current_revision",
    "shared_base",
    "split_base",
    "structure_commands",
    "structure_counted",
    "structure_counter_kept",
    "structure_counters",
    "structure_facts",
    "structure_in_revision",
    "structure_phase_conditions",
    "structure_rescheduled",
    "submit_marking",
    "submit_merge",
    "update_rates",
    "update_revision_description",
    "whole_base",
    "write_structure",
]
