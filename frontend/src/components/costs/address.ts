// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the screen of the actual costs reads of its address, besides the sort of its grid
 * (`query.ts`) and the sub-project of its reading context (`subproject_id`): the filters of the
 * list (WF-CRE-0040) under the names of the contract — the scope, `in_tracked_scope`, and the
 * period of the documents, `from` and `to` —, and the page of each list the server pages: that of
 * the costs, `offset`, as the contract names it, and that of the journal of the imports,
 * `imports_offset`, with its own size, `imports_limit`. A filter chosen, a page turned only change
 * the address, and the page reads anew: the front filters, sorts and pages nothing (WF-ARC-0020).
 * And the line whose place in the tracked scope is shown to be changed, `line` (WF-CRE-0040).
 *
 * Pure, and neither server nor client: the page reads, the screen writes.
 */
import type { operations } from "@/api/generated/schema";
import { type Bounds, boundNames, readBounds } from "@/components/grid/filters";
import {
  CONTRACT_ADDRESS,
  type GridSort,
  OFFSET,
  pagedList,
  prefixedAddress,
} from "@/components/grid/query";
import { isPlanningDate } from "@/i18n/format";
import type { NamedSearchParameters, SearchParameters } from "@/navigation/context";
import type { PagedList } from "@/navigation/pages";

/** The parameter of the address the scope filtered on goes by, as the contract names it. */
export const SCOPE = "in_tracked_scope";
/** The parameters of the period of the documents, as the contract names them. */
export const FROM = "from";
export const TO = "to";
/** The parameter of the sub-project, that of the reading context. */
export const SUBPROJECT = "subproject_id";
/** The texts the document, its item and the reason of an exclusion are filtered on, as named. */
export const DOCUMENT_NUMBER = "document_number";
export const DOCUMENT_ITEM = "document_item";
export const EXCLUDED_REASON = "excluded_reason";
/** The column of the amount, whose bounds are `amount_min` and `amount_max`. */
export const AMOUNT = "amount";
/** The text filters on the columns kept from the file: `passthrough[<column>]=<text>`. */
export const PASSTHROUGH = "passthrough";
/** The longest text each filter takes, and how many columns kept the contract filters at once. */
export const DOCUMENT_LENGTH = 200;
export const REASON_LENGTH = 1000;
export const KEPT_LENGTH = 500;
export const KEPT_NAME_LENGTH = 200;
export const KEPT_FILTERS = 20;

/** The parameter of the address that filters a column kept from the file on a text. */
export function keptParameter(column: string): string {
  return `${PASSTHROUGH}[${column}]`;
}

/** The column kept from the file a parameter of the address filters, none for any other. */
function keptColumn(name: string): string | undefined {
  const match = /^passthrough\[(.+)\]$/s.exec(name);
  const column = match?.[1];
  return column !== undefined && column.length <= KEPT_NAME_LENGTH ? column : undefined;
}
/** The page of the costs, as the contract names it. */
export const COSTS_PAGE = OFFSET;
/**
 * The names under which the journal of the imports, which shares the screen with the costs, carries
 * its page and the size of its pages: `imports_offset`, `imports_limit`.
 */
export const IMPORTS_ADDRESS = prefixedAddress("imports_");
/** The page of the journal of the imports. */
export const IMPORTS_PAGE = IMPORTS_ADDRESS.offset;
/** The key the journal of the imports keeps its preferences under (WF-IHM-0060). */
export const COST_IMPORT_GRID_KEY = "cost_imports";

/** The list of the costs: its sort, its search and its filters, the sub-project among them. */
export const COSTS_LIST: PagedList = {
  ...pagedList(
    CONTRACT_ADDRESS,
    SCOPE,
    FROM,
    TO,
    SUBPROJECT,
    DOCUMENT_NUMBER,
    DOCUMENT_ITEM,
    EXCLUDED_REASON,
    ...Object.values(boundNames(AMOUNT)),
  ),
  // A text on each column kept from the file: the names of those the address filters are its own.
  prefixes: [`${PASSTHROUGH}[`],
};

/** The parameters of the address the list of the costs filters by, but those of its sub-project. */
export const COST_FILTER_PARAMETERS: readonly string[] = [
  SCOPE,
  FROM,
  TO,
  DOCUMENT_NUMBER,
  DOCUMENT_ITEM,
  EXCLUDED_REASON,
  ...Object.values(boundNames(AMOUNT)),
];

