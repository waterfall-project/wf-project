// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the screen of the imports and exports offers, which both its server and its client parts
 * read: the import and the export of each kind of file, as the server offers its command
 * (WF-IHM-0090); and the address of the report of an import.
 *
 * An import is a command of the project — `import_planning`, `import_estimate`,
 * `import_remaining`, `import_actual_costs` —, offered with or without a current revision, which
 * the import writes into or creates (WF-INTF-0090); an export, a command of the revision it reads
 * — `export_planning`, `export_estimate`, `export_remaining`, `export_task_tree_image`. The front
 * deduces nothing from a permission, nor from the entry of the revision. The three monthly
 * breakdown tables (`spending_detail`, `workload_detail`, `portfolio_workload_detail`) are not
 * among these commands: their own screens export them (US-4270).
 */
import type { components } from "@/api/generated/schema";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import type { Project } from "@/components/context/reading";
import type { Revision } from "@/components/context/read-only";
import { CONTRACT_ADDRESS, OFFSET } from "@/components/grid/query";
import type { PagedList } from "@/navigation/pages";

type ExchangeKind = components["schemas"]["ExchangeKind"];
/** Every kind of export, the monthly breakdown tables included (US-4270). */
export type ExportKind = components["schemas"]["ExportKind"];
/**
 * The kinds of file the screen of the imports and exports makes. The monthly breakdown tables
 * (`spending_detail`, `workload_detail`, `portfolio_workload_detail`) are exported from their own
 * screens (US-4270), not from this one.
 */
export type FileExportKind = Exclude<
  components["schemas"]["ExportRequest"]["kind"],
  "spending_detail" | "workload_detail" | "portfolio_workload_detail"
>;
type ProjectCommand = components["schemas"]["ProjectCommand"];
type RevisionCommand = components["schemas"]["RevisionCommand"];

/** The kinds of file an import reads, in the order of the flows (FLX-01 to FLX-07). */
export const EXCHANGE_KINDS: readonly ExchangeKind[] = [
  "ms_project_schedule",
  "estimate",
  "remaining",
  "actual_costs",
];

/** The kinds of file an export makes, in the order of the contract. */
export const EXPORT_KINDS: readonly FileExportKind[] = [
  "ms_project_schedule",
  "estimate",
  "remaining",
  "task_tree_image",
];

/**
 * The exports of each nature of file, which its import and these make the screen of the nature
 * (US-4260): the planning, with the image of its tree; the estimate; the remaining to commit; the
 * actual costs, which no export makes.
 */
export const EXPORTS_OF: Readonly<Record<ExchangeKind, readonly FileExportKind[]>> = {
  ms_project_schedule: ["ms_project_schedule", "task_tree_image"],
  estimate: ["estimate"],
  remaining: ["remaining"],
  actual_costs: [],
};

/** The parameter of the address that names the nature of file the screen presents (US-4260). */
export const KIND_PARAMETER = "kind";

/** Whether a text names a nature of file. */
export function isExchangeKind(value: string | null | undefined): value is ExchangeKind {
  return (EXCHANGE_KINDS as readonly (string | null | undefined)[]).includes(value);
}

/** The command of the project that imports each kind of file. */
export const IMPORT_COMMAND: Readonly<
  Record<
    ExchangeKind,
    Extract<
      ProjectCommand,
      "import_planning" | "import_estimate" | "import_remaining" | "import_actual_costs"
    >
  >
> = {
  ms_project_schedule: "import_planning",
  estimate: "import_estimate",
  remaining: "import_remaining",
  actual_costs: "import_actual_costs",
};

/** The command of the revision that exports each kind of file. */
const EXPORT_COMMAND: Readonly<Record<FileExportKind, RevisionCommand>> = {
  ms_project_schedule: "export_planning",
  estimate: "export_estimate",
  remaining: "export_remaining",
  task_tree_image: "export_task_tree_image",
};

/**
 * What the correspondence of the extraction of the actual costs lacks, which the import of actual
 * costs unavailable says (WF-REF-0190): the columns required without a label, and the way to the
 * page of the correspondence, for a session that may read it.
 */
export interface MappingGap {
  readonly columns: readonly components["schemas"]["ActualCostSourceColumn"][];
  readonly href: string;
}

/** The import of each kind, as the server offers it; `undefined` where it is not offered. */
export type ImportOffers = Readonly<Record<ExchangeKind, CommandOffer | undefined>>;

/** The export of each kind, as the server offers it; `undefined` where it is not offered. */
export type ExportOffers = Readonly<Record<FileExportKind, CommandOffer | undefined>>;

