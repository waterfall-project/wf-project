# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The commands of a revision and of its structures, and the conditions each lacks (WF-IHM-0090).

Private to the module. One computation serves the list a revision or a structure carries
(``available_commands``) and the 409 of an operation sent in spite of it, so that a command said
unavailable and the call refused name the same condition. A command is listed to the caller who
holds its permission; the quality it asks on the project comes first among the conditions it
lacks (``is_contributor``, then ``is_project_manager`` for an action of its own permission,
WF-ADM-0100, WF-PRJ-0060), then the conditions of the phase of the project, then those of the
revision. A terminal project lists none: its revisions are all marked, and nothing modifies them
any more (WF-CYC-0100); their exports are the exception, and lack no condition (WF-CYC-0110).

This module knows the commands of EP-04 — the entries of a revision and of its structures, its
marking, its designation and its abandonment —; the later epics add theirs to ``REVISION_RULES``
in the order of ``RevisionCommand`` (the skeleton, the risks, the amendments, the update of the
rates — US-1500 —), with their conditions, and the exports to ``EXPORT_RULES``.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal

from waterfall.core.projects.interface import (
    ACTIVE_PROVISION_CATEGORY,
    AT_LEAST_ONE_TASK,
    BEFORE_IN_PROGRESS,
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_BEFORE_IN_PROGRESS,
    PROJECT_NOT_TERMINAL,
    RISK_ENTRIES,
    TERMINAL,
)

if TYPE_CHECKING:
    from collections.abc import Collection

IS_CONTRIBUTOR = "is_contributor"
IS_PROJECT_MANAGER = "is_project_manager"
PROJECT_IN_PROGRESS = "project_in_progress"
NO_CURRENT_REVISION = "no_current_revision"
REVISION_DRAFT = "revision_draft"
MAIN_STRUCTURE_WITHOUT_TASKS = "main_structure_without_tasks"
REVISION_MARKED = "revision_marked"
REVISION_HAS_TASKS_AND_LINES = "revision_has_tasks_and_lines"
REFERENCE_CORRECTABLE = "reference_correctable"
RATE_UPDATE_AVAILABLE = "rate_update_available"
UNMERGED_AMENDMENT_EXISTS = "unmerged_amendment_exists"
MAY_CREATE_REVISION = "may_create_revision"
MAIN_STRUCTURE = "main_structure"
STRUCTURE_OUT_OF_DATE = "structure_out_of_date"
STRUCTURE_UP_TO_DATE = "structure_up_to_date"
# What the update of the own estimate of a risk lacks besides (EP-30): a risk not occurred, whose
# own estimate its occurrence has not consumed, and an own estimate whole, not pruned by a marking.
RISK_NOT_OCCURRED = "risk_not_occurred"
OWN_ESTIMATE_WHOLE = "own_estimate_whole"
OWN_ESTIMATE_UP_TO_DATE = "own_estimate_up_to_date"
# What the recomposition lacks on a structure that is not an own estimate pruned (US-3070/L5).
OWN_ESTIMATE_PRUNED = "own_estimate_pruned"
# The merge of a differential (WF-REV-0050), a command of the revision; and whoever may create a
# revision, which the merge of a differential of a marked revision does.
MERGE_STRUCTURE = "merge_structure"
CREATE_REVISION = "revisions.write"
# What the commands of a structure read of its nature: the main one, a differential not merged.
MAIN_NATURE: Final = "main"
DIFFERENTIAL_NATURE: Final = "differential"
# A differential not merged and up to date, which has nothing to carry over (US-3050).
UP_TO_DATE_NATURE: Final = "up_to_date_differential"
# The natures a structure is read as: the main one, a differential not merged, else its kind.
StructureNature = Literal["main", "differential", "up_to_date_differential", "amendment", "risk"]
# The natures of a differential that is not merged.
DIFFERENTIAL_NATURES = frozenset({DIFFERENTIAL_NATURE, UP_TO_DATE_NATURE})


