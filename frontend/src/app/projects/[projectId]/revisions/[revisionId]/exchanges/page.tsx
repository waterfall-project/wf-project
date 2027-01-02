// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The imports and exports of a project (FBS-4.3.4, US-0260), a leaf of the planning with a screen
 * of its own, which the head of the planning leads to, under the banner of its reading context
 * (WF-IHM-0020): the import in two steps (WF-ARC-0100) — a file deposited and analysed, the report
 * of the analysis the address names (`import`), applied once confirmed or abandoned —, the imports
 * of the project, a page of them (`offset`), and the request of an export of the revision read. An
 * import applies to the current revision whatever revision the screen reads in, and creates it if
 * the project has none (WF-INTF-0090): every import is offered as the project offers its command
 * (`importOffers`), every export as the revision read offers its own (`exportOffers`), every report
 * rendered from what `getImport` gives; a read the API refuses, or cannot answer, is thrown for the
 * pages of the shell to say.
 *
 * The nature of file the address names (`kind`, US-4260) is the only part it mounts — its import,
 * its exports, the imports of its kind in the list —, a choice at its head leading to the others;
 * without it, the four natures. A revision marked takes no import of a grid, its exports stay; the
 * actual costs are imported on it.
 *
 * The screen is guarded by the commands it exercises, not by the read of the planning alone (#521):
 * it shows to a session that reads the planning, whose leaf it is, or to which the project lists an
 * import — a costing engineer, whom the estimate and the remaining to commit lead here when their
 * import is listed. To anyone else it is not found, as a read refused is (WF-ADM-0110).
 */
import { FileDown } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { useTranslations } from "next-intl";

import { readOrRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import type { components } from "@/api/generated/schema";
import { ContextBanner } from "@/components/context/context-banner";
import { readProjectContext } from "@/components/context/reading";
import { readPage } from "@/components/costs/address";
import { ListPages } from "@/components/grid/list-pages";
import { CONTRACT_ADDRESS, readGridQuery } from "@/components/grid/query";
import { ExportForm } from "@/components/exchanges/export-form";
import {
  EXCHANGES_LIST,
  IMPORT_FILTER_PARAMETERS,
  type ImportListFilters,
  importListNarrowed,
  importListQuery,
  readImportListFilters,
} from "@/components/exchanges/import-address";
import { IMPORT_LIST_SORTS, NEWEST_OPENING_FIRST } from "@/components/exchanges/import-columns";
import { ImportListFilterPanel } from "@/components/exchanges/import-filters";
import { ImportList } from "@/components/exchanges/import-list";
import { ImportPart, Part } from "@/components/exchanges/import-part";
import { ImportReport } from "@/components/exchanges/import-report";
import {
  EXCHANGES_PAGE,
  IMPORT_GRID_KEY,
  EXCHANGE_KINDS,
  EXPORTS_OF,
  exportOffers,
  type ExportOffers,
  importOffers,
  isExchangeKind,
  KIND_PARAMETER,
  listsAnImport,
  only,
} from "@/components/exchanges/offers";
import { readMappingGap } from "@/components/exchanges/mapping-gap";
import { readEntry, readShownImport } from "@/components/exchanges/shown-import";
import { PendingAddress } from "@/components/grid/pending-address";
import { refusedPeriod } from "@/components/grid/period";
import type { GridPreferences } from "@/components/grid/settings";
import { LEAF_DENSITY, LEAF_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { AppLink } from "@/components/ui/app-link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/components/ui/utils";
import { contextQuery, type PageSearchParams } from "@/navigation/context";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../../../../title";
import { type GridAddress, gridAddress } from "../grid-screen";
import type { RevisionParams } from "../page";

type ExchangeKind = components["schemas"]["ExchangeKind"];

/** Title the tab with the imports and exports, and the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.exchanges", projectId);
}

/** The page of a list unread: the API refused its filters. */
const NO_PAGE = { limit: 0, offset: 0, total: 0 } as const;

/** The refusal of filters the server cannot apply (`listImports`, 422). */
const FILTERS_REFUSED = [{ status: 422, code: "VALIDATION_FAILED" }] as const;

/**
 * A page of the imports of the project, from the place the address asks, sorted and filtered as it
 * asks, those of the nature it names alone, `meta.total` counting what the filters retain (US-4260,
 * #6132, US-4620). Filters the API refuses (422) leave the list unread, the sides of the period
 * said at their fields.
 */
async function readImports(
  { revision, address }: GridAddress,
  offset: number,
  kind: ExchangeKind | undefined,
  filters: ImportListFilters,
  kept: Promise<GridPreferences | undefined>,
) {
  const preferences = await kept;
  const query = readGridQuery(
    address,
    IMPORT_LIST_SORTS,
    preferences?.sort ?? NEWEST_OPENING_FIRST,
    CONTRACT_ADDRESS,
    preferences?.page_size,
  );
  const read = await readOrRefused("listImports", FILTERS_REFUSED, () =>
    serverClient().GET("/projects/{project_id}/imports", {
      params: {
        path: { project_id: revision.projectId },
        query: importListQuery({ offset, size: query.size, kind, filters, sort: query.sort }),
      },
    }),
  );
  if (read.kind === "refused") {
    return { refused: true, period: refusedPeriod(read.problem.fields ?? []), query } as const;
  }
  return { refused: false, items: read.data.items, meta: read.data.meta, query } as const;
}

/**
 * The address of the screen without a report: its context, its nature, its filters, its sort and
 * its page kept; a nature chosen keeps the filters and the sort, and starts on its first page.
 */
function startOf(
  { pathname, context, address }: GridAddress,
  offset: number,
  kind: ExchangeKind | undefined,
): string {
  const query = new URLSearchParams(contextQuery(context, false));
  if (kind !== undefined) {
    query.set(KIND_PARAMETER, kind);
  }
  for (const name of LIST_PARAMETERS) {
    const value = address.get(name);
    if (value !== null) {
      query.set(name, value);
    }
  }
  if (offset > 0) {
    query.set(EXCHANGES_PAGE, String(offset));
  }
  const text = query.toString();
  return text === "" ? pathname : `${pathname}?${text}`;
}

/** What the list reads of the address besides its page and its nature: filters, sort, size. */
const LIST_PARAMETERS: readonly string[] = [
  ...IMPORT_FILTER_PARAMETERS,
  CONTRACT_ADDRESS.sortBy,
  CONTRACT_ADDRESS.sortOrder,
  CONTRACT_ADDRESS.limit,
];

/**
 * The way to the natures of file (US-4260): the screen as a whole, and each nature, in the address
 * (`kind`); the one presented is the current page. A nature left starts on its first page.
 */
function KindChoice({
  at,
  kind,
}: {
  readonly at: GridAddress;
  readonly kind: ExchangeKind | undefined;
}) {
  const t = useTranslations();
  const choices = [undefined, ...EXCHANGE_KINDS] as const;
  return (
    <nav aria-label={t("exchanges.kinds.label")}>
      <ul className="flex flex-wrap gap-2">
        {choices.map((choice) => (
          <li key={choice ?? "all"}>
            <AppLink
              href={startOf(at, 0, choice)}
              aria-current={choice === kind ? "page" : undefined}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "aria-[current=page]:bg-accent aria-[current=page]:font-semibold",
              )}
            >
              {choice === undefined ? t("exchanges.kinds.all") : t(`enums.ExchangeKind.${choice}`)}
            </AppLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The request of an export of the revision read, or that none is offered. */
function ExportPart({
  revision,
  offers,
  kind,
}: {
  readonly revision: RevisionParams;
  readonly offers: ExportOffers;
  /** The nature the screen presents: the exports of that nature alone; none, all of them. */
  readonly kind: ExchangeKind | undefined;
}) {
  const t = useTranslations("exchanges.export");
  if (kind !== undefined && EXPORTS_OF[kind].length === 0) {
    return null;
  }
  return (
    <Part title={t("title")} icon={FileDown}>
      <ExportForm
        projectId={revision.projectId}
        revisionId={revision.revisionId}
        offers={kind === undefined ? offers : only(offers, EXPORTS_OF[kind])}
      />
    </Part>
  );
}

/** The title of the screen. */
function ExchangesHeader() {
  const t = useTranslations();
  return (
    <PageHeader
      title={t("functions.exchanges")}
      icon={LEAF_ICONS["FBS-4.3.4"]}
      subtitle={t("exchanges.subtitle")}
    />
  );
}

/** What the list shows of its reading: nothing of a list the API refused, its filters kept. */
function shownOf(imports: Awaited<ReturnType<typeof readImports>>) {
  return imports.refused
    ? { items: [], total: 0, page: NO_PAGE, period: imports.period }
    : { items: imports.items, total: imports.meta.total, page: imports.meta, period: undefined };
}

/** Render the imports and exports of a project: the report shown, the imports, the export. */
export default async function ExchangesPage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "exchanges");
  const offset = readPage(at.address, EXCHANGES_PAGE);
  // The nature the address names: one of the four, or the screen as a whole.
  const asked = at.address.get(KIND_PARAMETER);
  const kind = isExchangeKind(asked) ? asked : undefined;
  const filters = readImportListFilters(at.address);
  const session = requestSession();
  const preferences = session.then(
    (account) => account?.display_preferences?.grids?.[IMPORT_GRID_KEY] ?? undefined,
  );
  const [reading, imports, named, account, kept] = await Promise.all([
    // The imports take neither a sub-project nor a date: the banner shows no filter (#302).
    readProjectContext(at.pathname, at.context, []),
    readImports(at, offset, kind, filters, preferences),
    readShownImport(revision.projectId, at.address),
    session,
    preferences,
  ]);
  if (reading === "not_found") {
    notFound();
  }
  // The report of an import is shown on the screen of its own nature, or on the screen as a whole.
  const read = readEntry(named);
  const shown = read !== undefined && (kind === undefined || read.kind === kind) ? read : undefined;
  const readsPlanning = account?.permissions.includes("planning.read") === true;
  // Not `importOffers(project, revision)`: the guard asks whether the caller lists an import at
  // all, which a revision marked does not change — its exports stay the screen's to offer.
  if (!readsPlanning && !listsAnImport(reading.project)) {
    notFound();
  }
  // A revision marked takes no import of a grid (planning, estimate, remaining), but the actual
  // costs.
  const all = importOffers(reading.project, reading.revision);
  const offers = kind === undefined ? all : only(all, [kind]);
  const exports = exportOffers(reading.revision);
  const gap = await readMappingGap(offers, account?.permissions);
  const start = startOf(at, offset, kind);
  const { projectId } = revision;
  const list = shownOf(imports);
  return (
    // The banner and the pages of the list compose the changes they make to the address: a filter
    // lifted, a page turned, then a revision chosen goes on from the address last asked.
    <PendingAddress>
      <ContextBanner reading={reading} />
      <Screen density={LEAF_DENSITY["FBS-4.3.4"]}>
        <ExchangesHeader />
        {shown === undefined ? null : (
          <ImportReport key={shown.import_id} projectId={projectId} entry={shown} start={start} />
        )}
        <KindChoice at={at} kind={kind} />
        <ImportPart projectId={projectId} offers={offers} start={start} gap={gap} />
        {/* The pages of the list keep the import shown, and turn from the address last asked. */}
        <ImportList
          imports={list.items}
          total={list.total}
          current={shown?.import_id}
          purged={named.kind === "purged"}
          ofKind={kind !== undefined}
          start={start}
          query={imports.query}
          preferences={kept}
          filters={filters}
          panel={<ImportListFilterPanel filters={filters} refused={list.period} />}
          narrowed={importListNarrowed(filters)}
          refused={imports.refused}
        >
          <ListPages
            list={EXCHANGES_LIST}
            texts="actualCosts.pages.exchanges"
            page={list.page}
            shown={list.items.length}
          />
        </ImportList>
        <ExportPart revision={revision} offers={exports} kind={kind} />
      </Screen>
    </PendingAddress>
  );
}