/** The line of the page whose place in the tracked scope the screen shows, to change it. */
export const LINE = "line";

/** The lines a scope retains: those tracked, those excluded; none, every line. */
export type Scope = "tracked" | "excluded";

/** The scopes, in the order the filter offers them. */
export const SCOPES: readonly Scope[] = ["tracked", "excluded"];

/**
 * The filters of the list the address asks, besides its sub-project: its scope, the period of its
 * documents, the texts its document, its item and the reason of an exclusion contain, the bounds
 * of its amount, and a text for each column kept from the file.
 */
export interface CostFilters {
  readonly scope: Scope | undefined;
  readonly from: string | undefined;
  readonly to: string | undefined;
  readonly documentNumber: string | undefined;
  readonly documentItem: string | undefined;
  readonly excludedReason: string | undefined;
  readonly amount: Bounds;
  /** The text each column kept from the file is filtered on, by the name the file gives it. */
  readonly passthrough: ReadonlyMap<string, string>;
}

/**
 * A date of the address the API may take, a day of the calendar as the contract writes it; none
 * otherwise — 30 February is not asked, the API would refuse it.
 */
function dateOf(search: SearchParameters, name: string): string | undefined {
  const value = search.get(name);
  return value !== null && isPlanningDate(value) ? value : undefined;
}

/** A text of the address a filter takes: from one character to its length, none otherwise. */
function textOf(search: SearchParameters, name: string, length: number): string | undefined {
  const value = search.get(name);
  return value !== null && value !== "" && value.length <= length ? value : undefined;
}

/**
 * The text of each column kept from the file the address filters on, in the order the address
 * names them, twenty at most, as the contract takes.
 */
function readKept(search: NamedSearchParameters): ReadonlyMap<string, string> {
  const kept = new Map<string, string>();
  for (const name of search.keys()) {
    const column = keptColumn(name);
    const text = column === undefined ? undefined : textOf(search, name, KEPT_LENGTH);
    if (column !== undefined && text !== undefined && kept.size < KEPT_FILTERS) {
      kept.set(column, text);
    }
  }
  return kept;
}

/**
 * Read the filters the address asks of the list; a value the contract would refuse is not asked.
 */
export function readCostFilters(search: NamedSearchParameters): CostFilters {
  const scope = search.get(SCOPE);
  return {
    scope: scope === "true" ? "tracked" : scope === "false" ? "excluded" : undefined,
    from: dateOf(search, FROM),
    to: dateOf(search, TO),
    documentNumber: textOf(search, DOCUMENT_NUMBER, DOCUMENT_LENGTH),
    documentItem: textOf(search, DOCUMENT_ITEM, DOCUMENT_LENGTH),
    excludedReason: textOf(search, EXCLUDED_REASON, REASON_LENGTH),
    amount: readBounds(search, AMOUNT, "money"),
    passthrough: readKept(search),
  };
}

/**
 * Whether the address narrows the list of the costs on a column: a text, bounds of the amount, or
 * a column kept from the file.
 */
export function narrowedOnColumns(filters: CostFilters): boolean {
  return (
    filters.documentNumber !== undefined ||
    filters.documentItem !== undefined ||
    filters.excludedReason !== undefined ||
    filters.amount.min !== undefined ||
    filters.amount.max !== undefined ||
    filters.passthrough.size > 0
  );
}

/** The column kept from the file a sort of the address names, `passthrough.<column>`; none else. */
function sortedKept(sort: string | null | undefined): string | undefined {
  return sort?.startsWith(`${PASSTHROUGH}.`) === true && sort.length > PASSTHROUGH.length + 1
    ? sort.slice(PASSTHROUGH.length + 1)
    : undefined;
}

/**
 * The columns kept from the file the screen shows: those of the lines the filters retain, in the
 * order the server names them, then those the address names — a filter, a sort — that the answer
 * does not. A filter that retains no line leaves the answer without a column kept, and the screen
 * would lose the header and the field of each, which the user could no longer empty (#6495).
 */