@dataclass(frozen=True, slots=True)
class Rule:
    """A command: the permission that guards it, and whether it is reserved to the managers."""

    command: str
    permission: str
    manager: bool = False


# In the order of ``RevisionCommand``. The marking, the designation and the abandonment have a
# permission of their own, structuring actions reserved to the project managers (WF-ADM-0100).
REVISION_RULES: tuple[Rule, ...] = (
    Rule("edit_planning", "planning.write"),
    Rule("generate_skeleton", "planning.write"),
    Rule("edit_estimate", "estimate.write"),
    Rule("edit_remaining", "remaining.write"),
    # The entry of the risks and the declaration of one, listed on a revision in progress
    # alone: a marked revision is immutable, and carries neither (WF-DAT-0020).
    Rule("edit_risks", "risks.write"),
    Rule("declare_risk", "risks.write"),
    # The opening of a differential (WF-REV-0100): a write of the revision, guarded as its rate
    # update and its creation are, by the management of the revisions, and lacking the conditions
    # of the state of the revision alone (``createCostStructure``).
    Rule("create_structure", "revisions.write"),
    # The merge of a differential, a structuring action of its own permission, reserved to the
    # project managers (WF-ADM-0100, WF-PRJ-0060), whose conditions are those of the merge itself
    # (``merge_conditions``, US-2560/L2).
    Rule(MERGE_STRUCTURE, "structure_merge", manager=True),
    # A write of the revision, guarded by the permission to manage the revisions, that of
    # ``createRevision``, which applies it at the creation (WF-REV-0060; US-1500).
    Rule("apply_rate_update", "revisions.write"),
    Rule("mark", "revision_mark", manager=True),
    Rule("designate_reference", "reference_designate", manager=True),
    Rule("abandon", "revision_abandon", manager=True),
)
# The exports, listed after the other commands as ``RevisionCommand`` orders them: a matter of
# consultation, each guarded by the permission to view the function of its kind, lacking no
# condition (WF-CYC-0110). The planning's and the tree image's (US-1440) are here, the estimate's
# (US-1550) and the remaining to commit's (US-1630) between them as ``RevisionCommand`` orders
# them.
EXPORT_RULES: tuple[Rule, ...] = (
    Rule("export_planning", "planning.read"),
    Rule("export_estimate", "estimate.read"),
    Rule("export_remaining", "remaining.read"),
    Rule("export_task_tree_image", "planning.read"),
)
# In the order of ``StructureCommand``: each guarded by the permission of the command of the same
# name of the revision; the abandonment of a differential (``delete``, US-2550/L4) and its update
# from the main structure (``rebase``, US-3050/L2) by that of the opening of one
# (``create_structure``), listed on a differential that is not merged alone; the recomposition of
# the own estimate of a risk pruned (``recompose``, US-3070/L5) by that of the entry of the risks,
# listed on such an own estimate alone.
REBASE = "rebase"
RECOMPOSE = "recompose"
STRUCTURE_RULES: tuple[Rule, ...] = (
    Rule("edit_planning", "planning.write"),
    Rule("edit_estimate", "estimate.write"),
    Rule("edit_remaining", "remaining.write"),
    Rule("delete", "revisions.write"),
    Rule(REBASE, "revisions.write"),
    Rule(RECOMPOSE, "risks.write"),
)
# The commands listed on a differential that is not merged alone.
DIFFERENTIAL_COMMANDS = frozenset({"delete", REBASE})
# The entries of the tree that an own estimate not consumed holds back until it is recomposed and
# updated: its planning and its estimate (the remaining to commit is the main structure's alone).
OWN_ESTIMATE_ENTRIES = frozenset({"edit_planning", "edit_estimate"})
# The update of the own estimate of a risk, listed in the place of the command of the same name of a
# differential: an entry of the risks, under their permission, not under that of the opening of a
# differential (``edit_risks``; EP-30, "La recomposition, la mise à jour et l'élagage").
OWN_ESTIMATE_REBASE = Rule(REBASE, "risks.write")


