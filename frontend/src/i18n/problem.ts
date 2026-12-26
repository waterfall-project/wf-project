// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The sentence of a refusal, rendered from its code and parameters (WF-ARC-0110): the API
 * sends no text, the catalogue of the reader's language writes it.
 *
 * The code gives the sentence, `errors.<CODE>`; each parameter the contract names and a
 * reader can use adds one, `problemDetails.<param>`, with the value named by the catalogue
 * too — a `missing_permission` by its label, a `missing_condition` by its own, a `state` by its
 * label in the enumeration the envelope names with it (`state_enum`, #413), the object it is the
 * state of named by the sentence, the lines that bear a sub-project (`estimate_lines`) by their
 * numbers and their labels, the roles a nature or a category keeps in labour (`resource_roles`) by
 * their labels and codes, the categories that forbid a change of the type of their nature
 * (`cost_categories`) by theirs, the tasks a write would leave without an hour (`tasks`) by their
 * labels, the projects a calendar would leave a task without hours in (`projects`)
 * by their labels and codes — a project without one by its label alone (WF-PLA-0010) —, the task of
 * a lot and those of its posts a write would move out of its subtree (`work_package_task`,
 * `order_item_tasks`, WF-PLA-0170) by their labels, the lines and the projects beyond a few
 * counted, the notice listing them, the sub-project a line of a started task does not leave
 * (`subproject`, WF-PRJ-0050) by its label, what a line imported is rejected for as the file bears
 * it (`value`, `label` and `tasks`, `wbs_element`, `rows`); a state without its enumeration, or of
 * an enumeration the catalogue does not know, adds nothing. A parameter that names nothing a reader
 * knows — an identifier, a lock version — adds nothing, but why a task would have no working hour:
 * the calendar of its one role, which has no hour, or those of its roles, which never overlap,
 * which every such refusal names itself (`resource_roles`, #768, #1684), or, none given, the
 * default calendar of a task without a line of labour. The parameters several refusals share are
 * typed by the contract (`ProblemParams`), read as they are; the others stay open, their shape
 * checked before they are said. The parameters of a refusal by field (`fields[].params`, convention
 * #293) are read alike, after those of the envelope: the smallest or the largest value a field
 * admits (`minimum`, `maximum`) is said with the refusal, and a form says the refusal of each field
 * at the field, by the same sentence (`problemMessage` of the field's code and parameters); the day
 * a date entered falls on without a working hour, and the working day that follows (`date`,
 * `next_working_day`), are written as days of the week in the language of the reader — the server
 * names them, the front computes nothing. The decoder of the envelope (`src/api/problem.ts`)
 * classes a refusal by its status, and the notice of its outcome (`OutcomeNotice`) writes it with
 * this sentence.
 */
import { createTranslator } from "next-intl";

import type { components } from "@/api/generated/schema";

import type { Catalogue } from "./catalogues";
import { formatConjunction, formatDecimal, formatPlanningDay, isPlanningDate } from "./format";
import type { Locale } from "./locale";

/**
 * What the sentence is made of: the code of the envelope, its parameters, and those of its refusals
 * by field — a refusal by field is itself a code and its parameters.
 */
export type ProblemText = Pick<components["schemas"]["Problem"], "code" | "params"> & {
  readonly fields?:
    | readonly (Pick<components["schemas"]["FieldProblem"], "params"> &
        Partial<Pick<components["schemas"]["FieldProblem"], "pointer" | "code">>)[]
    | undefined;
};

/** The language to write in, its catalogue, and the names of the objects the screen read. */
export interface ProblemLanguage {
  readonly locale: Locale;
  readonly messages: Catalogue;
  /**
   * The names of the objects the screen read, by identifier: what names the objects a refusal gives
   * by their identifiers alone; none, and they are left unnamed.
   */
  readonly names?: Readonly<Record<string, string>> | undefined;
}

/** Name a code a parameter carries — `users.write`, `revision_draft` — by its label. */
type Label = (list: string, value: unknown) => string | undefined;

/** The sentence of a parameter, `problemDetails.<param>`, and the values it is written with. */
type Detail = readonly [
  keyof Catalogue["problemDetails"],
  Readonly<Record<string, string | number>>,
];

/** Write a sentence of `problemDetails` with its values: a part a reader names a value by. */
export type Say = (key: Detail[0], values: Detail[1]) => string;

/**
 * The parameters of a refusal (`ProblemParams`): those several refusals share typed by the
 * contract, the others open, which a reader checks the shape of before it says them.
 */
type Params = components["schemas"]["ProblemParams"];

/** Read one parameter of the envelope: its sentence, or `undefined` when it has nothing to say. */
type Reader = (
  params: Readonly<Params>,
  label: Label,
  locale: Locale,
  say: Say,
  names: Readonly<Record<string, string>>,
  /** The pointer of the field the parameters belong to; none for those of the envelope. */
  pointer?: string,
) => Detail | undefined;

/** A line of an estimate a refusal names (`estimate_lines`): its number and its label. */
export type NamedLine = Pick<components["schemas"]["ProblemEstimateLine"], "row_number" | "label">;

/**
 * How many lines — or projects — a refusal names in its sentence; beyond, the sentence counts them,
 * and the notice of the refusal lists them under it (`namedLines`, `namedProjects`).
 */
export const LINES_IN_SENTENCE = 5;

/** The name of a line a refusal names, by its number — as the grid shows it — and its label. */
export function lineName({ row_number, label }: NamedLine, say: Say): string {
  return say("estimateLine", { row: String(row_number), label });
}

/**
 * The lines the parameters of a refusal name (`estimate_lines`), each by its number in its whole
 * structure and its label, in the order of the server.
 */
export function namedLines(params: Readonly<Params> | undefined): readonly NamedLine[] {
  return params?.estimate_lines ?? [];
}

/** A list of names joined as the language of the reader joins them: « a, b et c ». */
function conjunction(names: readonly string[], locale: Locale): string {
  return formatConjunction(names, locale);
}

/** The items of a list a parameter holds that have the shape given; none for any other value. */
function itemsOf<T>(value: unknown, shaped: (item: unknown) => item is T): T[] {
  return (Array.isArray(value) ? value : []).filter(shaped);
}

/** A project a refusal names by its label and its code, null for one without (`projects`). */
export type NamedProject = components["schemas"]["ProblemProject"];

/**
 * Whether a value is an object a refusal names by its label: a task of a parameter the contract
 * leaves open (`work_package_task`, `order_item_tasks`, `cycle` ; EP-14/L42s).
 */
function isLabelled(value: unknown): value is { readonly label: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    "label" in value &&
    typeof value.label === "string"
  );
}

/**
 * Whether a task a refusal names comes with its row in the block a paste wrote (`row`, an integer
 * counted from zero, `PROJECT_HORIZON_EXCEEDED` of `applyPaste`, #3624); absent elsewhere.
 */
function isPastedRow(value: object): value is { readonly row: number } {
  return (
    "row" in value && typeof value.row === "number" && Number.isInteger(value.row) && value.row >= 0
  );
}

/** Whether a value is an object a refusal names by its code and its label (`cost_categories`). */
function isCoded(value: unknown): value is { readonly code: string; readonly label: string } {
  return isLabelled(value) && "code" in value && typeof value.code === "string";
}

/** The projects the parameters of a refusal name (`projects`), in the order of the server. */
export function namedProjects(params: Readonly<Params> | undefined): readonly NamedProject[] {
  return params?.projects ?? [];
}

/** The name of a project a refusal names: its label and its code, its label alone without one. */
export function projectName({ project_label, project_code }: NamedProject, say: Say): string {
  return project_code === null
    ? project_label
    : say("codedName", { code: project_code, label: project_label });
}

/**
 * A condition a refusal names missing (`missing_condition`), typed by the contract (US-4500); a
 * value off the wire outside the enumeration is found in no table below, which own their keys.
 */
type Condition = components["schemas"]["CommandCondition"];

/** An enumeration of the contract a refused state is a value of (`Problem.params.state_enum`). */
type StateEnumeration = components["schemas"]["StateEnumeration"];

/**
 * How a refused state is told, by its enumeration: the list of the catalogue that labels its
 * values, and the sentence that names the object it is the state of. An enumeration the contract
 * adds is a key the types ask for here.
 */
const STATES: Readonly<Record<StateEnumeration, { list: string; detail: Detail[0] }>> = {
  ProjectState: { list: "enums.ProjectState", detail: "projectState" },
};

/**
 * The conditions a nature or a category misses while roles keep it in labour (`resource_roles`,
 * WF-REF-0030, WF-REF-0040), and the object the roles are to be attached away from.
 */
const KEPT_IN_LABOUR: Readonly<Partial<Record<Condition, "cost_type" | "cost_category">>> = {
  cost_type_without_role: "cost_type",
  cost_category_without_role: "cost_category",
};

/**
 * The conditions a deactivation misses while active roles carry what it deactivates
 * (`resource_roles`, WF-REF-0010, US-4100), and the object the roles are to be moved away from.
 */
const CARRIED_BY_ACTIVE_ROLES: Readonly<
  Partial<Record<Condition, "cost_type" | "cost_category" | "calendar">>
> = {
  cost_type_without_active_role: "cost_type",
  cost_category_without_active_role: "cost_category",
  calendar_without_active_role: "calendar",
};

/**
 * The conditions a refusal names for facts it states — a project terminal, a revision marked
 * (`STATE_FORBIDS_OPERATION`, US-0702/L1), an account the identity provider no longer knows, whose
 * link or email it refuses (US-4380) —, said as those facts rather than as a condition unmet.
 */
const SETTLED: Readonly<
  Partial<
    Record<Condition, "project_terminal" | "revision_marked" | "unknown_to_identity_provider">
  >
> = {
  project_not_terminal: "project_terminal",
  revision_draft: "revision_marked",
  known_to_identity_provider: "unknown_to_identity_provider",
};

/** The field of the planning start date of a structure, judged on the default calendar. */
const STRUCTURE_START = "/planning_start_on";

/** The colours of the task tree of a project, in the preferences of the account. */
const TREE_COLOURS = /^\/task_trees\/[^/]+\/colors$/;

/** The parameters of the envelope a reader is told about, in the order they are told. */
const DETAILS: readonly Reader[] = [
  ({ missing_permission }, label) => {
    const permission = label("permissions", missing_permission);
    return permission === undefined ? undefined : ["missing_permission", { permission }];
  },
  // A project terminal and a revision marked, which no longer change, and an account the identity
  // provider no longer knows, are said as the facts they are (WF-CYC-0100, WF-DAT-0020, US-0702/L1,
  // US-4380); any other condition by its label.
  ({ missing_condition }, label) => {
    const settled =
      missing_condition !== undefined && Object.hasOwn(SETTLED, missing_condition)
        ? SETTLED[missing_condition]
        : undefined;
    if (settled !== undefined) {
      return [settled, {}];
    }
    const condition = label("enums.CommandCondition", missing_condition);
    return condition === undefined ? undefined : ["missing_condition", { condition }];
  },
  ({ missing_prerequisites }, label, locale) => {
    const items = Array.isArray(missing_prerequisites) ? missing_prerequisites : [];
    const named = items.map((item) => label("enums.ReferenceReadiness.missing", item));
    const known = named.filter((item) => item !== undefined);
    const list = conjunction(known, locale);
    return known.length === 0 ? undefined : ["missing_prerequisites", { prerequisites: list }];
  },
  // The lines that bear a sub-project its deletion is refused for, each by its number in its whole
  // structure — as the grid shows it, never grouped — and its label (EP-14/L42q); beyond a few,
  // counted, the notice listing them.
  (params, _label, locale, say) => {
    const lines = namedLines(params);
    if (lines.length > LINES_IN_SENTENCE) {
      return ["estimate_lines_listed", { count: lines.length }];
    }
    const named = lines.map((line) => lineName(line, say));
    return named.length === 0
      ? undefined
      : ["estimate_lines", { lines: conjunction(named, locale) }];
  },
  // The roles that keep a nature or a category in labour, to attach first to another category of
  // labour — outside the nature, for a nature — (WF-REF-0030, WF-REF-0040, WF-IHM-0090).
  ({ resource_roles = [], missing_condition }, _label, locale, say) => {
    const of =
      missing_condition !== undefined && Object.hasOwn(KEPT_IN_LABOUR, missing_condition)
        ? KEPT_IN_LABOUR[missing_condition]
        : undefined;
    const named = resource_roles.map(({ code, label }) => say("codedName", { code, label }));
    return of === undefined || named.length === 0
      ? undefined
      : ["resource_roles", { roles: conjunction(named, locale), of }];
  },
  // The active roles that carry what a deactivation would deactivate, each by its code and its
  // label, to be deactivated or attached elsewhere first (WF-REF-0010, US-4100).
  ({ resource_roles = [], missing_condition }, _label, locale, say) => {
    const of =
      missing_condition !== undefined && Object.hasOwn(CARRIED_BY_ACTIVE_ROLES, missing_condition)
        ? CARRIED_BY_ACTIVE_ROLES[missing_condition]
        : undefined;
    const named = resource_roles.map(({ code, label }) => say("codedName", { code, label }));
    return of === undefined || named.length === 0
      ? undefined
      : ["resource_roles_active", { roles: conjunction(named, locale), of }];
  },
  // Why a task would have no working hour (WF-PLA-0010): the roles whose calendars never overlap,
  // each by its code and its label (`resource_roles`, #768, #1684); none, the default calendar of a
  // task without a line of labour.
  ({ resource_roles, missing_condition }, _label, locale, say) => {
    if (resource_roles === undefined || missing_condition !== undefined) {
      return undefined;
    }
    const roles = resource_roles.map(({ code, label }) => say("codedName", { code, label }));
    return roles.length === 0
      ? ["resource_roles_calendar_none", {}]
      : ["resource_roles_calendar", { roles: conjunction(roles, locale), count: roles.length }];
  },
  // The categories of a nature that a change of its type is refused for — those employed, or those
  // that bear an hourly rate —, each by its label and its code, to attach first to another nature
  // of the same type (`cost_type_unused`, `cost_type_unrated`, WF-REF-0030, WF-IHM-0090).
  ({ cost_categories }, _label, locale, say) => {
    const named = itemsOf(cost_categories, isCoded).map(({ code, label }) =>
      say("codedName", { code, label }),
    );
    return named.length === 0
      ? undefined
      : ["cost_categories", { categories: conjunction(named, locale), count: named.length }];
  },
  // The tasks a write would leave without a working hour, each by its label (`tasks`,
  // `TASK_WITHOUT_WORKING_HOURS`, WF-PLA-0010, #779); the tasks that share a label read in a file
  // are said with it (`ambiguous_label`).
  ({ tasks, label }, _label, locale, say) => {
    const named =
      typeof label === "string"
        ? []
        : itemsOf(tasks, isLabelled).map((task) => say("taskName", { label: task.label }));
    return named.length === 0
      ? undefined
      : ["tasks", { tasks: conjunction(named, locale), count: named.length }];
  },
  // Each project by its label and its code, by its label alone without one (WF-PLA-0010); beyond a
  // few, counted, the notice listing them.
  (params, _label, locale, say) => {
    const projects = namedProjects(params);
    if (projects.length > LINES_IN_SENTENCE) {
      return ["projects_listed", { count: projects.length }];
    }
    const named = projects.map((project) => projectName(project, say));
    return named.length === 0 ? undefined : ["projects", { projects: conjunction(named, locale) }];
  },
  // The task of a lot and those of its posts a write would move out of its subtree, by their labels
  // (WF-PLA-0170, WF-IHM-0080).
  ({ work_package_task }, _label, _locale, say) =>
    isLabelled(work_package_task)
      ? ["work_package_task", { task: say("taskName", { label: work_package_task.label }) }]
      : undefined,
  ({ order_item_tasks }, _label, locale, say) => {
    const named = itemsOf(order_item_tasks, isLabelled).map(({ label }) =>
      say("taskName", { label }),
    );
    return named.length === 0
      ? undefined
      : ["order_item_tasks", { tasks: conjunction(named, locale), count: named.length }];
  },
  // The tasks of the loop that links entered would close, each by its label, in the order of the
  // links (`LINK_CYCLE`, WF-PLA-0030): the reason is named to the one who entered them.
  ({ cycle }, _label, locale, say) => {
    const named = itemsOf(cycle, isLabelled).map(({ label }) => say("taskName", { label }));
    return named.length === 0 ? undefined : ["cycle", { tasks: conjunction(named, locale) }];
  },
  // The subordinates a summary task takes the value sent from — its state, its dates —, named as
  // the screen read them, counted otherwise (`subordinate_node_ids`, `SUMMARY_TASK_DERIVED`,
  // WF-PLA-0040, WF-IHM-0030).
  ({ subordinate_node_ids }, _label, locale, say, names) => {
    const ids = subordinate_node_ids ?? [];
    const named = ids.map((id) => names[id]).filter((name) => name !== undefined);
    if (ids.length === 0) {
      return undefined;
    }
    return named.length === ids.length
      ? [
          "subordinates",
          {
            tasks: conjunction(
              named.map((name) => say("taskName", { label: name })),
              locale,
            ),
            count: ids.length,
          },
        ]
      : ["subordinates_unnamed", { count: ids.length }];
  },
  // The categories of labour without an hourly rate for the year of reference of the revision, each
  // by its label and the year (`missing_rates`, `HOURLY_RATE_MISSING`, WF-DEV-0010).
  ({ missing_rates = [] }, _label, locale, say) => {
    const named = missing_rates.map(({ label, year }) =>
      label === null ? say("missingRateYear", { year }) : say("missingRate", { label, year }),
    );
    return named.length === 0
      ? undefined
      : ["missing_rates", { categories: conjunction(named, locale), count: named.length }];
  },
  // The risks whose line of provision would have no task left to stand on, each by its label
  // (`risks`: `at_least_one_task`, `PROVISION_WITHOUT_TASK` #4011, `line_not_provision` #4007;
  // WF-RIS-0010).
  ({ risks = [] }, _label, locale, say) => {
    const named = risks.map(({ label }) => say("riskName", { label }));
    return named.length === 0
      ? undefined
      : ["risks", { risks: conjunction(named, locale), count: named.length }];
  },
  // The two tasks of a link a summary cannot bear to one of its subordinates, the summary first,
  // each by its label (`LINK_FORBIDDEN`, WF-PLA-0030, #1582).
  ({ link }, _label, locale, say) => {
    const named = itemsOf(link, isLabelled).map(({ label }) => say("taskName", { label }));
    return named.length === 0 ? undefined : ["link", { tasks: conjunction(named, locale) }];
  },
  // The task a write or a merge that would carry the project past the fifteen years it may last is
  // refused for, by its label (`PROJECT_HORIZON_EXCEEDED`, WF-PLA-0150, #788): the contract says
  // only « the task concerned », which is not always the one that ends the project. A paste adds
  // its row in the block: the contract counts it from zero, the reader reads it from one.
  ({ task }, _label, _locale, say) => {
    if (!isLabelled(task)) {
      return undefined;
    }
    const named = say("taskName", { label: task.label });
    return isPastedRow(task)
      ? ["horizon_task_row", { task: named, row: task.row + 1 }]
      : ["horizon_task", { task: named }];
  },
  // The day a date entered falls on without an hour worked, and the working day that follows, both
  // given by the server and written in the language of the reader (`NON_WORKING_DAY`, WF-PLA-0020).
  // The planning start date of a structure (`/planning_start_on`) is judged on the default
  // calendar, no task being concerned: its refusal says so.
  ({ date, next_working_day }, _label, locale, _say, _names, pointer) =>
    typeof date === "string" &&
    typeof next_working_day === "string" &&
    isPlanningDate(date) &&
    isPlanningDate(next_working_day)
      ? [
          pointer === STRUCTURE_START ? "non_working_day_structure" : "non_working_day",
          {
            date: formatPlanningDay(date, locale),
            next: formatPlanningDay(next_working_day, locale),
          },
        ]
      : undefined,
  // The dates a summary task takes from its subordinates, given by the server and written in the
  // language of the reader (`SUMMARY_TASK_DERIVED`, WF-PLA-0040): what an import corrects of the
  // summary task a file holds in manual mode.
  ({ start, finish }, _label, locale) =>
    typeof start === "string" &&
    typeof finish === "string" &&
    isPlanningDate(start) &&
    isPlanningDate(finish)
      ? [
          "summary_dates",
          { start: formatPlanningDay(start, locale), finish: formatPlanningDay(finish, locale) },
        ]
      : undefined,
  // The sub-project a line of a started task does not leave, because it received actual costs, by
  // its label (`SUBPROJECT_HAS_ACTUAL_COSTS`, WF-PRJ-0050, #1066).
  ({ subproject }) =>
    subproject === undefined ? undefined : ["subproject", { label: subproject.label }],
  // What a line of a file imported is rejected for, named as the file bears it: the value it holds
  // that no object has (`UNKNOWN_TASK`, `UNKNOWN_RESOURCE_ROLE`, `UNKNOWN_SUBPROJECT`, `value`) —
  // for a sheet of the remaining to commit, the code read at its head, which the user declares,
  // and the sheet, where he finds the line (`subproject_code`, absent when the head has none,
  // WF-INTF-0120, #4898) —, the label that several tasks share, with those tasks
  // (`AMBIGUOUS_TASK_LABEL`, `label`, `tasks`, WF-INTF-0120), the element of work breakdown read
  // whole (`WBS_ELEMENT_OUTSIDE_PROJECT`, WF-CRE-0020), and the ranks of the other lines of the
  // same document and item (`DUPLICATE_COST_LINE`, `rows`, WF-INTF-0080).
  ({ value, subproject_code }) => {
    if (typeof value !== "string") {
      return undefined;
    }
    return typeof subproject_code === "string" && subproject_code !== ""
      ? ["unknown_subproject_code", { sheet: value, code: subproject_code }]
      : ["unknown_value", { value }];
  },
  ({ label, tasks }, _label, locale, say) => {
    const named = itemsOf(tasks, isLabelled).map((task) => say("taskName", { label: task.label }));
    return typeof label === "string" && named.length > 0
      ? ["ambiguous_label", { label, tasks: conjunction(named, locale) }]
      : undefined;
  },
  ({ wbs_element }) =>
    typeof wbs_element === "string" ? ["wbs_element", { element: wbs_element }] : undefined,
  ({ rows }, _label, locale) => {
    const ranks = itemsOf(rows, (row): row is number => typeof row === "number");
    return ranks.length === 0
      ? undefined
      : ["duplicate_rows", { count: ranks.length, rows: conjunction(ranks.map(String), locale) }];
  },
  ({ state, state_enum }, label) => {
    const told =
      typeof state_enum === "string" && Object.hasOwn(STATES, state_enum)
        ? STATES[state_enum]
        : undefined;
    const named = told === undefined ? undefined : label(told.list, state);
    return told === undefined || named === undefined ? undefined : [told.detail, { state: named }];
  },
  ({ max_columns }) =>
    typeof max_columns === "number" ? ["max_columns", { max_columns }] : undefined,
  ({ minimum }, _label, locale) => bound("minimum", minimum, locale),
  // The ceiling of the deposits of an import, whose condition already says « fewer than twenty »:
  // told as what it bounds, not as a value (`pending_uploads_below_limit`, US-3240, #4854).
  ({ maximum, missing_condition }, _label, locale) =>
    missing_condition === "pending_uploads_below_limit"
      ? bound("maximum", maximum, locale, "pendingUploadsMaximum")
      : bound("maximum", maximum, locale),
  // The most tasks a tree keeps a colour for, judged by the service once it has withdrawn those of
  // the tasks gone (`VALUE_TOO_LONG` on the colours of the tree, WF-PLA-0110, US-5500). A key too
  // long is refused on the same pointer: the tree, whose keys are lineages, never sends one.
  ({ max_length }, _label, _locale, _say, _names, pointer) =>
    typeof max_length === "number" && pointer !== undefined && TREE_COLOURS.test(pointer)
      ? ["task_tree_colors", { count: max_length }]
      : undefined,
  ({ component }, label) => {
    const name = label("enums.PlatformComponent", component);
    return name === undefined ? undefined : ["component", { component: name }];
  },
  // Why a restore test failed or did not take place in time (`RESTORE_TEST_FAILED`, US-5090,
  // WF-EXP-0060), each reason by its label, in the order the test met them.
  ({ reasons }, label, locale) => {
    const named = itemsOf(
      reasons,
      (reason): reason is string => typeof reason === "string",
    ).flatMap((reason) => label("enums.RestoreTestReason", reason) ?? []);
    return named.length === 0
      ? undefined
      : ["restore_test_reasons", { count: named.length, reasons: conjunction(named, locale) }];
  },
  ({ expected_format }, label) => {
    const format = label("enums.ExchangeKind", expected_format);
    return format === undefined ? undefined : ["expected_format", { format }];
  },
  ({ expected_version }) =>
    typeof expected_version === "string"
      ? ["expected_version", { version: expected_version }]
      : undefined,
  // The columns of an extraction of actual costs the correspondence leaves without a label
  // (`STATE_FORBIDS_OPERATION`, `actual_cost_mapping_complete`, WF-REF-0190), each by its name.
  ({ columns = [], missing_condition }, label) => {
    if (missing_condition !== "actual_cost_mapping_complete") {
      return undefined;
    }
    const named = columns.flatMap((column) => label("enums.ActualCostSourceColumn", column) ?? []);
    return named.length === 0
      ? undefined
      : ["columns", { count: named.length, columns: named.join(", ") }];
  },
  // The columns required that a file of actual costs lacks, each with the labels the correspondence
  // declares for it (`FILE_FORMAT_UNREADABLE`, WF-REF-0190, WF-INTF-0070).
  ({ missing_columns = [] }, label, locale, say) => {
    const named = missing_columns.flatMap((missing) => {
      // An estimate or a remaining to commit: the header as the format writes it, and its sheet.
      if (missing.header !== undefined) {
        return [
          missing.sheet === undefined
            ? say("declaredLabel", { label: missing.header })
            : say("missingHeader", { header: missing.header, sheet: missing.sheet }),
        ];
      }
      const { column, labels = [] } = missing;
      const name = column === undefined ? undefined : label("enums.ActualCostSourceColumn", column);
      if (name === undefined) {
        return [];
      }
      const declared = labels.map((each) => say("declaredLabel", { label: each }));
      return declared.length === 0
        ? [name]
        : [
            say("missingColumn", {
              column: name,
              count: declared.length,
              labels: conjunction(declared, locale),
            }),
          ];
    });
    return named.length === 0
      ? undefined
      : ["missing_columns", { count: named.length, columns: conjunction(named, locale) }];
  },
];

/**
 * What a refusal of a code says of its own parameters, beyond those every refusal shares: the
 * object an undo or a redo would take back from a later change, by the label the refusal gives it
 * (`UNDO_CONFLICT`, `conflicting_object_label`, WF-IHM-0110) — the same parameter names, under
 * `ALREADY_EXISTS`, the holder of a value, which the form says at its field.
 */
const OWN: Readonly<
  Partial<
    Record<ProblemText["code"], (params: Readonly<Params>, locale: Locale) => Detail | undefined>
  >
> = {
  // The amount a line of a remaining to commit carries in the file and the one the import writes
  // (`AMOUNT_ROUNDED`, `ImportSignal`, WF-INTF-0120), both as the contract gives them.
  AMOUNT_ROUNDED: ({ typed_amount, written_amount }, locale) =>
    typeof typed_amount === "string" &&
    DECIMAL.test(typed_amount) &&
    typeof written_amount === "string" &&
    DECIMAL.test(written_amount)
      ? [
          "amount_rounded",
          {
            typed: formatDecimal(typed_amount, locale),
            written: formatDecimal(written_amount, locale),
          },
        ]
      : undefined,
  UNDO_CONFLICT: ({ conflicting_object_label: label }) =>
    typeof label === "string" && label !== "" ? ["conflicting_object", { label }] : undefined,
};

/** A decimal of the contract — `Decimal`, `Money` —, which a bound may be written in. */
const DECIMAL = /^-?\d+(\.\d+)?$/;

/**
 * The sentence of a bound a value crosses (`minimum`, `maximum`): a number, or a decimal or an
 * amount of the contract written in the language of the reader; nothing for any other value — a
 * date, which the filter of a period says by itself.
 */
function bound(
  key: "minimum" | "maximum",
  value: unknown,
  locale: Locale,
  sentence: "pendingUploadsMaximum" | typeof key = key,
): Detail | undefined {
  if (typeof value === "number") {
    return [sentence, { [key]: value }];
  }
  return typeof value === "string" && DECIMAL.test(value)
    ? [sentence, { [key]: formatDecimal(value, locale) }]
    : undefined;
}

/** Whether a value is a node of the catalogue that holds others. */
function isList(node: unknown): node is Readonly<Record<string, unknown>> {
  return typeof node === "object" && node !== null;
}

/**
 * The label a list of the catalogue gives a code: `users.write` under `permissions` is
 * `permissions.users.write`. The code comes from the envelope, which the types cannot know,
 * so the catalogue is walked rather than typed; a label is plain text, with no argument.
 */
function labelIn(messages: Catalogue): Label {
  return (list, value) => {
    if (typeof value !== "string") {
      return undefined;
    }
    let node: unknown = messages;
    for (const part of [...list.split("."), ...value.split(".")]) {
      node = isList(node) && Object.hasOwn(node, part) ? node[part] : undefined;
    }
    return typeof node === "string" ? node : undefined;
  };
}

/**
 * The codes of the other reasons a refusal gives for the field it was reduced to (`byField`,
 * #1533): the fields that point where the field of its own code points, with another code, once
 * each. None for an envelope that was not reduced to a field's code.
 */
function furtherReasons({ code, fields = [] }: ProblemText): readonly ProblemText["code"][] {
  const own = fields.find((field) => field.code === code);
  const others = fields.flatMap((field) =>
    field.code !== undefined && field.code !== code && field.pointer === own?.pointer
      ? [field.code]
      : [],
  );
  return own === undefined ? [] : [...new Set(others)];
}

/** Render a refusal of the API as a sentence in the reader's language. */
export function problemMessage(
  problem: ProblemText,
  { locale, messages, names = {} }: ProblemLanguage,
): string {
  const t = createTranslator({ locale, messages });
  const label = labelIn(messages);
  const say: Say = (key, values) => t(`problemDetails.${key}`, values);
  const every = [
    { params: problem.params ?? {}, pointer: undefined },
    ...(problem.fields ?? []).map((field) => ({
      params: field.params ?? {},
      pointer: field.pointer,
    })),
  ];
  const own = OWN[problem.code]?.(problem.params ?? {}, locale);
  const details = [
    ...every.flatMap(({ params, pointer }) =>
      DETAILS.map((detail) => detail(params, label, locale, say, names, pointer)),
    ),
    own,
  ]
    .filter((detail) => detail !== undefined)
    .map(([key, values]) => say(key, values));
  return [
    t(`errors.${problem.code}`),
    ...furtherReasons(problem).map((code) => t(`errors.${code}`)),
    ...details,
  ].join(" ");
}