/**
 * The kinds of import that write into a revision — the planning, the estimate, the remaining to
 * commit —, which a revision marked, frozen, does not take (WF-INTF-0090). The actual costs are
 * imported at the level of the project, not into a revision (WF-INTF-0140): they stay offered on
 * a revision marked.
 */
const REVISION_WRITING_KINDS: readonly ExchangeKind[] = [
  "ms_project_schedule",
  "estimate",
  "remaining",
];

/**
 * What the project offers of each import, whether it has a current revision or not — and none of a
 * grid's own (planning, estimate, remaining to commit) on a revision marked, which they do not
 * write (US-4260): `revision` is the one the screen reads in. The actual costs are imported on the
 * revision marked — the one In progress — and stay as the project lists them (WF-INTF-0140).
 */
export function importOffers(project: Project, revision?: Revision): ImportOffers {
  const offer = (kind: ExchangeKind) =>
    revision?.status === "marked" && REVISION_WRITING_KINDS.includes(kind)
      ? undefined
      : findOffer(project.available_commands, IMPORT_COMMAND[kind]);
  return {
    ms_project_schedule: offer("ms_project_schedule"),
    estimate: offer("estimate"),
    remaining: offer("remaining"),
    actual_costs: offer("actual_costs"),
  };
}

/**
 * Whether the project lists an import at all, available or not: the caller has the permission of
 * one, which the screen of the imports and exports exercises. With the read of the planning, what
 * guards that screen (#521): a costing engineer who does not read the planning reaches it by the
 * import of the estimate or of the remaining to commit, which the project lists to them.
 */
export function listsAnImport(project: Project): boolean {
  return Object.values(importOffers(project)).some((offer) => offer !== undefined);
}

/**
 * Whether the project lists the import of a kind of file, available or not: the screen of its
 * function then leads to the screen of the imports and exports, which offers it, or presents it
 * unavailable with the conditions it lacks (#521, WF-IHM-0090).
 */
export function listsImport(project: Project, kind: ExchangeKind): boolean {
  return importOffers(project)[kind] !== undefined;
}

/** The offers of the screen kept to the kinds that are the nature's own. */
export function only<K extends string>(
  offers: Readonly<Record<K, CommandOffer | undefined>>,
  kinds: readonly K[],
): Readonly<Record<K, CommandOffer | undefined>> {
  const kept = Object.fromEntries(
    (Object.keys(offers) as K[]).map((kind) => [
      kind,
      kinds.includes(kind) ? offers[kind] : undefined,
    ]),
  );
  return kept as Record<K, CommandOffer | undefined>;
}

/** What the revision read offers of each export; none without a revision. */
export function exportOffers(revision: Revision | undefined): ExportOffers {
  const offer = (kind: FileExportKind) =>
    revision === undefined
      ? undefined
      : findOffer(revision.available_commands, EXPORT_COMMAND[kind]);
  return {
    ms_project_schedule: offer("ms_project_schedule"),
    estimate: offer("estimate"),
    remaining: offer("remaining"),
    task_tree_image: offer("task_tree_image"),
  };
}

/** A mebibyte, in bytes. */
export const MEBIBYTE = 1024 * 1024;

/**
 * The largest file an import takes, as the contract bounds a deposit for an import (`uploadFile`,
 * `purpose: import`): 10 MiB, an MS Project file, the largest the volumes of §4.6.2 name. The
 * bound of the server actions of Next (`next.config.ts`) is set a little above it.
 */
export const IMPORT_MAX_BYTES = 10 * MEBIBYTE;

/** The parameter of the address that names the page of the imports of the project. */
export const EXCHANGES_PAGE = OFFSET;

/** The key the imports of a project keep their preferences under (WF-IHM-0060). */
export const IMPORT_GRID_KEY = "imports";

/** The imports of a project, which read nothing of the address but their page and its size. */
export const EXCHANGES_LIST: PagedList = {
  page: EXCHANGES_PAGE,
  size: CONTRACT_ADDRESS.limit,
  reads: [CONTRACT_ADDRESS.limit],
};

/** The parameter of the address that names the import whose report the screen shows. */
export const IMPORT_PARAMETER = "import";

/** The address of the report of an import, from that of the screen and its context. */
export function importHref(start: string, importId: string): string {
  const [path = "", query = ""] = start.split("?");
  const search = new URLSearchParams(query);
  search.set(IMPORT_PARAMETER, importId);
  return `${path}?${search.toString()}`;
}

/** The path the browser shows now: an answer checks it before it navigates. Browser only. */
export function shownScreen(): string {
  return window.location.pathname;
}

/** The import whose report the browser shows now, if any. Browser only. */
export function shownImport(): string | null {
  return new URLSearchParams(window.location.search).get(IMPORT_PARAMETER);
}