@dataclass(frozen=True, slots=True)
class OwnEstimateUpdate:
    """What the update of the own estimate of a risk not consumed reads of it (EP-30).

    ``pruned`` whether a marking reduced it to what it designates, which the update does not reach
    before its recomposition; ``up_to_date`` whether the main structure bears the counter it
    retained, which leaves nothing to carry over.
    """

    pruned: bool
    up_to_date: bool


def own_estimate_update_conditions(own: OwnEstimateUpdate) -> list[str]:
    """Name what the update of an own estimate not consumed lacks, after the state conditions.

    ``own_estimate_whole`` on a pruned one, then ``structure_out_of_date`` on one up to date: the
    one rule of the 409 of its update and of its command listed (``StructureCommand.rebase``).
    """
    return [
        *([OWN_ESTIMATE_WHOLE] if own.pruned else []),
        *([STRUCTURE_OUT_OF_DATE] if own.up_to_date else []),
    ]


def own_estimate_entry_conditions(own: OwnEstimateUpdate) -> list[str]:
    """Name what an entry on an own estimate not consumed lacks, after the state conditions.

    ``own_estimate_whole`` on a pruned one, which is first recomposed, then
    ``own_estimate_up_to_date`` on one out of date, which is first updated: the one rule of the
    409 of what writes the tree of an own estimate, of an import applied on it, of the review that
    leaves or makes its risk identified and of its occurrence, and of the commands that say it
    (``edit_planning``, ``edit_estimate``, ``review``, ``declare_occurrence``; WF-RIS-0070).
    """
    return [
        *([OWN_ESTIMATE_WHOLE] if own.pruned else []),
        *([] if own.up_to_date else [OWN_ESTIMATE_UP_TO_DATE]),
    ]


@dataclass(frozen=True, slots=True)
class RevisionState:
    """What the conditions of a revision read: its status, its facts, its project's.

    ``rate_update_available`` whether its proposal of rates presents a category (US-1500), judged
    on a current revision alone; ``provision_category_active`` whether an active category of the
    provision kind exists, which the declaration of a risk asks (WF-RIS-0010), read for a revision
    in progress alone. ``source`` whether it is the last marked revision of a project without a
    current revision, and ``unmerged_differential`` whether it holds a differential not merged:
    what the merge of one of its differentials asks (``merge_structure``, US-2560/L2).
    """

    marked: bool
    no_task_running: bool
    has_tasks_and_lines: bool
    reference_correctable: bool
    has_main_task: bool = False
    rate_update_available: bool = False
    provision_category_active: bool = True
    source: bool = False
    unmerged_differential: bool = False


def quality_conditions(kind: str | None, *, manager: bool) -> list[str]:
    """Name the quality on the project that the caller lacks for a command, if it does."""
    if kind is None:
        return [IS_CONTRIBUTOR, IS_PROJECT_MANAGER] if manager else [IS_CONTRIBUTOR]
    if manager and kind != "project_manager":
        return [IS_PROJECT_MANAGER]
    return []


