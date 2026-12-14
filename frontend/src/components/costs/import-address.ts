// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the journal of the imports of actual costs reads of its address (WF-IHM-0130, US-4620),
 * which shares the screen with the costs: its sort and its page under the prefix `imports_`
 * (`IMPORTS_ADDRESS`), and its filters under the same prefix — `imports_from` and `imports_to`, the
 * period of the date of the import, `imports_actor_id`, its author, and `imports_<column>_min` and
 * `_max`, the two bounds of each of its four counts —, so that a filter of the costs never reads as
 * the journal's: the page asks the API under the names of the contract (`from`, `to`, `actor_id`,
 * `created_count_min`…). A filter chosen only changes the address, and the page reads anew: the
 * server filters and sorts, never the front (WF-ARC-0020).
 *
 * Pure, and neither server nor client: the page reads, the filters write.
 */
import type { operations } from "@/api/generated/schema";
import { type Bounds, boundNames, readBounds } from "@/components/grid/filters";
import { type Period, type PeriodNames, readPeriod } from "@/components/grid/period";
import { type GridSort, pagedList } from "@/components/grid/query";
import { isUuid, type SearchParameters } from "@/navigation/context";
import type { PagedList } from "@/navigation/pages";

import { IMPORTS_ADDRESS } from "./address";

/** The parameters of the period of the date of the import, in the address. */
export const IMPORTS_PERIOD: PeriodNames = { from: "imports_from", to: "imports_to" };
/** The parameter of the author of the import, in the address. */
export const IMPORTS_ACTOR = "imports_actor_id";

/** The four counts of an import, as the contract names their columns. */
export const IMPORT_COUNTS = [
  "created_count",
  "updated_count",
  "unchanged_count",
  "rejected_count",
] as const;

/** A count of an import. */
export type ImportCount = (typeof IMPORT_COUNTS)[number];

/** The heading of the column of each count, under `grid.columns`. */
export const COUNT_LABELS = {
  created_count: "createdCount",
  updated_count: "updatedCount",
  unchanged_count: "unchangedCount",
  rejected_count: "rejectedCount",
} as const satisfies Record<ImportCount, string>;

/** The column of a count as the address names it, under the prefix of the journal. */
export function countColumn(count: ImportCount): string {
  return `imports_${count}`;
}

/** The parameters of the address the journal filters by. */
export const IMPORTS_FILTERS: readonly string[] = [
  IMPORTS_PERIOD.from,
  IMPORTS_PERIOD.to,
  IMPORTS_ACTOR,
  ...IMPORT_COUNTS.flatMap((count) => Object.values(boundNames(countColumn(count)))),
];

/** The journal of the imports: its sort, its page and its size, and its filters. */
export const IMPORTS_LIST: PagedList = pagedList(IMPORTS_ADDRESS, ...IMPORTS_FILTERS);

/** The filters of the journal the address asks. */
export interface ImportFilters {
  /** The period of the date of the import, two instants as the contract writes them. */
  readonly period: Period;
  /** The account that made the import, by its identifier. */
  readonly actor: string | undefined;
  /** The two bounds of each count, whole numbers from nought. */
  readonly counts: Readonly<Record<ImportCount, Bounds>>;
}

/** Read the filters the address asks of the journal; a value the contract refuses is not asked. */
export function readImportFilters(search: SearchParameters): ImportFilters {
  const actor = search.get(IMPORTS_ACTOR);
  const bounds = (count: ImportCount) => readBounds(search, countColumn(count), "count");
  return {
    period: readPeriod(search, "instant", IMPORTS_PERIOD),
    actor: actor !== null && isUuid(actor) ? actor : undefined,
    counts: {
      created_count: bounds("created_count"),
      updated_count: bounds("updated_count"),
      unchanged_count: bounds("unchanged_count"),
      rejected_count: bounds("rejected_count"),
    },
  };
}

/** The filters of an address that names none: the journal unfiltered. */
export const NO_IMPORT_FILTERS: ImportFilters = readImportFilters({ get: () => null });

/** Whether the address narrows the journal: an empty one then says nothing of the project. */
export function importsNarrowed(filters: ImportFilters): boolean {
  return (
    filters.period.from !== undefined ||
    filters.period.to !== undefined ||
    filters.actor !== undefined ||
    IMPORT_COUNTS.some(
      (count) => filters.counts[count].min !== undefined || filters.counts[count].max !== undefined,
    )
  );
}

/** What the screen asks `listCostImports`: the query of the contract. */
type ImportsQuery = NonNullable<operations["listCostImports"]["parameters"]["query"]>;

/** The column of the contract the server sorts the journal by. */
export type ImportSortColumn = NonNullable<ImportsQuery["sort_by"]>;

/**
 * The query of the journal, as the address asks it: its page, its filters and its sort, under the
 * names of the contract.
 */
export function importsQuery(asked: {
  readonly offset: number;
  readonly size?: number | undefined;
  readonly filters: ImportFilters;
  readonly sort: GridSort<ImportSortColumn> | undefined;
}): ImportsQuery {
  const { offset, size, filters, sort } = asked;
  const counts = IMPORT_COUNTS.flatMap((count) => {
    const { min, max } = filters.counts[count];
    return [
      ...(min === undefined ? [] : [[`${count}_min`, Number(min)] as const]),
      ...(max === undefined ? [] : [[`${count}_max`, Number(max)] as const]),
    ];
  });
  return {
    ...(offset === 0 ? {} : { offset }),
    ...(size === undefined ? {} : { limit: size }),
    ...(filters.period.from === undefined ? {} : { from: filters.period.from }),
    ...(filters.period.to === undefined ? {} : { to: filters.period.to }),
    ...(filters.actor === undefined ? {} : { actor_id: filters.actor }),
    ...Object.fromEntries(counts),
    ...(sort === undefined ? {} : { sort_by: sort.column, sort_order: sort.order }),
  };
}
