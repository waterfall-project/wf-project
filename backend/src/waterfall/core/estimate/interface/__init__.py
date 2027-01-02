# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the estimate (FBS-4.4) offers to the API, the worker, the other modules and the witness.

One file per object, each filled by the story that serves it and re-exported here: the names of a
file are imported in a statement of their own, below the comment that names the file, so that two
stories filling two files write two places of this one. Every function the design names (EP-07,
"Modules") is declared from US-1490/L1 on: it raises ``NotImplementedError`` naming the story that
fills it, but for those a registry calls before, without effect until then. A name a story adds
besides joins the import of its file, below the comment that names it. Another module imports them
from here, never from the file; the pure computations — the amount of a line (``pricing``) and the
spreading of a load (``spreading``) — are subpackages of their own, whose names other modules read
here.

The estimate fills, at the import of this interface, the registries of the modules below it
(EP-07, "Les points d'extension"), none of which imports it. The socle registers without effect
what the registries of EP-04 and EP-06 call — the copy and the closing of a revision, the guard
of the idle tasks, the format and the exporter ``estimate`` —; US-1490/L3 registers the facet
``estimate_line`` (``register_facet``), whose hooks the planning asks for every line it reads,
creates, copies, snapshots, restores and redates, and the question of the lines
(``register_tasks_and_lines``); US-1500/L1 fills the copy and the closing of the rates, and
registers the question of their proposal (``register_rate_update``); the registries EP-07
declares (``register_marking``, ``register_designation``, ``register_employment``,
``register_estimate_facts``) by the stories that fill them (decisions of 2026-11-08, #2370):
US-1490/L4 the employment of the categories and the facts of the lines the projects ask, whose
roles employed come with US-1540; US-1500/L2 what a revision keeps at its marking, the budgeted
amounts a designation refreshes, the current revisions priced again after a rate of the reference or
a rate of inflation written, and the guard of the calendars of the roles. The socle of EP-09
(US-1580/L1) registers without effect the copy of the remaining to commit of the review before,
after the lines, and the format and the exporter ``remaining``; it declares ``register_coverage``,
which the risks fill (EP-08). US-1590/L1 answers the question of the open own lines of the planning
(``register_open_lines``). The entry points that
copy, mark, designate or close a revision, change the reference or run an exchange — the API, the
worker, the loader of the witness —
import it, by what they serve or explicitly (#2180).
"""

# The registry of the cost settings the estimate fills (US-1490/L4); the others below.
from waterfall.core.cost_settings.interface import register_employment

# ``comparing`` (US-1530): what a comparison of two revisions asks and gives.
from waterfall.core.estimate.comparing import (
    AmountDelta as AmountDelta,
)
from waterfall.core.estimate.comparing import (
    ComparedNode as ComparedNode,
)
from waterfall.core.estimate.comparing import (
    Comparison as Comparison,
)
from waterfall.core.estimate.comparing import (
    ComparisonAsked as ComparisonAsked,
)

# ``comparing`` (US-2340/L1): the totals of the base of a comparison, and their difference.
from waterfall.core.estimate.comparing import (
    CountedTotals as CountedTotals,
)

# ``comparing`` (US-2270): a comparison no filter restricts, of two readings kept.
from waterfall.core.estimate.comparing import (
    UnitedComparison as UnitedComparison,
)

# ``comparing`` (US-2320): how the reader of a comparison writes a node, whose values it compares.
from waterfall.core.estimate.comparing import (
    Written as Written,
)

# ``comparing`` (US-2270): the comparison no filter restricts, and the revisions it judges first.
from waterfall.core.estimate.comparing import (
    compare_united as compare_united,
)
from waterfall.core.estimate.comparing import (
    compared_places as compared_places,
)

# ``comparing`` (US-4730/L1): the totals of the base of a comparison and their difference, pure.
from waterfall.core.estimate.comparing import (
    compared_totals as compared_totals,
)
from waterfall.core.estimate.comparing import (
    read_whole as read_whole,
)

# ``calendars`` (US-1490/L1; US-1500): the calendars of the roles, which a change must not idle.
# ``entries`` (US-1490/L3): what a write sends of a line.
from waterfall.core.estimate.entries import (
    LineEntry as LineEntry,
)

# ``imaging`` (US-1500/L2): what a marked revision keeps of the reference, as it is read since.
from waterfall.core.estimate.imaging import (
    KeptCalendar as KeptCalendar,
)
from waterfall.core.estimate.imaging import (
    KeptCategory as KeptCategory,
)
from waterfall.core.estimate.imaging import (
    KeptRate as KeptRate,
)
from waterfall.core.estimate.imaging import (
    KeptReference as KeptReference,
)
from waterfall.core.estimate.imaging import (
    KeptRole as KeptRole,
)
from waterfall.core.estimate.imaging import (
    Stamp as Stamp,
)
from waterfall.core.estimate.imaging import (
    kept_reference as kept_reference,
)

# ``breakdowns`` (US-4270/L1): the exporters of the monthly breakdown tables of a project.
from waterfall.core.estimate.interface.breakdowns import (
    SPENDING_DETAIL_EXPORTER as SPENDING_DETAIL_EXPORTER,
)
from waterfall.core.estimate.interface.breakdowns import (
    WORKLOAD_DETAIL_EXPORTER as WORKLOAD_DETAIL_EXPORTER,
)
from waterfall.core.estimate.interface.calendars import (
    idle_tasks_for_role_calendar as idle_tasks_for_role_calendar,
)

# ``comparison`` (US-1490/L1; US-1530): the comparison of two revisions.
from waterfall.core.estimate.interface.comparison import (
    DifferentialRow as DifferentialRow,
)
from waterfall.core.estimate.interface.comparison import (
    compare_revisions as compare_revisions,
)
from waterfall.core.estimate.interface.comparison import (
    read_differential as read_differential,
)

# ``comparison`` (US-4920/L2): the rows of a branch read whole, from a reading already made.
from waterfall.core.estimate.interface.comparison import (
    rows_read as rows_read,
)

# ``contributors`` (US-1490/L1; US-1540): the roles the lines employ.
from waterfall.core.estimate.interface.contributors import (
    marked_revision_has_lines as marked_revision_has_lines,
)
from waterfall.core.estimate.interface.contributors import (
    roles_employed as roles_employed,
)

# ``employment`` (US-1490/L1; US-1490/L4): what the lines employ of the reference and the project.
from waterfall.core.estimate.interface.employment import (
    category_is_employed as category_is_employed,
)
from waterfall.core.estimate.interface.employment import (
    forget_subproject as forget_subproject,
)
from waterfall.core.estimate.interface.employment import (
    subproject_estimate_lines as subproject_estimate_lines,
)
from waterfall.core.estimate.interface.employment import (
    subproject_is_cited as subproject_is_cited,
)
from waterfall.core.estimate.interface.employment import (
    subproject_is_estimated as subproject_is_estimated,
)

# ``excel`` (US-1490/L1; US-1550): the format and the exporter of the workbook of an estimate.
from waterfall.core.estimate.interface.excel import (
    ESTIMATE_EXPORTER as ESTIMATE_EXPORTER,
)
from waterfall.core.estimate.interface.excel import (
    ESTIMATE_FORMAT as ESTIMATE_FORMAT,
)
from waterfall.core.estimate.interface.excel import (
    EstimateExporter as EstimateExporter,
)
from waterfall.core.estimate.interface.excel import (
    EstimateFormat as EstimateFormat,
)
from waterfall.core.estimate.interface.excel import (
    sheet_name as sheet_name,
)

# ``facet`` (US-1490/L1; US-1490/L3): the facet estimate line, as the planning asks it.
from waterfall.core.estimate.interface.facet import (
    LINE_FACET as LINE_FACET,
)
from waterfall.core.estimate.interface.facet import (
    copy_lines as copy_lines,
)
from waterfall.core.estimate.interface.facet import (
    create_line as create_line,
)
from waterfall.core.estimate.interface.facet import (
    delete_lines as delete_lines,
)
from waterfall.core.estimate.interface.facet import (
    judge_line_cell as judge_line_cell,
)
from waterfall.core.estimate.interface.facet import (
    judge_moved_lines as judge_moved_lines,
)
from waterfall.core.estimate.interface.facet import (
    line_calendars as line_calendars,
)
from waterfall.core.estimate.interface.facet import (
    line_dependencies as line_dependencies,
)
from waterfall.core.estimate.interface.facet import (
    line_filters as line_filters,
)
from waterfall.core.estimate.interface.facet import (
    line_sort as line_sort,
)
from waterfall.core.estimate.interface.facet import (
    line_totals as line_totals,
)
from waterfall.core.estimate.interface.facet import (
    read_lines as read_lines,
)
from waterfall.core.estimate.interface.facet import (
    reinflate_lines as reinflate_lines,
)
from waterfall.core.estimate.interface.facet import (
    restore_lines as restore_lines,
)
from waterfall.core.estimate.interface.facet import (
    snapshot_lines as snapshot_lines,
)
from waterfall.core.estimate.interface.facet import (
    write_line_cell as write_line_cell,
)

# ``indicator_lines`` (US-1660/L3; US-1720/L2): the lines of a revision as the indicators read them,
# their planned value, and what the key of their cache reads.
from waterfall.core.estimate.interface.indicator_lines import (
    IndicatorLine as IndicatorLine,
)
from waterfall.core.estimate.interface.indicator_lines import (
    LinesStamp as LinesStamp,
)
from waterfall.core.estimate.interface.indicator_lines import (
    lines_for_indicators as lines_for_indicators,
)
from waterfall.core.estimate.interface.indicator_lines import (
    lines_stamp as lines_stamp,
)
from waterfall.core.estimate.interface.indicator_lines import (
    payment_delay_of as payment_delay_of,
)
from waterfall.core.estimate.interface.indicator_lines import (
    planned_value_at as planned_value_at,
)
from waterfall.core.estimate.interface.indicator_lines import (
    reestimated_sum as reestimated_sum,
)

# ``indicators`` (US-1490/L1; US-1510): the indicators of an estimate and the rates it lacks.
from waterfall.core.estimate.interface.indicators import (
    AmountByKey as AmountByKey,
)
from waterfall.core.estimate.interface.indicators import (
    EstimateIndicators as EstimateIndicators,
)
from waterfall.core.estimate.interface.indicators import (
    Figure as Figure,
)
from waterfall.core.estimate.interface.indicators import (
    IndicatorsAsked as IndicatorsAsked,
)
from waterfall.core.estimate.interface.indicators import (
    MissingRate as MissingRate,
)
from waterfall.core.estimate.interface.indicators import (
    distribution as distribution,
)
from waterfall.core.estimate.interface.indicators import (
    estimate_indicators as estimate_indicators,
)
from waterfall.core.estimate.interface.indicators import (
    missing_rates as missing_rates,
)
from waterfall.core.estimate.interface.indicators import (
    share_of as share_of,
)
from waterfall.core.estimate.interface.indicators import (
    shown as shown,
)

# ``inventory`` (US-4420/L1): the estimate lines, as the statistics say them, for the metrics.
from waterfall.core.estimate.interface.inventory import (
    estimated_estimate_lines as estimated_estimate_lines,
)

# ``kanban`` (US-1580/L1; US-1590/L1, US-1590/L2): the lines that hold a task open, and the board
# of the tasks, which ``remaining/kanban.py`` computes and this module re-exports.
from waterfall.core.estimate.interface.kanban import (
    KanbanTask as KanbanTask,
)
from waterfall.core.estimate.interface.kanban import (
    NotStartedTask as NotStartedTask,
)
from waterfall.core.estimate.interface.kanban import (
    StartableTasks as StartableTasks,
)
from waterfall.core.estimate.interface.kanban import (
    holding_tasks as holding_tasks,
)
from waterfall.core.estimate.interface.kanban import (
    open_lines as open_lines,
)
from waterfall.core.estimate.interface.kanban import (
    startable_tasks as startable_tasks,
)
from waterfall.core.estimate.interface.kanban import (
    zeroed_lines as zeroed_lines,
)

# ``lines`` (US-1490/L1; US-1490/L3, US-1570): a line changed, the question of the designation.
from waterfall.core.estimate.interface.lines import (
    create_declared_line as create_declared_line,
)
from waterfall.core.estimate.interface.lines import (
    load_lines as load_lines,
)
from waterfall.core.estimate.interface.lines import (
    revisions_with_lines as revisions_with_lines,
)
from waterfall.core.estimate.interface.lines import (
    update_line as update_line,
)

# ``merging`` (US-2560/L1): the part of the estimate in the merge of a differential.
from waterfall.core.estimate.interface.merging import (
    merge_lines as merge_lines,
)

# ``portfolio`` (US-2670/L1; US-2680/L2): the totals by nature and the labour by role the
# portfolio sums (EP-11).
from waterfall.core.estimate.interface.portfolio import (
    Lacking as Lacking,
)
from waterfall.core.estimate.interface.portfolio import (
    PortfolioTotals as PortfolioTotals,
)
from waterfall.core.estimate.interface.portfolio import (
    offer_workload as offer_workload,
)
from waterfall.core.estimate.interface.portfolio import (
    portfolio_totals as portfolio_totals,
)

# ``pruning`` (US-3070/L4): the part of the estimate in the pruning of an own estimate.
from waterfall.core.estimate.interface.pruning import (
    prune_lines,
)

# ``rates`` (US-1490/L1; US-1500): the rates of a revision and what it keeps of the reference.
from waterfall.core.estimate.interface.rates import (
    apply_rate_update as apply_rate_update,
)
from waterfall.core.estimate.interface.rates import (
    hold_revision as hold_revision,
)
from waterfall.core.estimate.interface.rates import (
    keep_images as keep_images,
)
from waterfall.core.estimate.interface.rates import (
    rate_update_proposal as rate_update_proposal,
)
from waterfall.core.estimate.interface.rates import (
    refresh_budgeted as refresh_budgeted,
)
from waterfall.core.estimate.interface.rates import (
    reinflate_project as reinflate_project,
)

# ``rebasing`` (US-3070/L4): what a structure designates of the lines of a base, by lineage.
from waterfall.core.estimate.interface.rebasing import (
    LineGap as LineGap,
)
from waterfall.core.estimate.interface.rebasing import (
    line_gap as line_gap,
)

# ``rebasing`` (US-3050/L3): the part of the estimate in the update of a differential.
from waterfall.core.estimate.interface.rebasing import (
    rebase_lines as rebase_lines,
)

# ``recomposing`` (US-3070/L5): the part of the estimate in the recomposition of an own estimate.
from waterfall.core.estimate.interface.recomposing import (
    compose_lines,
)

# ``remaining`` (US-1580/L1; US-1580/L2; US-5420/L2): a line reestimated, or several in one write.
from waterfall.core.estimate.interface.remaining import (
    LineRemaining as LineRemaining,
)
from waterfall.core.estimate.interface.remaining import (
    set_line_remaining as set_line_remaining,
)
from waterfall.core.estimate.interface.remaining import (
    set_lines_remaining as set_lines_remaining,
)

# ``remaining_excel`` (US-1580/L1; US-1630): the format and the exporter of a remaining to commit.
from waterfall.core.estimate.interface.remaining_excel import (
    REMAINING_EXPORTER as REMAINING_EXPORTER,
)
from waterfall.core.estimate.interface.remaining_excel import (
    REMAINING_FORMAT as REMAINING_FORMAT,
)
from waterfall.core.estimate.interface.remaining_excel import (
    RemainingExporter as RemainingExporter,
)
from waterfall.core.estimate.interface.remaining_excel import (
    RemainingFormat as RemainingFormat,
)

# ``remaining_indicators`` (US-1580/L1; US-1600; #3802): the indicators of the remaining to commit,
# the remaining of a revision EP-10 reads, and the coverage of the risks EP-08 answers.
from waterfall.core.estimate.interface.remaining_indicators import (
    NO_COVERAGE as NO_COVERAGE,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    CalculationContext as CalculationContext,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    Coverage as Coverage,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    RemainingIndicators as RemainingIndicators,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    RevisionRemaining as RevisionRemaining,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    SubprojectBalance as SubprojectBalance,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    register_coverage as register_coverage,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    remaining_indicators as remaining_indicators,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    remaining_of_lines as remaining_of_lines,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    remaining_of_revision as remaining_of_revision,
)
from waterfall.core.estimate.interface.remaining_indicators import (
    risk_coverage as risk_coverage,
)
from waterfall.core.estimate.interface.spending import (
    SpendingAsked as SpendingAsked,
)
from waterfall.core.estimate.interface.spending import (
    SpendingCategory as SpendingCategory,
)
from waterfall.core.estimate.interface.spending import (
    SpendingCostType as SpendingCostType,
)
from waterfall.core.estimate.interface.spending import (
    SpendingView as SpendingView,
)

# ``spending`` (US-2050/L1): the projection of spending of a project, by nature, category and month,
# and the parts of the amount of a line by month.
from waterfall.core.estimate.interface.spending import (
    amount_parts as amount_parts,
)
from waterfall.core.estimate.interface.spending import (
    project_spending as project_spending,
)

# ``workload`` (US-1490/L1; US-1520): the workload of an estimate, the planned value.
from waterfall.core.estimate.interface.workload import (
    planned_value as planned_value,
)
from waterfall.core.estimate.interface.workload import (
    workload as workload,
)

# ``keeping`` (US-4180/L1): the change of the activity of a project, its rates kept and proposed.
from waterfall.core.estimate.keeping import (
    ActivityChange as ActivityChange,
)

# ``keeping`` (US-1500/L1): the rates a revision keeps, their copy, proposal and update.
from waterfall.core.estimate.keeping import (
    RateProposal as RateProposal,
)
from waterfall.core.estimate.keeping import (
    RateUpdate as RateUpdate,
)
from waterfall.core.estimate.keeping import (
    close_rates as close_rates,
)
from waterfall.core.estimate.keeping import (
    keep_left_rates as keep_left_rates,
)
from waterfall.core.estimate.keeping import (
    rate_update_offered as rate_update_offered,
)
from waterfall.core.estimate.keeping import (
    seize_revision as seize_revision,
)

# ``loading`` (US-1570/L2): what the loader of the witness describes of a line.
from waterfall.core.estimate.loading import (
    LineLoad as LineLoad,
)

# ``parting`` (US-2040/L2; US-1690/L4; #3802): the parts of a line by month, rounded to sum to its
# total, which the plan of workload, its detail, the projection of spending (US-2050) and the curves
# sum, each task weighed once by a weighing.
from waterfall.core.estimate.parting import (
    Weighing as Weighing,
)
from waterfall.core.estimate.parting import (
    parts_of_cumulated as parts_of_cumulated,
)
from waterfall.core.estimate.parting import (
    remaining_parts as remaining_parts,
)
from waterfall.core.estimate.parting import (
    rounded_parts as rounded_parts,
)
from waterfall.core.estimate.parting import (
    summed_parts as summed_parts,
)
from waterfall.core.estimate.parting import (
    weighing as weighing,
)

# ``pricing`` (US-1690/L1): the rounding to the cent, the only one of an amount, which EP-10 reads.
from waterfall.core.estimate.pricing import (
    round_to_cent as round_to_cent,
)

# ``provisioning`` (US-2570/L1; US-2580/L1): the provision line of a risk, which the risks alone ask
# for and write again (EP-08).
from waterfall.core.estimate.provisioning import (
    ProvisionEntry as ProvisionEntry,
)
from waterfall.core.estimate.provisioning import (
    provision_amount as provision_amount,
)
from waterfall.core.estimate.provisioning import (
    provision_label as provision_label,
)
from waterfall.core.estimate.provisioning import (
    rename_provision as rename_provision,
)
from waterfall.core.estimate.provisioning import (
    rename_provisions as rename_provisions,
)
from waterfall.core.estimate.provisioning import (
    set_provision as set_provision,
)
from waterfall.core.estimate.provisioning import (
    set_provision_bearing as set_provision_bearing,
)

# ``reading`` (US-1490/L3): the lines as ``listNodes`` reads them, and what it filters.
from waterfall.core.estimate.reading import (
    LineFilters as LineFilters,
)
from waterfall.core.estimate.reading import (
    LineView as LineView,
)

# ``reading`` (US-5350): the hours a line counts in a total.
from waterfall.core.estimate.reading import (
    counted_hours as counted_hours,
)

# ``repricing`` (US-1500/L2): a current revision priced again after a rate of the reference.
from waterfall.core.estimate.repricing import (
    reprice_after_rate as reprice_after_rate,
)

# ``severities`` (US-4940): the amount of a differential, by cost type, against its base.
from waterfall.core.estimate.severities import (
    BranchAmount as BranchAmount,
)
from waterfall.core.estimate.severities import (
    TypeGap as TypeGap,
)
from waterfall.core.estimate.severities import (
    amendment_amounts as amendment_amounts,
)

# ``severities`` (US-3070/L3): the gap of an own estimate to its base, the severity (EP-30).
from waterfall.core.estimate.severities import (
    own_estimate_gap as own_estimate_gap,
)

# ``severities`` (US-2570/L1): the gap of an own estimate and the base of the matrix (EP-08).
from waterfall.core.estimate.severities import (
    risk_base as risk_base,
)

# ``spreading`` (US-1520/L1; US-2040/L2; US-4140): the line the planned value is computed on, which
# EP-10 reads; the rounding of the hours and of the amounts, once, from the exact value; the
# calendar of the months, the only one of the back.
from waterfall.core.estimate.spreading import (
    HOURS as HOURS,
)
from waterfall.core.estimate.spreading import (
    MONEY as MONEY,
)
from waterfall.core.estimate.spreading import (
    Month as Month,
)
from waterfall.core.estimate.spreading import (
    Placement as Placement,
)
from waterfall.core.estimate.spreading import (
    PlannedLine as PlannedLine,
)
from waterfall.core.estimate.spreading import (
    Rounding as Rounding,
)
from waterfall.core.estimate.spreading import (
    end_of as end_of,
)
from waterfall.core.estimate.spreading import (
    month_before as month_before,
)
from waterfall.core.estimate.spreading import (
    month_of as month_of,
)
from waterfall.core.estimate.spreading import (
    month_shifted as month_shifted,
)
from waterfall.core.estimate.spreading import (
    months_between as months_between,
)
from waterfall.core.estimate.spreading import (
    spread_by_month as spread_by_month,
)

# ``uniting`` (US-2270; US-2320): what the union of a comparison reads of a node, and gives of it.
from waterfall.core.estimate.uniting import (
    LineAmounts as LineAmounts,
)
from waterfall.core.estimate.uniting import (
    PlacedNode as PlacedNode,
)
from waterfall.core.estimate.uniting import (
    UnitedNode as UnitedNode,
)

# ``uniting`` (US-4730/L1): the union of two structures, pure, which the totals of a comparison
# count.
from waterfall.core.estimate.uniting import (
    unite as unite,
)

# ``workloading`` (US-1520; US-2040/L2): what a plan of workload is asked and gives, and its detail.
from waterfall.core.estimate.workloading import (
    RoleLoad as RoleLoad,
)
from waterfall.core.estimate.workloading import (
    RoleMonth as RoleMonth,
)
from waterfall.core.estimate.workloading import (
    TaskLoad as TaskLoad,
)
from waterfall.core.estimate.workloading import (
    WorkloadAsked as WorkloadAsked,
)
from waterfall.core.estimate.workloading import (
    WorkloadBasis as WorkloadBasis,
)
from waterfall.core.estimate.workloading import (
    WorkloadView as WorkloadView,
)

# The registries the estimate fills.
from waterfall.core.exchanges.interface import register_exporter, register_format
from waterfall.core.planning.interface import (
    register_facet,
    register_open_lines,
    register_zeroed_at,
)
from waterfall.core.projects.interface import EstimateFacts, register_estimate_facts
from waterfall.core.resource_settings.interface import register_idle_task_guard
from waterfall.core.revisions.interface import (
    register_closing,
    register_compose,
    register_designation,
    register_marking,
    register_merge,
    register_prune,
    register_rate_update,
    register_rebase,
    register_tasks_and_lines,
)

# The registrations, once, at the import, each without effect until its story: the facet of the
# lines, whose copy the planning makes with its nodes, the rates of a revision opened with them,
# which the planning's redating of the copy prices them at (US-3070/L6); the rates of a revision
# abandoned deleted after its nodes, in the stage of its content; whether the proposal of the
# rates of a revision presents a category (US-1500/L1); the categories and the subprojects the
# lines employ, and the current revisions a rate of the reference written prices again; what a
# revision keeps at its marking, and the budgeted amounts a designation refreshes (US-1500/L2). The
# remaining to commit (EP-09): the format and the exporter of its workbook (the remaining of the
# review before is written by the copy of the lines since US-2240/L2), each without effect until
# its story (US-1580/L1); the own lines that hold a summary task open, which the planning asks at
# the reading (US-1590/L1), and when they were set to nought, which a summary completed again reads
# (US-1650/L2, #2803). Its part of the merge of a differential, after the planning's (US-2560/L1),
# and of the update of a differential, likewise (US-3050/L3); its part of the pruning of an own
# estimate, what it keeps after the planning's (US-3070/L4); its part of the recomposition of an own
# estimate, the lines laid after the planning's tasks (US-3070/L5). The exporters of the detail of
# the spending projection and of the workload of a project (US-4270/L1).
register_facet("estimate_line", LINE_FACET)
register_tasks_and_lines("lines", revisions_with_lines)
register_rate_update(rate_update_offered)
register_closing("content", close_rates)
register_employment(category_is_employed, reprice_after_rate)
register_marking(keep_images)
register_designation(refresh_budgeted)
register_estimate_facts(
    EstimateFacts(
        subproject_is_cited,
        subproject_is_estimated,
        subproject_estimate_lines,
        forget_subproject,
        roles_employed,
        marked_revision_has_lines,
        reinflate_project,
        hold_revision,
        seize_revision,
        keep_left_rates,
    )
)
register_idle_task_guard(idle_tasks_for_role_calendar)
register_format("estimate", ESTIMATE_FORMAT)
register_exporter("estimate", ESTIMATE_EXPORTER)
register_format("remaining", REMAINING_FORMAT)
register_exporter("remaining", REMAINING_EXPORTER)
register_exporter("spending_detail", SPENDING_DETAIL_EXPORTER)
register_exporter("workload_detail", WORKLOAD_DETAIL_EXPORTER)
register_open_lines(open_lines)
register_zeroed_at(zeroed_lines)
register_merge(merge_lines)
register_rebase(rebase_lines)
register_prune("kept", prune_lines)
register_compose("nodes", compose_lines)