def revision_conditions(command: str, revision: RevisionState) -> list[str]:
    """Name the conditions of the revision a command lacks, in the order the contract lists them.

    A marked revision lacks ``revision_draft`` alone for what would modify it; the designation,
    which asks it marked, lacks ``revision_marked`` on the current one, then what it asks of it:
    tasks and lines, a designation still correctable, no background task (WF-CYC-0030, WF-REV-0040).
    The skeleton lacks, on a draft, a main structure without tasks before the background task; the
    update of the rates, a proposal that presents a category (WF-REV-0060, #1351). The declaration
    of a risk lacks, in the order ``createRisk`` judges them, the background task, a main
    structure without a task, then no active category of provision (WF-RIS-0010).
    """
    if command == "designate_reference":
        missing = [] if revision.marked else [REVISION_MARKED]
        if not revision.has_tasks_and_lines:
            missing.append(REVISION_HAS_TASKS_AND_LINES)
        if not revision.reference_correctable:
            missing.append(REFERENCE_CORRECTABLE)
        if not revision.no_task_running:
            missing.append(NO_BACKGROUND_TASK_RUNNING)
        return missing
    if revision.marked:
        return [REVISION_DRAFT]
    if command == "declare_risk":
        return [
            *([] if revision.no_task_running else [NO_BACKGROUND_TASK_RUNNING]),
            *([] if revision.has_main_task else [AT_LEAST_ONE_TASK]),
            *([] if revision.provision_category_active else [ACTIVE_PROVISION_CATEGORY]),
        ]
    # The skeleton asks a main structure without tasks first, its own condition (WF-PRJ-0030).
    skeleton = command == "generate_skeleton" and revision.has_main_task
    missing = [MAIN_STRUCTURE_WITHOUT_TASKS] if skeleton else []
    if command == "apply_rate_update" and not revision.rate_update_available:
        missing.append(RATE_UPDATE_AVAILABLE)
    return missing if revision.no_task_running else [*missing, NO_BACKGROUND_TASK_RUNNING]


def phase_conditions(command: str, state: str, *, main: bool) -> list[str]:
    """Name the condition of the phase of the project an entry of a structure lacks.

    On the main structure, the estimate is entered before In progress and the remaining in it
    (WF-DEV-0050, WF-RAE-0040); the planning has no phase.
    """
    if main and command == "edit_estimate" and state not in BEFORE_IN_PROGRESS:
        return [PROJECT_BEFORE_IN_PROGRESS]
    if main and command == "edit_remaining" and state != "in_progress":
        return [PROJECT_IN_PROGRESS]
    return []


def revision_commands(
    permissions: Collection[str], kind: str | None, state: str, revision: RevisionState
) -> list[tuple[str, tuple[str, ...]]]:
    """List the commands a caller holds on a revision, each with the conditions it lacks.

    A terminal project lists its exports alone.
    """
    exports: list[tuple[str, tuple[str, ...]]] = [
        (rule.command, ()) for rule in EXPORT_RULES if rule.permission in permissions
    ]
    if state in TERMINAL:
        return exports
    # A marked revision carries no entry of the risks: only the current one does.
    return [
        *(
            (
                rule.command,
                (
                    *quality_conditions(kind, manager=rule.manager),
                    *(
                        _merge_conditions_of(revision, permissions)
                        if rule.command == MERGE_STRUCTURE
                        else revision_conditions(rule.command, revision)
                    ),
                ),
            )
            for rule in REVISION_RULES
            if rule.permission in permissions
            and not (rule.command in RISK_ENTRIES and revision.marked)
        ),
        *exports,
    ]


def _merge_conditions_of(revision: RevisionState, permissions: Collection[str]) -> list[str]:
    """Name the conditions the merge of a differential of a revision lacks, as the merge names them.

    The command is the revision's: ``unmerged_amendment_exists`` while it holds no differential
    to merge; whether one is up to date, its structure says (``structure_up_to_date``, #4186).
    """
    state = MergeState(
        terminal=False,
        current=not revision.marked,
        source=revision.source,
        no_task_running=revision.no_task_running,
        mergeable=revision.unmerged_differential,
        creates=CREATE_REVISION in permissions,
    )
    return merge_conditions(state)


