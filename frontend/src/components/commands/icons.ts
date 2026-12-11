// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The icon of each command of a project and of a revision, a form of Lucide shown before its
 * name (charter, guide « Charte graphique »). Tables typed on the commands of the contract: a
 * command the contract adds has no icon until it is given one here, and the typing says so.
 * `commandIcon` draws one, hidden from a screen reader beside the name of the command.
 */
import {
  Ban,
  Calculator,
  CalendarRange,
  CircleCheckBig,
  CircleX,
  FileDown,
  FileUp,
  FlagTriangleRight,
  GitBranchPlus,
  GitMerge,
  Hourglass,
  ListTree,
  ListX,
  type LucideIcon,
  Milestone,
  Pencil,
  Percent,
  RefreshCw,
  ShieldAlert,
  ShieldPlus,
  Stamp,
  Star,
  UserPlus,
  Workflow,
  Wrench,
} from "lucide-react";

import { createElement, type ReactElement } from "react";

import type { components } from "@/api/generated/schema";

/** The icon of each command of a project. */
export const PROJECT_COMMAND_ICONS: Readonly<
  Record<components["schemas"]["ProjectCommand"], LucideIcon>
> = {
  update: Pencil,
  // The win probability, a rate the project freezes from in progress (EP-14/L42i).
  update_win_probability: Percent,
  // The work breakdown, entered whole, which waits for a background task (EP-14/L42s): the
  // icon of a tree of items, as its grid.
  update_work_breakdown: ListTree,
  manage_contributors: UserPlus,
  // The timelines of the project, which show its milestones and tasks inscribed (EP-14/L42k).
  manage_timelines: Milestone,
  create_revision: GitBranchPlus,
  // The skeleton of a project without revision, which opens it first: the icon of the revision's.
  generate_skeleton: Workflow,
  complete: CircleCheckBig,
  lose: CircleX,
  abandon: Ban,
  edit_risks: ShieldAlert,
  // The declaration of a risk, which a main structure without task forbids (EP-14/L42s).
  declare_risk: ShieldPlus,
  declare_risk_occurrence: FlagTriangleRight,
  import_actual_costs: FileUp,
  exclude_cost_lines: ListX,
  // An import of a kind: the icon of the command that modifies the same content.
  import_planning: CalendarRange,
  import_estimate: Calculator,
  import_remaining: Hourglass,
};

/** The icon of each command of a revision. */
export const REVISION_COMMAND_ICONS: Readonly<
  Record<components["schemas"]["RevisionCommand"], LucideIcon>
> = {
  edit_planning: CalendarRange,
  // The skeleton the work breakdown generates, a structure of tasks drawn at once (EP-14/L42k).
  generate_skeleton: Workflow,
  edit_estimate: Calculator,
  edit_remaining: Hourglass,
  edit_risks: ShieldAlert,
  declare_risk: ShieldPlus,
  // The application of the rate update the revision is offered (EP-16/US-0640).
  apply_rate_update: RefreshCw,
  create_structure: ListTree,
  merge_structure: GitMerge,
  mark: Stamp,
  designate_reference: Star,
  abandon: Ban,
  // The exports, which the screen of the exchanges offers in one request, share its icon.
  export_planning: FileDown,
  export_estimate: FileDown,
  export_remaining: FileDown,
  export_task_tree_image: FileDown,
};

/** The icon of the commands of a structure that a button of the screen carries (US-2640). */
export const STRUCTURE_COMMAND_ICONS: Readonly<
  Record<
    Extract<components["schemas"]["StructureCommand"], "delete" | "rebase" | "recompose">,
    LucideIcon
  >
> = {
  delete: Ban,
  rebase: RefreshCw,
  recompose: Wrench,
};

/** The icon of a command, drawn before its name and hidden from a screen reader. */
export function commandIcon(icon: LucideIcon): ReactElement {
  return createElement(icon, { "aria-hidden": true });
}
