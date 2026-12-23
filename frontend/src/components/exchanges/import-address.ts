// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the list of the imports of a project reads of its address (WF-IHM-0130, US-4620), besides
 * the nature of file the screen presents (`kind`, US-4260): its sort and its page, under the names
 * of the contract, and its filters — the state of the import (`status`), the text its file name
 * contains (`filename`) and the period of its opening (`from` and `to`, two instants). A filter
 * chosen only changes the address, and the page reads anew: the server filters and sorts, never the
 * front (WF-ARC-0020).
 *
 * Pure, and neither server nor client: the page reads, the filters write.
 */
import type { components, operations } from "@/api/generated/schema";
import { filterHref } from "@/components/grid/filters";
import { type Period, readPeriod } from "@/components/grid/period";
import { CONTRACT_ADDRESS, type GridSort, pagedList } from "@/components/grid/query";
import type { SearchParameters } from "@/navigation/context";
import type { PagedList } from "@/navigation/pages";

import { KIND_PARAMETER } from "./offers";

/** The state of an import, as the contract names it. */
export type ImportStatus = components["schemas"]["ImportStatus"];

/** The states of an import, in the order of the contract. */
export const IMPORT_STATUSES = [
  "analysing",
  "analysed",
  "applying",
  "applied",
  "abandoned",
  "expired",
  "failed",
  "refused",
] as const satisfies readonly ImportStatus[];

/** The parameters of the address the list is filtered by, as the contract names them. */
export const STATUS = "status";
export const FILENAME = "filename";
/** The longest file name the contract takes. */
export const FILENAME_LENGTH = 255;

/** The parameters of the address the list filters by, besides the nature of file. */
export const IMPORT_FILTER_PARAMETERS: readonly string[] = [STATUS, FILENAME, "from", "to"];

/** The imports of a project: their sort, their page and its size, their nature, their filters. */
export const EXCHANGES_LIST: PagedList = pagedList(
  CONTRACT_ADDRESS,
  KIND_PARAMETER,
  ...IMPORT_FILTER_PARAMETERS,
);

/** The first page of the list, from the address of any of its pages, the rest of it kept. */
export function firstPageOf(address: string): string {
  const [pathname = "", query] = address.split("?", 2);
  return filterHref(pathname, new URLSearchParams(query), EXCHANGES_LIST.page, undefined);
}

/** The filters of the list the address asks, besides the nature of file. */
export interface ImportListFilters {
  readonly status: ImportStatus | undefined;
  readonly filename: string | undefined;
  /** The period of the opening, two instants as the contract writes them. */
  readonly period: Period;
}

/** Read the filters the address asks; a value the contract would refuse is not asked. */
export function readImportListFilters(search: SearchParameters): ImportListFilters {
  const status = search.get(STATUS);
  const filename = search.get(FILENAME);
  return {
    status: IMPORT_STATUSES.find((each) => each === status),
    filename:
      filename !== null && filename !== "" && filename.length <= FILENAME_LENGTH
        ? filename
        : undefined,
    period: readPeriod(search, "instant"),
  };
}

/** What the screen asks `listImports`: the query of the contract. */
type ImportsQuery = NonNullable<operations["listImports"]["parameters"]["query"]>;

/** The column of the contract the server sorts the list by. */
export type ImportSortColumn = NonNullable<ImportsQuery["sort_by"]>;

/** The query of the list, as the address asks it: nature, filters, page and sort. */
export function importListQuery(asked: {
  readonly offset: number;
  readonly size?: number | undefined;
  readonly kind: ImportsQuery["kind"];
  readonly filters: ImportListFilters;
  readonly sort: GridSort<ImportSortColumn> | undefined;
}): ImportsQuery {
  const { offset, size, kind, filters, sort } = asked;
  return {
    ...(kind === undefined ? {} : { kind }),
    ...(size === undefined ? {} : { limit: size }),
    ...(offset === 0 ? {} : { offset }),
    ...(filters.status === undefined ? {} : { status: filters.status }),
    ...(filters.filename === undefined ? {} : { filename: filters.filename }),
    ...(filters.period.from === undefined ? {} : { from: filters.period.from }),
    ...(filters.period.to === undefined ? {} : { to: filters.period.to }),
    ...(sort === undefined ? {} : { sort_by: sort.column, sort_order: sort.order }),
  };
}

/** Whether the address narrows the list beyond the nature: an empty one then says nothing of it. */
export function importListNarrowed(filters: ImportListFilters): boolean {
  return (
    filters.status !== undefined ||
    filters.filename !== undefined ||
    filters.period.from !== undefined ||
    filters.period.to !== undefined
  );
}