def structure_commands_of(
    permissions: Collection[str],
    kind: str | None,
    state: str,
    revision: RevisionState,
    *,
    nature: StructureNature | OwnEstimateUpdate,
) -> list[tuple[str, tuple[str, ...]]]:
    """List the commands a caller holds on a structure, each with the conditions it lacks.

    ``nature`` is ``MAIN_NATURE``, ``DIFFERENTIAL_NATURE`` — a differential that is not merged —,
    ``UP_TO_DATE_NATURE`` — one that is up to date besides —, what the update of the own estimate
    of a risk not consumed reads of it (``OwnEstimateUpdate``, EP-30), or the kind of the structure
    otherwise. Only the main structure has a remaining to commit
    (WF-RAE-0040): the other kinds, EP-08's, never list it. Only a differential not merged lists
    its abandonment and its update: they would never become available on another structure
    (WF-REV-0100). The update lacks, last, ``structure_out_of_date`` on a differential up to date,
    which has nothing to carry over (US-3050). The own estimate of a risk not consumed lists its
    update too, under the permission of the entry of the risks (``OWN_ESTIMATE_REBASE``), lacking
    after the state conditions what ``own_estimate_update_conditions`` names. The own estimate of a
    risk pruned and not consumed lists its recomposition (``recompose``, US-3070/L5), lacking the
    state conditions alone: no other structure would ever offer it.
    """
    main = nature == MAIN_NATURE
    if state in TERMINAL:
        return []
    own_estimate = nature if isinstance(nature, OwnEstimateUpdate) else None
    rules = STRUCTURE_RULES
    if own_estimate is not None:
        rules = tuple(OWN_ESTIMATE_REBASE if each.command == REBASE else each for each in rules)
    return [
        (
            rule.command,
            (
                *quality_conditions(kind, manager=rule.manager),
                *phase_conditions(rule.command, state, main=main),
                *revision_conditions(rule.command, revision),
                *_update_conditions(rule.command, nature),
            ),
        )
        for rule in rules
        if rule.permission in permissions
        and (main or rule.command != "edit_remaining")
        and (
            nature in DIFFERENTIAL_NATURES
            or rule.command not in DIFFERENTIAL_COMMANDS
            or (rule.command == REBASE and own_estimate is not None)
        )
        and (rule.command != RECOMPOSE or (own_estimate is not None and own_estimate.pruned))
    ]


def _update_conditions(command: str, nature: StructureNature | OwnEstimateUpdate) -> list[str]:
    """Name what the update of a structure lacks after the state conditions; nothing for another."""
    if isinstance(nature, OwnEstimateUpdate) and command in OWN_ESTIMATE_ENTRIES:
        return own_estimate_entry_conditions(nature)
    if command != REBASE:
        return []
    if isinstance(nature, OwnEstimateUpdate):
        return own_estimate_update_conditions(nature)
    return [STRUCTURE_OUT_OF_DATE] if nature == UP_TO_DATE_NATURE else []


@dataclass(frozen=True, slots=True)
class MergeState:
    """What the merge of a structure judges: its project, its revision, the structure, the caller.

    ``current`` whether the revision is the current one; ``source`` whether it is the last marked
    revision of a project without a current revision, whose merge creates the current revision
    (#790); ``mergeable`` whether the structure is a differential not merged; ``creates`` whether
    the caller may create a revision (``revisions.write``); ``up_to_date`` whether the differential
    is up to date with the main structure (US-3050), which the command of the revision does not
    judge.
    """

    terminal: bool
    current: bool
    source: bool
    no_task_running: bool
    mergeable: bool
    creates: bool
    up_to_date: bool = True


def merge_conditions(state: MergeState) -> list[str]:
    """Name the conditions the merge of a structure lacks, in the order of ``merge_structure``.

    ``project_not_terminal`` first; on a marked revision but the last of a project without a
    current revision, ``revision_draft`` alone; else ``no_background_task_running``,
    ``unmerged_amendment_exists``, then ``may_create_revision`` where the merge would create the
    current revision (``RevisionCommand.merge_structure``, WF-REV-0050; #790), and last
    ``structure_up_to_date`` for a differential out of date, which the merge requires up to date
    (US-3050/L1, #4186).
    """
    if state.terminal:
        return [PROJECT_NOT_TERMINAL]
    if not state.current and not state.source:
        return [REVISION_DRAFT]
    missing = [] if state.no_task_running else [NO_BACKGROUND_TASK_RUNNING]
    if not state.mergeable:
        missing.append(UNMERGED_AMENDMENT_EXISTS)
    if not state.current and not state.creates:
        missing.append(MAY_CREATE_REVISION)
    if state.mergeable and not state.up_to_date:
        missing.append(STRUCTURE_UP_TO_DATE)
    return missing


