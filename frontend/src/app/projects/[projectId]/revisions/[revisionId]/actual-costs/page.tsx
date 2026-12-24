// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The actual costs of a project (WF-CRE-0040, US-0230), at the route of their function
 * (`functions.json`): the banner of the reading context (WF-IHM-0020); the total of the tracked
 * scope, the total excluded and the general total of the lines retained, and the date of the last
 * import (WF-CRE-0050); the filters by scope, sub-project and period; the grid of a page of the
 * lines, sorted, filtered and paged by the server as the address asks (`sort_by`,
 * `in_tracked_scope`, `subproject_id`, `from`, `to`, `offset`, under the names of the contract);
 * and the journal of the imports, a page of it. Where the project lists the exclusion of its lines
 * (`exclude_cost_lines`), the number of a line shows its place in the tracked scope to change it,
 * the line the address names (`line`) among those of the page (WF-CRE-0040). Its head leads to the
 * imports and exports of the project (FBS-4.3.4), where the actual costs are imported, in the same
 * context. The actual costs belong to the project, not to a revision: the revision of the route is
 * the reading context of the banner alone. Every figure as the API gives it: the front computes,
 * sorts, filters and pages nothing. Filters the API refuses (422) — a period that ends before it
 * starts, a sub-project the project does not have — are said in place of the lines, the filters
 * kept to be changed, the end of a period refused said at its field with the start the API was
 * given (`params.minimum`); any other read the API refuses, or cannot answer, is thrown for the
 * pages of the shell to say. The grid, with its bar and its pages, is a card of work
 * (`GridCard`, EP-25, US-2140/L2) beside the journal of the imports, a card of its own, in a
 * section named after the lines: a link of its pages that leaves with its page gives it the focus
 * (US-4810, #7121).
 */
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { readOrFail, readOrRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import { findOffer } from "@/components/commands/offer";
import { ContextBanner } from "@/components/context/context-banner";
import { exchangesView } from "@/components/exchanges/exchanges-link";
import { askSubprojects, readProjectContext } from "@/components/context/reading";
import {
  type CostFilters,
  COSTS_LIST,
  costsQuery,
  COSTS_PAGE,
  COST_IMPORT_GRID_KEY,
  IMPORTS_ADDRESS,
  IMPORTS_PAGE,
  keptColumns,
  readCostFilters,
  readCostLine,
  readPage,
} from "@/components/costs/address";
import { CostFilterPanel } from "@/components/costs/cost-filters";
import {
  COST_GRID,
  COST_SORT_COLUMNS,
  costRow,
  type CostSortColumn,
  isKeptSort,
} from "@/components/costs/cost-grid";
import { CostLineScope } from "@/components/costs/cost-line-scope";
import {
  type ImportFilters,
  importsNarrowed,
  importsQuery,
  NO_IMPORT_FILTERS,
  readImportFilters,
} from "@/components/costs/import-address";
import { IMPORT_SORT_COLUMNS, NEWEST_IMPORT_FIRST } from "@/components/costs/import-columns";
import { type ImportAuthor, ImportFilterPanel } from "@/components/costs/import-filters";
import { ListPages } from "@/components/grid/list-pages";
import { CostSummary } from "@/components/costs/cost-totals";
import { CostsGrid } from "@/components/costs/costs-grid";
import { type CostImport, ImportJournal } from "@/components/costs/import-journal";
import { PendingAddress } from "@/components/grid/pending-address";
import { refusedBounds } from "@/components/grid/filters";
import { refusedPeriod } from "@/components/grid/period";
import { CONTRACT_ADDRESS, type GridQuery, readGridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { FUNCTION_DENSITY, FUNCTION_ICONS } from "@/components/shell/function-display";
import type { HeaderViews } from "@/components/shell/header-views";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { leafOf } from "@/navigation/functions";
import type { PageSearchParams } from "@/navigation/context";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../../../../title";
import { type GridAddress, gridAddress } from "../grid-screen";
import type { RevisionParams } from "../page";
import { GridCard } from "@/components/shell/grid-card";

/** The page of a journal unread: the API refused its filters. */
const NO_PAGE = { limit: 0, offset: 0, total: 0 } as const;

/** The refusal of filters the server cannot apply (`listActualCosts`, 422). */
const FILTERS_REFUSED = [{ status: 422, code: "VALIDATION_FAILED" }] as const;

/** Why the screen reads no line: the key of its sentence in the catalogue. */
type CostsRefusal = "period" | "subproject" | "amount" | "invalid";

/**
 * Why the API refused the filters, by the parameters its envelope points at (`/query/<name>`): a
 * period that ends before it starts, a sub-project the project does not have, bounds of the amount
 * that are none or cross; a reason that names none when the envelope points at none of them, or at
 * several.
 */
function costsRefusal(fields: readonly { pointer: string; code: string }[]): CostsRefusal {
  const named = new Set(
    fields.flatMap(({ pointer, code }): CostsRefusal[] => {
      if (pointer === "/query/to" && code === "VALUE_OUT_OF_RANGE") {
        return ["period"];
      }
      if (pointer === "/query/amount_min" || pointer === "/query/amount_max") {
        return ["amount"];
      }
      return pointer === "/query/subproject_id" ? ["subproject"] : [];
    }),
  );
  const [only] = named;
  return named.size === 1 && only !== undefined ? only : "invalid";
}

/** Title the tab with the function, and with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.actualCosts", projectId);
}

/**
 * A page of the actual costs as the address asks it — sorted, filtered, from its place — and the
 * totals and the columns kept from the files of every line retained; of each line, the fields the
 * grid reads alone (`costRow`).
 */
async function readCosts(
  { revision, address, context }: GridAddress,
  filters: CostFilters,
  asked: Promise<GridQuery<CostSortColumn>>,
) {
  const { sort, size } = await asked;
  // The columns the address names stay offered when the answer names none (#6495).
  const named = keptColumns([], filters, [sort?.column]);
  const subproject = context.parameters.get("subproject_id") ?? undefined;
  const offset = readPage(address, COSTS_PAGE);
  const read = await readOrRefused("listActualCosts", FILTERS_REFUSED, () =>
    serverClient().GET("/projects/{project_id}/actual-costs", {
      params: {
        path: { project_id: revision.projectId },
        query: costsQuery({ offset, subproject, filters, sort, size }),
      },
    }),
  );
  if (read.kind === "refused") {
    const fields = read.problem.fields ?? [];
    return {
      refused: costsRefusal(fields),
      period: refusedPeriod(fields),
      amount: refusedBounds(fields),
      kept: named,
    } as const;
  }
  const answer = read.data;
  return {
    costs: {
      items: answer.items.map(costRow),
      totals: answer.totals,
      kept: keptColumns(answer.meta.passthrough_columns, filters, [sort?.column]),
    },
    lastImport: answer.last_import_at,
    page: answer.meta,
  };
}

/** The accounts that made the imports given, each once, in the order they first appear. */
function authorsOf(imports: readonly CostImport[]): ImportAuthor[] {
  const found = new Map<string, ImportAuthor>();
  for (const { actor } of imports) {
    if (actor.user_id !== undefined && !found.has(actor.user_id)) {
      found.set(actor.user_id, { id: actor.user_id, name: actor.display_name ?? null });
    }
  }
  return [...found.values()];
}

/**
 * How many imports the journal is read for the authors it offers, at most: the contract serves no
 * list of the authors of the imports, so the filter offers those of the newest hundred imports of
 * the journal, unfiltered and unpaged, whatever page and filters the address asks. An author whose
 * every import is older is not offered.
 */
const AUTHORS_READ = 100;

/**
 * A page of the journal of the imports, from the place the address asks, sorted and filtered as it
 * asks, `meta.total` counting what the filters retain; and the authors the filter offers: those of
 * the newest imports of the journal unfiltered (`AUTHORS_READ`), the same on every page. Filters
 * the API refuses (422) leave the journal unread, the sides said at their fields.
 */
async function readImports(
  { revision, address }: GridAddress,
  filters: ImportFilters,
  kept: Promise<GridPreferences | undefined>,
) {
  const offset = readPage(address, IMPORTS_PAGE);
  const preferences = await kept;
  const query = readGridQuery(
    address,
    IMPORT_SORT_COLUMNS,
    preferences?.sort ?? NEWEST_IMPORT_FIRST,
    IMPORTS_ADDRESS,
    preferences?.page_size,
  );
  const read = (asked: Parameters<typeof importsQuery>[0]) =>
    serverClient().GET("/projects/{project_id}/cost-imports", {
      params: {
        path: { project_id: revision.projectId },
        query: importsQuery(asked),
      },
    });
  const narrowed = importsNarrowed(filters);
  const [listed, unfiltered] = await Promise.all([
    readOrRefused("listCostImports", FILTERS_REFUSED, () =>
      read({ offset, size: query.size, filters, sort: query.sort }),
    ),
    readOrRefused("listCostImports", FILTERS_REFUSED, () =>
      read({ offset: 0, size: AUTHORS_READ, filters: NO_IMPORT_FILTERS, sort: undefined }),
    ),
  ]);
  // The authors the filter offers: the journal unfiltered when the API answers it, else the page.
  const everyone = unfiltered.kind === "read" ? unfiltered.data.items : undefined;
  if (listed.kind === "refused") {
    const fields = listed.problem.fields ?? [];
    return {
      refused: true,
      period: refusedPeriod(fields),
      counts: refusedBounds(fields),
      authors: authorsOf(everyone ?? []),
      query,
      narrowed,
    } as const;
  }
  return {
    refused: false,
    imports: listed.data.items,
    page: listed.data.meta,
    authors: authorsOf(everyone ?? listed.data.items),
    query,
    narrowed,
  } as const;
}

/** The sub-projects of the project, which the filter offers: the answer the banner reads too. */
async function readSubprojects({ revision }: GridAddress) {
  const subprojects = await readOrFail("listSubprojects", () => askSubprojects(revision.projectId));
  return subprojects.map(({ subproject_id, code, label }) => ({ id: subproject_id, code, label }));
}

/** The imports and exports of the project, a leaf of the planning with a screen of its own. */
const EXCHANGES = leafOf("FBS-4.3.4");

/**
 * The title of the screen, which says no count of lines — the total line of the grid says it is
 * of the lines retained (EP-25, US-2140/L2) —; and the link to the imports and exports of the
 * project, in the same context.
 */
function CostsHeader({ exchanges }: { readonly exchanges: HeaderViews["exchanges"] }) {
  const t = useTranslations();
  return (
    <PageHeader
      title={t("functions.actualCosts")}
      icon={FUNCTION_ICONS.actual_costs}
      views={{ exchanges }}
    />
  );
}

/**
 * The place of the lines, a section named after them, which takes the focus of a link of their
 * pages that leaves with its page (`keepFocusOnLeave`).
 */
function CostsList({ children }: { readonly children: ReactNode }) {
  const t = useTranslations("actualCosts.pages.costs");
  return (
    <section aria-label={t("title")} className="flex min-w-0 flex-col lg:flex-1">
      {children}
    </section>
  );
}

/** Why the screen reads no line, in place of the lines: the filters above stay to be changed. */
function CostsRefused({ reason }: { readonly reason: CostsRefusal }) {
  const t = useTranslations("actualCosts.refused");
  return <p className="text-sm text-muted-foreground">{t(reason)}</p>;
}

/** The journal of the imports, its filters in its bar, or the sentence of its refusal. */
function JournalPart({
  imports,
  filters,
  preferences,
}: {
  readonly imports: Awaited<ReturnType<typeof readImports>>;
  readonly filters: ImportFilters;
  readonly preferences: GridPreferences | undefined;
}) {
  const panel = (
    <ImportFilterPanel
      filters={filters}
      authors={imports.authors}
      refused={imports.refused ? imports.period : undefined}
      refusedCounts={imports.refused ? imports.counts : undefined}
    />
  );
  return (
    <ImportJournal
      imports={imports.refused ? [] : imports.imports}
      page={imports.refused ? NO_PAGE : imports.page}
      query={imports.query}
      preferences={preferences}
      filters={filters}
      authors={imports.authors}
      narrowed={imports.narrowed}
      panel={panel}
      refused={imports.refused}
    />
  );
}

/** Render the actual costs of a project: their totals, the journal of their imports, their grid. */
export default async function ActualCostsPage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "actual-costs");
  const filters = readCostFilters(at.address);
  const importFilters = readImportFilters(at.address);
  const session = requestSession();
  const settings = session.then(
    (account) => account?.display_preferences?.grids?.[COST_GRID.key] ?? undefined,
  );
  const journal = session.then(
    (account) => account?.display_preferences?.grids?.[COST_IMPORT_GRID_KEY] ?? undefined,
  );
  // A column kept from the file sorts by its name, which no list of the screen knows beforehand.
  const asked = settings.then((kept) => {
    const named = [at.address.get("sort_by"), kept?.sort?.column].filter(isKeptSort);
    return readGridQuery(
      at.address,
      [...COST_SORT_COLUMNS, ...named],
      kept?.sort,
      CONTRACT_ADDRESS,
      kept?.page_size,
    );
  });
  const [reading, costs, imports, subprojects, preferences, query, imported] = await Promise.all([
    // The costs are read for the filtered sub-project alone (`listActualCosts`): no date (#302).
    readProjectContext(at.pathname, at.context, ["subproject_id"]),
    readCosts(at, filters, asked),
    readImports(at, importFilters, journal),
    readSubprojects(at),
    settings,
    asked,
    journal,
  ]);
  if (reading === "not_found") {
    notFound();
  }
  const exclusion = findOffer(reading.project.available_commands, "exclude_cost_lines");
  const lineId = readCostLine(at.address);
  const line =
    exclusion === undefined || "refused" in costs
      ? undefined
      : costs.costs.items.find((item) => item.cost_line_id === lineId);
  const subproject = at.context.parameters.get("subproject_id") ?? undefined;
  // The filters stand in the bar of the grid, or above the sentence that stands for it.
  const panel = (
    <CostFilterPanel
      filters={filters}
      subproject={subproject}
      subprojects={subprojects}
      refused={"refused" in costs ? costs.period : undefined}
      refusedAmount={"refused" in costs ? costs.amount : undefined}
      kept={"refused" in costs ? costs.kept : costs.costs.kept}
    />
  );
  return (
    <>
      {/* The banner, the filters, the grid and the pages compose the changes they make to the
          address: a revision chosen keeps the sub-project filtered just before. */}
      <PendingAddress>
        <ContextBanner reading={reading} />
        <Screen density={FUNCTION_DENSITY.actual_costs}>
          <CostsHeader
            exchanges={exchangesView(
              reading.project,
              reading.revision,
              "actual_costs",
              at.context,
              EXCHANGES,
            )}
          />
          {"refused" in costs ? null : (
            <CostSummary totals={costs.costs.totals} lastImport={costs.lastImport} />
          )}
          {/* The journal of the imports, over the whole width, above the lines (US-4670). */}
          <JournalPart imports={imports} filters={importFilters} preferences={imported} />
          <div className="flex flex-col gap-4 lg:flex-row">
            <CostsList>
              <GridCard fill>
                {"refused" in costs ? (
                  <>
                    {panel}
                    <CostsRefused reason={costs.refused} />
                  </>
                ) : (
                  <>
                    <CostsGrid
                      costs={costs.costs}
                      query={query}
                      preferences={preferences}
                      linked={exclusion !== undefined}
                      filters={filters}
                      subproject={subproject}
                      subprojects={subprojects}
                      panel={panel}
                    />
                    <ListPages
                      list={COSTS_LIST}
                      texts="actualCosts.pages.costs"
                      page={costs.page}
                      shown={costs.costs.items.length}
                    />
                  </>
                )}
              </GridCard>
            </CostsList>
            {exclusion === undefined || line === undefined ? null : (
              // Beside the grid, for the selected line alone; one per line: an answer for a line no
              // longer shown is told nowhere.
              <aside className="flex shrink-0 flex-col gap-4 lg:w-[28rem] lg:overflow-y-auto">
                <CostLineScope
                  key={line.cost_line_id}
                  projectId={revision.projectId}
                  line={line}
                  offer={exclusion}
                />
              </aside>
            )}
          </div>
        </Screen>
      </PendingAddress>
    </>
  );
}