export function keptColumns(
  answered: readonly string[],
  filters: CostFilters,
  sorts: readonly (string | null | undefined)[],
): readonly string[] {
  const named = [...filters.passthrough.keys(), ...sorts.map(sortedKept)];
  return [...new Set([...answered, ...named.filter((column) => column !== undefined)])];
}

/** The value of `in_tracked_scope` a scope asks; none for every line. */
export function scopeParameter(scope: Scope | undefined): boolean | undefined {
  return scope === undefined ? undefined : scope === "tracked";
}

/**
 * The page of a list the address asks, from the place of its first row; the first page otherwise.
 */
export function readPage(search: SearchParameters, name: string): number {
  const value = search.get(name) ?? "";
  return /^\d{1,9}$/.test(value) ? Number(value) : 0;
}

/** The line the address names, when it names one by an identifier; none otherwise. */
export function readCostLine(search: SearchParameters): string | undefined {
  const line = search.get(LINE);
  return line !== null && /^[\w-]+$/.test(line) ? line : undefined;
}

/** A path and its query. */
function address(pathname: string, query: URLSearchParams): string {
  const text = query.toString();
  return text === "" ? pathname : `${pathname}?${text}`;
}

/** Set a parameter of a query, or remove it when it has no value. */
function put(query: URLSearchParams, name: string, value: string | undefined) {
  if (value === undefined || value === "") {
    query.delete(name);
  } else {
    query.set(name, value);
  }
}

/**
 * The address of the same screen with other filters — the sub-project among them, none lifting
 * it —, back to the first page of the costs, the rest of its query kept: the reading context,
 * the sort, the page of the journal.
 */
export function filtersHref(
  pathname: string,
  query: URLSearchParams,
  filters: Pick<CostFilters, "scope" | "from" | "to"> & { readonly subproject: string | undefined },
): string {
  const next = new URLSearchParams(query);
  put(next, SCOPE, scopeParameter(filters.scope)?.toString());
  put(next, FROM, filters.from);
  put(next, TO, filters.to);
  put(next, SUBPROJECT, filters.subproject);
  next.delete(COSTS_PAGE);
  return address(pathname, next);
}

/**
 * The address of the same screen showing a line to change its place in the tracked scope — or
 * none, `undefined` —, the rest of its query kept.
 */
export function lineHref(pathname: string, query: URLSearchParams, line: string | undefined) {
  const next = new URLSearchParams(query);
  put(next, LINE, line);
  return address(pathname, next);
}

/** What the screen asks `listActualCosts`: the query of the contract. */
type CostsQuery = NonNullable<operations["listActualCosts"]["parameters"]["query"]>;

/**
 * The query of the list of the costs, as the address asks it: its page, its sub-project, its
 * filters and its sort — every parameter but the page read from `COSTS_LIST`, which says when two
 * addresses read the same list. The costs offer no search.
 */
export function costsQuery<Sort extends NonNullable<CostsQuery["sort_by"]>>(asked: {
  readonly offset: number;
  readonly subproject: string | undefined;
  readonly filters: CostFilters;
  readonly sort: GridSort<Sort> | undefined;
  readonly size?: number | undefined;
}): CostsQuery {
  const { offset, subproject, filters, sort, size } = asked;
  const scope = scopeParameter(filters.scope);
  return {
    ...(offset === 0 ? {} : { offset }),
    ...(size === undefined ? {} : { limit: size }),
    ...(subproject === undefined ? {} : { subproject_id: subproject }),
    ...(filters.from === undefined ? {} : { from: filters.from }),
    ...(filters.to === undefined ? {} : { to: filters.to }),
    ...(scope === undefined ? {} : { in_tracked_scope: scope }),
    ...(filters.documentNumber === undefined ? {} : { document_number: filters.documentNumber }),
    ...(filters.documentItem === undefined ? {} : { document_item: filters.documentItem }),
    ...(filters.excludedReason === undefined ? {} : { excluded_reason: filters.excludedReason }),
    ...(filters.amount.min === undefined ? {} : { amount_min: filters.amount.min }),
    ...(filters.amount.max === undefined ? {} : { amount_max: filters.amount.max }),
    ...(filters.passthrough.size === 0
      ? {}
      : { [PASSTHROUGH]: Object.fromEntries(filters.passthrough) }),
    ...(sort === undefined ? {} : { sort_by: sort.column, sort_order: sort.order }),
  };
}