@dataclass(frozen=True, slots=True)
class RebaseState:
    """What the update of a structure judges: its project, its revision, the structure.

    ``current`` whether the revision is the current one; ``differential`` whether the structure is
    a differential not merged; ``out_of_date`` whether the main structure has moved since its base
    was taken (US-3050). ``own_estimate`` whether it is the own estimate of a risk, ``consumed``
    whether its risk occurred, ``pruned`` whether a marking pruned it (EP-30).
    """

    terminal: bool
    current: bool
    no_task_running: bool
    differential: bool
    out_of_date: bool
    own_estimate: bool = False
    consumed: bool = False
    pruned: bool = False


def rebase_conditions(state: RebaseState) -> list[str]:
    """Name the conditions the update of a structure lacks, in the order of its command ``rebase``.

    Those of the abandonment of a differential, in its order — ``project_not_terminal``, then
    ``revision_draft`` on a revision that is not the current one, ``no_background_task_running``,
    ``unmerged_amendment_exists`` for a structure that is neither a differential not merged nor the
    own estimate of a risk —, then ``risk_not_occurred`` for an own estimate its occurrence
    consumed, ``own_estimate_whole`` for one pruned (EP-30), and last ``structure_out_of_date`` for
    a differential or an own estimate up to date, which has nothing to carry over
    (``rebaseCostStructure``, US-3050). The update is offered on the current revision alone, as the
    opening of a differential is.
    """
    if state.terminal:
        return [PROJECT_NOT_TERMINAL]
    if not state.current:
        return [REVISION_DRAFT]
    missing = [] if state.no_task_running else [NO_BACKGROUND_TASK_RUNNING]
    if state.own_estimate:
        if state.consumed:
            missing.append(RISK_NOT_OCCURRED)
        else:
            own = OwnEstimateUpdate(pruned=state.pruned, up_to_date=not state.out_of_date)
            missing += own_estimate_update_conditions(own)
    elif not state.differential:
        missing.append(UNMERGED_AMENDMENT_EXISTS)
    elif not state.out_of_date:
        missing.append(STRUCTURE_OUT_OF_DATE)
    return missing


def recompose_conditions(state: RebaseState) -> list[str]:
    """Name the conditions the recomposition of a structure lacks, in the order of ``recompose``.

    The state conditions of its update, in its order — ``project_not_terminal``, then
    ``revision_draft`` on a revision that is not the current one, which keeps the own estimate
    pruned, ``no_background_task_running`` —, then ``risk_not_occurred`` for an own estimate its
    occurrence consumed, and ``own_estimate_pruned`` for any structure that is not an own estimate
    pruned — the main structure, a differential, an own estimate whole —, which has nothing to
    recompose (``recomposeCostStructure``; EP-30, US-3070/L5). ``state.differential`` and
    ``state.out_of_date`` are not read: a recomposition leaves the own estimate as up to date as it
    was.
    """
    if state.terminal:
        return [PROJECT_NOT_TERMINAL]
    if not state.current:
        return [REVISION_DRAFT]
    missing = [] if state.no_task_running else [NO_BACKGROUND_TASK_RUNNING]
    if state.own_estimate and state.consumed:
        missing.append(RISK_NOT_OCCURRED)
    elif not (state.own_estimate and state.pruned):
        missing.append(OWN_ESTIMATE_PRUNED)
    return missing
