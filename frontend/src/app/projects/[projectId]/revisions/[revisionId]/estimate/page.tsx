// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The estimate of a revision (WF-DEV-0050, WF-DEV-0060, US-0220), at the route of its function
 * (`functions.json`): the banner of its reading context (WF-IHM-0020); the hourly rates its
 * calculation lacks and its indicators (`EstimateSummary`), read for the sub-project the address
 * filters; and the grid on the structure the address names — the main one by default, a
 * differential, the own estimate of a risk (US-0500), which the banner names and offers to change,
 * mounted anew for each (#819.3) —, its tasks and their lines, asked and handed the fields it shows
 * alone (`grid-screen.ts`), filtered by a lot or a post of the work breakdown read whole, which the
 * banner says restricts the grid alone: the indicators are those of the whole project, or of its
 * sub-project — as « Écarts seulement » of a differential (US-0700). The rows come in the order of
 * the answer, with the totals of the answer: a header clicked or a search entered changes the
 * address, and this page reads anew (`grid-screen.ts`). The indicators and the rates are read
 * alongside the grid, and so are the categories and the roles a line is chosen from (US-0120) — the
 * server names those a line bears (#305). The grid is entered from the keyboard, and takes a block
 * pasted from a spreadsheet, its tasks and its lines created and deleted, when the structure read
 * lists `edit_estimate` available to the caller (WF-IHM-0040, WF-IHM-0050): on a project in
 * progress the main one lists it unavailable, and its grid is read only, where a differential and
 * the own estimate of a risk list it available (WF-DEV-0050). Its head leads to the workload of the
 * project, a leaf of the estimate with a screen of its own (FBS-4.4.4), in the same context, and,
 * when the project lists the import of an estimate, to the imports and exports, where it is
 * exercised (#521). A refused read of the rates or of the reference data is thrown for the pages of
 * the shell to say, as the grid's; indicators refused as expected are said unavailable, the rest of
 * the screen shown: the screen never shows a figure it did not read. On an amendment or the own
 * estimate of a risk, the commands of the structure — its note when in arrears, « Contractualiser
 * l'avenant », its update and its abandon — are those of the planning (US-4960).
 */
import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { type ReactNode, Suspense } from "react";

import { readEveryPageUnlessRefused } from "@/api/every-page";
import { OPTIONAL_READ_REFUSALS, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import { findOffer } from "@/components/commands/offer";
import { ContextBanner, type Restrictions } from "@/components/context/context-banner";
import type { ProjectReading } from "@/components/context/reading";
import { type CardsSource, indicatorCards } from "@/components/indicator-cards";
import { startReading } from "@/components/start-reading";
import { EstimateSummaryLoading } from "@/components/estimate/estimate-summary";
import { exchangesView, exportMenuView } from "@/components/exchanges/exchanges-link";
import { breakdownChip } from "@/components/grid/breakdown-filter";
import { CardsReading, ReadCardsAnew } from "@/components/grid/cards-reading";
import { TreeFilters } from "@/components/grid/tree-filters";
import { GridReading, StructureSummary } from "@/components/grid/grid-reading";
import { originNames } from "@/components/grid/origin-filter";
import {
  ESTIMATE_FIELDS,
  ESTIMATE_GRID,
  ESTIMATE_SORT_COLUMNS,
  type EstimateReference,
  withoutSubprojectIds,
} from "@/components/grid/estimate";
import { EstimateGrid } from "@/components/grid/estimate-grid";
import { PendingAddress } from "@/components/grid/pending-address";
import { FUNCTION_DENSITY, FUNCTION_ICONS } from "@/components/shell/function-display";
import type { HeaderViews } from "@/components/shell/header-views";
import { OwnEstimateScope, updatedFirstReading } from "@/components/revisions/own-estimate-scope";
import { StructureCommands } from "@/components/revisions/structure-commands";
import { PageHeader, Screen } from "@/components/shell/page-header";
import type { PageSearchParams } from "@/navigation/context";
import { estimateBasis, onBasis } from "@/components/workload/workload-basis";
import { functionHref, leafOf } from "@/navigation/functions";
import { type Permission, requestSession } from "@/session/request";

import { screenMetadata } from "../../../../../title";
import { entryReferenceOf, readEntryExtras } from "../entry-reference";
import { gridAddress, readGridScreen } from "../grid-screen";
import type { RevisionParams } from "../page";
import { GridCard } from "@/components/shell/grid-card";

/** Title the tab with the function, and with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.estimate", projectId);
}

/**
 * A list of the reference data the screen can do without: `undefined` when the API does not find
 * it or refuses it — the roles are the reference's (`resource_settings`), which an estimator may
 * not read —, the rest of the screen shown. Any other answer follows the rule of the reads: the
 * API out of reach, a failure of the service, a lost session are thrown for the shell to say.
 */
async function readOptional<T>(
  operation: string,
  call: () => Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T | undefined> {
  return readUnlessRefused(operation, OPTIONAL_READ_REFUSALS, call);
}

/**
 * The query of a list of the reference data: the deactivated objects too, for a session that bears
 * the permission of modifying that part of the reference — the contract refuses
 * `include_inactive` without it (403) —, the active ones alone otherwise, which an estimator
 * enters on (#351).
 */
function referenceQuery(permissions: readonly Permission[], permission: Permission) {
  return permissions.includes(permission) ? { include_inactive: true } : {};
}

/**
 * The categories, the roles and the sub-projects a line of the estimate is chosen from, as the
 * grid reads them — an identifier, a name, whether it may still be chosen.
 *
 * The categories, the roles, the natures and the tree the dialog « Insérer une ligne » creates a
 * line from (`entry`) cross whole to the browser, and only where the grid is entered (`entered`,
 * which the commands of the screen decide): they are read in the same wave as the others, once the
 * screen says so.
 *
 * The deactivated ones are read too when the session may read them: a line may bear one, which its
 * list keeps; the list of a cell offers the active ones alone (WF-REF-0150) — a sub-project is
 * never deactivated. Without the permission of the reference, a line that bears a deactivated
 * object is not entered on that column, whose list does not know it. The cell names what the line
 * bears by the label the server resolves (#305), whatever these lists hold. A list the API refuses
 * is none: its column is not entered, and the screen stays.
 */
async function readReference(
  projectId: string,
  entered: Promise<boolean>,
): Promise<EstimateReference> {
  const client = serverClient();
  const permissions = (await requestSession())?.permissions ?? [];
  const categoryQuery = referenceQuery(permissions, "cost_settings.write");
  const roleQuery = referenceQuery(permissions, "resource_settings.write");
  const [categories, roles, subprojects, extras] = await Promise.all([
    readEveryPageUnlessRefused("listCostCategories", OPTIONAL_READ_REFUSALS, (page) =>
      client.GET("/reference/cost-categories", {
        params: { query: { ...categoryQuery, ...page } },
      }),
    ),
    readEveryPageUnlessRefused("listResourceRoles", OPTIONAL_READ_REFUSALS, (page) =>
      client.GET("/reference/resource-roles", { params: { query: { ...roleQuery, ...page } } }),
    ),
    readOptional("listSubprojects", () =>
      client.GET("/projects/{project_id}/subprojects", {
        params: { path: { project_id: projectId } },
      }),
    ),
    entered.then((yes) => (yes ? readEntryExtras() : undefined)),
  ]);
  return {
    entry: entryReferenceOf(categories, roles, extras),
    subprojects: subprojects?.map((subproject) => ({
      id: subproject.subproject_id,
      code: subproject.code,
      label: subproject.label,
      active: true,
    })),
    categories: categories?.map((category) => ({
      id: category.cost_category_id,
      label: category.label,
      active: category.is_active,
      kind: category.cost_type_kind,
    })),
    roles: roles?.map((role) => ({
      id: role.resource_role_id,
      label: role.label,
      active: role.is_active,
    })),
  };
}

/**
 * The filters of the screen its indicators do not take: the lot or the post restricts the grid
 * alone, the indicators breaking the whole project down by lot (WF-DEV-0060).
 */
const RESTRICTS: Restrictions = {
  work_package_id: "grid",
  order_item_id: "grid",
  difference: "grid",
};

/** The workload of the project, a leaf of the estimate with a screen of its own (FBS-4.4.4). */
const WORKLOAD = leafOf("FBS-4.4.4");

/** The imports and exports of the project, a leaf of the planning with a screen of its own. */
const EXCHANGES = leafOf("FBS-4.3.4");

/** The spending projection of the project, the other leaf of the estimate (FBS-4.4.5). */
const SPENDING = leafOf("FBS-4.4.5");

/**
 * The title of the grid, and what it holds: the structure, its tasks and lines retained, counted
 * anew with the nodes a gesture reads alone (`StructureSummary`); and the views it leads to
 * (US-4320): the workload and the spending projection of the project and, when the project lists
 * the import of an estimate, the imports and exports (#521), in the same context.
 */
function EstimateHeader({
  summary,
  views,
}: {
  readonly summary: ReactNode;
  readonly views: HeaderViews;
}) {
  const t = useTranslations();
  return (
    <PageHeader
      title={t("functions.estimate")}
      icon={FUNCTION_ICONS.estimate}
      subtitle={summary}
      views={views}
    />
  );
}

/**
 * What corrects the amounts of the grid for inflation: the year of reference and the rate of
 * inflation the revision keeps (`Revision.reference_year`, `Revision.inflation_rate`), which the
 * reading context holds already (WF-IHM-0140); none without a revision, nor for a reader the
 * revision omits the rate for, who does not hold `project_settings.read`.
 */
function inflationOf({ revision }: ProjectReading) {
  return revision?.inflation_rate === undefined
    ? undefined
    : { referenceYear: revision.reference_year, rate: revision.inflation_rate };
}

/** Render the estimate of a revision: what its calculation lacks, its indicators, its grid. */
export default async function EstimatePage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "estimate");
  // What the screen says above its grid — the rates its calculation lacks, its indicators, for the
  // sub-project the address filters —, read and rendered on their own: the grid does not wait for
  // them, nor the address of a filter that leaves them as they are (#3630); `ReadCardsAnew` shows
  // them, read anew once the writes of the grid answered (US-3920).
  const cards: CardsSource = {
    kind: "estimate",
    projectId: revision.projectId,
    revisionId: revision.revisionId,
    scope: at.context.parameters.get("subproject_id") ?? null,
  };
  const summary = startReading(indicatorCards(cards));
  const read = readGridScreen(at, {
    key: ESTIMATE_GRID.key,
    sortable: ESTIMATE_SORT_COLUMNS,
    fields: ESTIMATE_FIELDS,
    byBreakdown: true,
    byDifference: true,
    byOrigin: true,
    chooses: true,
  });
  const [screen, reference] = await Promise.all([
    read,
    readReference(
      revision.projectId,
      // A screen that fails fails the page; this wave then reads nothing more.
      read.then(
        (each) => each.commands.has("edit_estimate"),
        () => false,
      ),
    ),
  ]);
  // The sub-project of a line is entered from the list of the project, in a revision open to
  // entry: elsewhere, its identifier does not cross to the browser, its label alone shown.
  // An own estimate in arrears is entered all the same: its first entry updates it (US-3140).
  const editable = screen.commands.has("edit_estimate") || screen.gated.has("edit_estimate");
  const subprojectsEntered = editable && reference.subprojects !== undefined;
  // One address asked for the whole screen: the structure chosen in the banner and a sort or a
  // filter of the grid compose, whichever comes first (défaut n° 20 de `typescript.md`).
  return (
    <PendingAddress>
      <GridReading>
        <CardsReading>
          <ContextBanner
            reading={screen.reading}
            restricts={RESTRICTS}
            structure={screen.structures}
            base={screen.base}
            breakdown={breakdownChip(screen.breakdownFilter, screen.breakdown?.items)}
            difference={screen.difference}
          />
          <Screen density={FUNCTION_DENSITY.estimate} fill>
            <EstimateHeader
              summary={
                <StructureSummary
                  page={screen.id}
                  grid="estimate"
                  label={screen.label}
                  totals={screen.nodes.totals}
                />
              }
              views={{
                workload: onBasis(
                  functionHref(WORKLOAD, at.context),
                  estimateBasis(screen.reading.project),
                ),
                spending: onBasis(
                  functionHref(SPENDING, at.context),
                  estimateBasis(screen.reading.project),
                ),
                exchanges: exchangesView(
                  screen.reading.project,
                  screen.reading.revision,
                  "estimate",
                  at.context,
                  EXCHANGES,
                ),
                exportMenu: exportMenuView(
                  screen.reading.revision,
                  "estimate",
                  screen.read.structure_id,
                  screen.read.kind,
                ),
              }}
            />
            {/* The indicators take the sub-project the address filters: another one is a new
                boundary, which says them loading rather than keeping the figures of the other. */}
            <Suspense
              key={at.context.parameters.get("subproject_id") ?? ""}
              fallback={<EstimateSummaryLoading />}
            >
              <ReadCardsAnew content={summary} source={cards} />
            </Suspense>
            <OwnEstimateScope
              structure={screen.read}
              commands={screen.commands}
              gated={screen.gated}
              revision={revision}
              version={screen.structureVersion}
              head={
                <StructureCommands
                  structure={screen.structures?.read}
                  version={screen.structureVersion}
                  commands={screen.commands}
                  mergeOffer={findOffer(
                    screen.reading.revision?.available_commands ?? [],
                    "merge_structure",
                  )}
                  revision={revision}
                />
              }
            >
              <GridCard fill>
                <EstimateGrid
                  key={screen.structure.structure_id}
                  page={screen.id}
                  updatedFirst={updatedFirstReading(screen.read, screen.commands, screen.gated)}
                  nodes={subprojectsEntered ? screen.nodes : withoutSubprojectIds(screen.nodes)}
                  structure={screen.structure}
                  structureVersion={screen.structureVersion}
                  filters={screen.filters}
                  reference={reference}
                  editable={editable}
                  tasksEditable={
                    screen.commands.has("edit_planning") || screen.gated.has("edit_planning")
                  }
                  query={screen.query}
                  preferences={screen.preferences}
                  differential={screen.differential}
                  comparing={screen.base?.chosen !== undefined}
                  origins={originNames(screen.origin)}
                  treeFilters={
                    <TreeFilters
                      breakdown={screen.breakdown}
                      difference={screen.difference}
                      differential={screen.differential}
                      origin={screen.origin}
                    />
                  }
                  inflation={inflationOf(screen.reading)}
                />
              </GridCard>
            </OwnEstimateScope>
          </Screen>
        </CardsReading>
      </GridReading>
    </PendingAddress>
  );
}
