// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the report of the update of a structure signals something (US-3140, US-4230): the one
 * rule, read by the screens of the client (`rebase-report.tsx`) and by the server, which reads the
 * report for the panel of what depends on the project (`dependents.ts`).
 */
import type { components } from "@/api/generated/schema";

type Report = components["schemas"]["StructureRebaseReport"];

/**
 * Whether the report signals something: a value the structure keeps against the project, or a
 * motive that refuses the update. A report that signals nothing is applied without a question
 * (WF-RIS-0070); the severity it recomputes is not a signal.
 */
export function signals(report: Report): boolean {
  return report.refusals.length > 0 || report.differences.some((one) => one.change === "kept");
}

/** The packets a report of an update is told in: what comes in, what is kept, what refuses. */
export interface Packets {
  /** What the project received and the update carries in: `added`, `updated`, `removed`. */
  readonly received: Report["differences"];
  /** What the branch keeps against the project, `kept`. */
  readonly kept: Report["differences"];
  /** What refuses the update. */
  readonly refusals: Report["refusals"];
}

/** The report put in its three packets, in the order received; an empty packet is empty. */
export function packetsOf(report: Report): Packets {
  return {
    received: report.differences.filter((one) => one.change !== "kept"),
    kept: report.differences.filter((one) => one.change === "kept"),
    refusals: report.refusals,
  };
}

/** The lineages the differences of a report name, which an entry of the branch may be about. */
export function namedLineages(report: Report): ReadonlySet<string> {
  return new Set(report.differences.flatMap((one) => one.lineage_id ?? []));
}

/** What a refusal names in the grid: a task, by its label, and the grid that says what refuses. */
export interface RefusedTask {
  readonly label: string;
  /** `estimate` for a task without a worked hour, whose lines carry its roles; else `planning`. */
  readonly grid: "planning" | "estimate";
  /**
   * Where the task is: `branch`, the differential or the own estimate, which holds its node;
   * `main`, the main structure, for a task it adds and that the branch does not hold yet — named by
   * its lineage alone, with no node (`ProblemImportedTask`, `TASK_WITHOUT_WORKING_HOURS`; #4245).
   */
  readonly in: "branch" | "main";
}

/** An item of a parameter of a refusal that is named by a label, and by its node or its lineage. */
interface NamedTask {
  readonly label: string;
  readonly node_id?: unknown;
  readonly lineage_id?: unknown;
}

/** Whether a value is an object that a refusal names by its label. */
function labelled(value: unknown): value is NamedTask {
  return (
    typeof value === "object" &&
    value !== null &&
    "label" in value &&
    typeof value.label === "string" &&
    value.label !== ""
  );
}

/** The items of a parameter of a refusal that are named by a label, one or several. */
function labelledItems(value: unknown): NamedTask[] {
  return (Array.isArray(value) ? value : [value]).filter(labelled);
}

/**
 * The tasks a refusal of the update names — the loop of links (`cycle`), the link a summary cannot
 * bear (`link`, by its two tasks), the task that carries the project past its horizon (`task`) and
 * the tasks left without a worked hour (`tasks`) —, each once, in the order the server names them:
 * the update is refused for them, and the grid is where they are corrected. A task named by its
 * lineage alone, with no node, is one the main structure adds: it is in the main structure, whose
 * grid the motive leads to, the branch's grid not holding it.
 */
export function refusedTasks(refusal: Report["refusals"][number]): RefusedTask[] {
  const params: Record<string, unknown> = refusal.params ?? {};
  const grid = refusal.code === "TASK_WITHOUT_WORKING_HOURS" ? "estimate" : "planning";
  const named = [params.cycle, params.link, params.task, params.tasks].flatMap(labelledItems);
  const found = new Map<string, RefusedTask>();
  for (const { label, node_id, lineage_id } of named) {
    const main = typeof lineage_id === "string" && typeof node_id !== "string";
    const key = `${main ? "main" : "branch"}/${label}`;
    if (!found.has(key)) {
      found.set(key, { label, grid, in: main ? "main" : "branch" });
    }
  }
  return [...found.values()];
}
