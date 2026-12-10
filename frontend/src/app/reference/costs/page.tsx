// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of the costs (FBS-3.1, US-0250), outside any project: the currency of the
 * installation, every amount expressed in it (WF-REF-0140); the name of the company is not here:
 * it stands in the card of the installation (FBS-1.6, US-2120); then, stacked one under the
 * other in a page that scrolls, as the settings of the resources are (US-0570, #1044), the
 * natures and the categories of cost (FBS-3.1.1), two dense grids searched, filtered, sorted and
 * paged by the server, as the address asks under the names of each grid (#510), and the grid of
 * the hourly rates (FBS-3.1.2), a row for each category of labour and a column for each year, on
 * the dense grid, searched, filtered on the state of its categories and on the bounds of the rate
 * of a year, sorted and paged by the server under the names of the contract (#509, #545), its
 * cells entered where the session may modify the cost settings (WF-REF-0050). Each grid keeps a
 * height of its own, no taller than the window; its size is the rows per page the account chose
 * for it (WF-IHM-0060). Every figure as the API gives it: the front computes, sorts, filters and
 * pages nothing.
 *
 * The screen of reference of EP-25 (US-2080, #3071): each section in its card (`ReferenceCard`),
 * the creation of a nature or a category filled at the right of the title of its card, offered on
 * an empty list too; the card of the rates without a command beside its title, the column of a year
 * added from the end of the bar of its grid.
 *
 * The block « Activités » (WF-REF-0200, EP-43, US-4150) stands between the categories and the
 * rates: a flat list of the activities, read as the natures and the categories are — under its own
 * names in the address, the deactivated ones only for a session that may modify the cost
 * settings —, empty on an installation that declares none, where it is the only trace of the
 * activities, with its command of creation.
 *
 * Each list and the grid show the state their own filter says (WF-REF-0150, US-2090): the active
 * objects alone by default, said by the chip « Actifs (par défaut) », the deactivated ones alone,
 * or every one, the chip lifted — the address says it under the name of each grid, else the account
 * kept it with the settings of the grid (`stateOf`); the screen has no switch of its own, and
 * `include_inactive` in its address is no longer read (#3076). Only a session that bears the
 * permission of modifying the cost settings is offered the filter, without which the contract
 * refuses the deactivated objects (403): another reads the active ones alone. Each nature and each
 * category carries the command that reactivates it, as the server lists it. The categories are
 * filtered by a nature chosen among the active ones, read whole as a list of choices is (#303). A
 * session that may modify the cost settings creates and modifies the natures and the categories,
 * and deactivates them as each lists it (EP-02/L43a), the form of a category reading the type of
 * every nature, deactivated ones included (EP-02/L42g), and offering the active ones alone,
 * whatever the lists show; the service keeps what is written, and the screen shows no mock-up
 * notice. Bounds of the rate the API refuses (422) leave the grid unread, the bound said at its
 * field; any other read the API refuses, or cannot answer, is thrown for the pages of the shell to
 * say.
 */
import { Coins } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { components } from "@/api/generated/schema";
import { readEveryPage, readEveryPageUnlessRefused } from "@/api/every-page";
import {
  type ExpectedRefusal,
  OPTIONAL_READ_REFUSALS,
  readOrFail,
  type ReadOrRefused,
  readOrRefused,
} from "@/api/problem";
import { serverClient } from "@/api/server";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { platformOffer } from "@/components/commands/offer";
import {
  bounded,
  readBounds,
  readValues,
  type RefusedBounds,
  refusedBounds,
} from "@/components/grid/filters";
import { PendingAddress } from "@/components/grid/pending-address";
import { asked, CONTRACT_ADDRESS, type GridQuery, readGridQuery } from "@/components/grid/query";
import {
  ACTIVITY_ADDRESS,
  ACTIVITY_GRID_KEY,
  ACTIVITY_SORTS,
  ACTIVITY_STATE,
  type ActivitySort,
} from "@/components/reference/activity-grids";
import { ActivityList } from "@/components/reference/activity-lists";
import {
  given,
  identifierOf,
  type KeptGrids,
  stateOf,
  stateQuery,
} from "@/components/reference/address";
import {
  CATEGORY_COST_TYPE,
  CATEGORY_STATE,
  COST_CATEGORY_ADDRESS,
  COST_CATEGORY_GRID_KEY,
  COST_CATEGORY_SORTS,
  COST_TYPE_ADDRESS,
  COST_TYPE_GRID_KEY,
  COST_TYPE_KIND_VALUES,
  COST_TYPE_KINDS,
  COST_TYPE_SORTS,
  COST_TYPE_STATE,
  type CostCategorySort,
  type CostTypeKind,
  type CostTypeSort,
} from "@/components/reference/cost-grids";
import { type CostType, type NatureChoice, natureChoice } from "@/components/reference/cost-kinds";
import {
  CostCategoryList,
  CostTypeList,
  RateFilterBar,
  type RateFilters,
} from "@/components/reference/cost-lists";
import {
  RATE_ACTIVITY,
  RATE_COLUMN,
  RATE_GRID_KEY,
  RATE_SORTS,
  RATE_STATE,
  RATE_YEAR,
  type RateSort,
  yearOf,
} from "@/components/reference/rate-columns";
import { RateActivityChoice } from "@/components/reference/rate-activity";
import { type HourlyRateGrid, RateGrid } from "@/components/reference/rate-grid";
import { BoundsRefused, ReferenceCard } from "@/components/reference/section";
import { FUNCTION_DENSITY, FUNCTION_ICONS, LEAF_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { buttonVariants } from "@/components/ui/button";
import { leafOf } from "@/navigation/functions";
import { type PageSearchParams, pageSearch, type SearchParameters } from "@/navigation/context";
import { offsetOf } from "@/navigation/pages";
import { type Permission, requestSession } from "@/session/request";

import { screenMetadata } from "../../title";
import { consultOrNotFound } from "../guard";
import { readReferenceSettings } from "../settings";

type ReferenceSettings = components["schemas"]["ReferenceSettings"];
type Activity = components["schemas"]["Activity"];

/** Title the tab with the function. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("functions.costSettings");
}

/**
 * The leaf of the correspondence of the actual costs, which the screen leads to (`make screens`).
 */
const MAPPING = leafOf("FBS-3.1.3");
const MappingIcon = LEAF_ICONS["FBS-3.1.3"];

/** The refusal of the bounds of the rate: an upper bound below the lower one (#545). */
const BOUNDS_REFUSED = [{ status: 422, code: "VALIDATION_FAILED" }] as const;

/**
 * The bounds of the rate of a year, under the names of the contract: asked only with their year,
 * without which the contract refuses them.
 */
function rateBounds({ year, rate }: RateFilters) {
  return year === undefined || !bounded(rate)
    ? {}
    : { rate_year: year, ...given("rate_min", rate.min), ...given("rate_max", rate.max) };
}

/** What the page asks of each list, as its address and the session say. */
interface CostQueries {
  /** Whether the session may modify the cost settings, and so reads the deactivated objects. */
  readonly editable: boolean;
  readonly rates: GridQuery<RateSort>;
  readonly rateOffset: number | undefined;
  readonly rateFilters: RateFilters;
  /** The activity the address asks the grid for, if it names one; to be found in the reference. */
  readonly rateActivity: string | undefined;
  readonly types: GridQuery<CostTypeSort>;
  readonly typeOffset: number | undefined;
  readonly kinds: readonly CostTypeKind[];
  readonly typeState: boolean | undefined;
  readonly categories: GridQuery<CostCategorySort>;
  readonly categoryOffset: number | undefined;
  readonly nature: string | undefined;
  readonly categoryState: boolean | undefined;
  readonly activities: ActivityQuery;
}

/** What the page asks of the list of the activities. */
interface ActivityQuery {
  readonly grid: GridQuery<ActivitySort>;
  readonly offset: number | undefined;
  readonly state: boolean | undefined;
}

/** What the page asks of the activities: its address, the sort their grid keeps, their state. */
function readActivityQuery(
  search: SearchParameters,
  grids: KeptGrids | undefined,
  state: boolean | undefined,
): ActivityQuery {
  return {
    grid: readGridQuery(
      search,
      ACTIVITY_SORTS,
      grids?.[ACTIVITY_GRID_KEY]?.sort,
      ACTIVITY_ADDRESS,
      grids?.[ACTIVITY_GRID_KEY]?.page_size,
    ),
    offset: offsetOf(search.get(ACTIVITY_ADDRESS.offset)),
    state,
  };
}

/**
 * What the grid of the rates is filtered on: the state, and the bounds of the rate of a year — none
 * without a year the contract takes, which they go with.
 */
function readRateFilters(search: SearchParameters, state: boolean | undefined): RateFilters {
  const year = yearOf(search.get(RATE_YEAR));
  return {
    state,
    year,
    rate:
      year === undefined
        ? { min: undefined, max: undefined }
        : readBounds(search, RATE_COLUMN, "money"),
  };
}

/** What the page asks of each list, from its address, the sort each grid keeps and the session. */
function readQueries(
  search: SearchParameters,
  grids: KeptGrids | undefined,
  permissions: readonly Permission[],
): CostQueries {
  // The state each list shows: the address's, else the one its grid keeps, else the active alone.
  const state = (name: string, key: string) =>
    stateOf(search, name, grids?.[key]?.filters?.[name], permissions, "cost_settings.write");
  return {
    editable: platformOffer(permissions, "cost_settings") !== undefined,
    rates: readGridQuery(
      search,
      RATE_SORTS,
      grids?.[RATE_GRID_KEY]?.sort,
      CONTRACT_ADDRESS,
      grids?.[RATE_GRID_KEY]?.page_size,
    ),
    rateOffset: offsetOf(search.get(CONTRACT_ADDRESS.offset)),
    rateFilters: readRateFilters(search, state(RATE_STATE, RATE_GRID_KEY)),
    rateActivity: identifierOf(search, RATE_ACTIVITY),
    types: readGridQuery(
      search,
      COST_TYPE_SORTS,
      grids?.[COST_TYPE_GRID_KEY]?.sort,
      COST_TYPE_ADDRESS,
      grids?.[COST_TYPE_GRID_KEY]?.page_size,
    ),
    typeOffset: offsetOf(search.get(COST_TYPE_ADDRESS.offset)),
    kinds: readValues(search, COST_TYPE_KINDS, COST_TYPE_KIND_VALUES),
    typeState: state(COST_TYPE_STATE, COST_TYPE_GRID_KEY),
    categories: readGridQuery(
      search,
      COST_CATEGORY_SORTS,
      grids?.[COST_CATEGORY_GRID_KEY]?.sort,
      COST_CATEGORY_ADDRESS,
      grids?.[COST_CATEGORY_GRID_KEY]?.page_size,
    ),
    categoryOffset: offsetOf(search.get(COST_CATEGORY_ADDRESS.offset)),
    nature: identifierOf(search, CATEGORY_COST_TYPE),
    categoryState: state(CATEGORY_STATE, COST_CATEGORY_GRID_KEY),
    activities: readActivityQuery(search, grids, state(ACTIVITY_STATE, ACTIVITY_GRID_KEY)),
  };
}

/**
 * The activity the address asks the grid of the rates for, among the active ones, else — for a
 * session that may read them, which the contract refuses the deactivated ones otherwise — among
 * the deactivated ones, whose rates stay readable and correctable (`RateActivity`, WF-REF-0210).
 * None when the address names none, or one the reference does not know or the session cannot read:
 * the grid is then read as the default rate.
 */
async function chosenActivity(
  client: ReturnType<typeof serverClient>,
  { rateActivity, editable }: CostQueries,
  actives: readonly Activity[] | undefined,
): Promise<Activity | undefined> {
  // A list refused (undefined) is not an empty one: the read with the deactivated ones, a
  // superset of it, is refused too, and is not asked.
  if (rateActivity === undefined || actives === undefined) {
    return undefined;
  }
  const named = ({ activity_id }: Activity) => activity_id === rateActivity;
  const active = actives.find(named);
  if (active !== undefined || !editable) {
    return active;
  }
  const every = await readEveryPageUnlessRefused("listActivities", OPTIONAL_READ_REFUSALS, (page) =>
    client.GET("/reference/activities", { params: { query: { include_inactive: true, ...page } } }),
  );
  return every?.find(named);
}

/**
 * Read the grid of the hourly rates, the natures, the categories and the activities of the pages
 * the address asks, each in the state its filter says, and every active nature, which the filter of
 * the categories and the form of a category offer — and, for a session that modifies the
 * categories, every nature deactivated ones included, whose types the form of a category compares
 * (#577): a category under a deactivated nature is offered the active natures of its type. Read
 * only by a session that may modify the settings (403 otherwise).
 */
async function readCosts(queries: CostQueries) {
  const client = serverClient();
  const { editable } = queries;
  // Every active activity, read whole as a list of choices is: what the selector above the grid of
  // the rates offers, and what an installation without any activity leaves empty (WF-REF-0200).
  // A refusal of the list (404) leaves it empty, as everywhere the activities are read, but stays
  // distinct from an empty list for the activity the address names.
  const everyActive = readEveryPageUnlessRefused("listActivities", OPTIONAL_READ_REFUSALS, (page) =>
    client.GET("/reference/activities", { params: { query: page } }),
  );
  const actives = await everyActive;
  const chosen = await chosenActivity(client, queries, actives);
  const read = await Promise.all([
    readOrRefused("getHourlyRateGrid", BOUNDS_REFUSED, () =>
      client.GET("/reference/hourly-rates", {
        params: {
          query: {
            ...asked(queries.rates, queries.rateOffset),
            ...stateQuery(queries.rateFilters.state, editable),
            ...rateBounds(queries.rateFilters),
            ...given(RATE_ACTIVITY, chosen?.activity_id),
          },
        },
      }),
    ),
    readOrFail("listCostTypes", () =>
      client.GET("/reference/cost-types", {
        params: {
          query: {
            ...asked(queries.types, queries.typeOffset),
            ...(queries.kinds.length === 0 ? {} : { kinds: [...queries.kinds] }),
            ...stateQuery(queries.typeState, editable),
          },
        },
      }),
    ),
    readOrFail("listCostCategories", () =>
      client.GET("/reference/cost-categories", {
        params: {
          query: {
            ...asked(queries.categories, queries.categoryOffset),
            ...given("cost_type_id", queries.nature),
            ...stateQuery(queries.categoryState, editable),
          },
        },
      }),
    ),
    readOrFail("listActivities", () =>
      client.GET("/reference/activities", {
        params: {
          query: {
            ...asked(queries.activities.grid, queries.activities.offset),
            ...stateQuery(queries.activities.state, editable),
          },
        },
      }),
    ),
    readEveryPage("listCostTypes", (page) =>
      client.GET("/reference/cost-types", { params: { query: page } }),
    ),
    editable
      ? readEveryPage("listCostTypes", (page) =>
          client.GET("/reference/cost-types", {
            params: { query: { include_inactive: true, ...page } },
          }),
        )
      : undefined,
  ]);
  const choices = offered(actives ?? [], chosen).map(({ activity_id, code, label, is_active }) => ({
    id: activity_id,
    code,
    label,
    active: is_active,
  }));
  return [...read, { choices, chosen: chosen?.activity_id }] as const;
}

/**
 * The title of the screen, the currency every amount of it is expressed in, and the link to the
 * correspondence of the actual costs.
 */
function CostsHeader({ settings }: { readonly settings: ReferenceSettings }) {
  const t = useTranslations();
  return (
    <PageHeader
      title={t("functions.costSettings")}
      icon={FUNCTION_ICONS.cost_settings}
      subtitle={t("reference.currency", { currency: settings.currency_code })}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <CommandTooltip label={t(MAPPING.label)} help={t("commands.openActualCostMapping.help")}>
            <Link
              href={MAPPING.route}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <MappingIcon aria-hidden="true" />
              {t(MAPPING.label)}
            </Link>
          </CommandTooltip>
        </div>
      }
    />
  );
}

/**
 * What the filters of the grid of the rates offer of its reading: the years of the grid to bound
 * the rate of; the grid unread, its bounds refused, the year the address names, and the lower bound
 * the refusal names.
 */
function rateFiltered(
  rates: ReadOrRefused<HourlyRateGrid, ExpectedRefusal>,
  { year }: RateFilters,
): { readonly years: readonly number[]; readonly refused: RefusedBounds | undefined } {
  return rates.kind === "read"
    ? { years: rates.data.years, refused: undefined }
    : {
        years: year === undefined ? [] : [year],
        refused: refusedBounds(rates.problem.fields ?? []),
      };
}

/**
 * Every nature, deactivated ones included, each with its type, which the form of a category
 * compares; none for a session that does not write, which has no form.
 */
function typesOf(typed: readonly CostType[] | undefined): NatureChoice[] | undefined {
  return typed?.map(natureChoice);
}

/**
 * The card of the grid of the hourly rates, with its filters. It has no command at the right of its
 * title: the column of a year is added from the end of the bar of its grid (#3071, `RateGrid`).
 */
function RatesSection({ children }: { readonly children: ReactNode }) {
  const t = useTranslations("reference.rates");
  return (
    <ReferenceCard title={t("title")} icon={Coins}>
      {children}
    </ReferenceCard>
  );
}

/**
 * What the selector offers: the active activities, and the one chosen when it is deactivated, so
 * that its option stays there, marked.
 */
function offered(actives: readonly Activity[], chosen: Activity | undefined): readonly Activity[] {
  return chosen === undefined || chosen.is_active ? actives : [...actives, chosen];
}

/**
 * The settings of the grid of the activities the account keeps, if it keeps any. A function of its
 * own, against the siblings' inline reading: one more `??` in the page passes its complexity (14).
 */
function activityPreferences(grids: KeptGrids | undefined) {
  return grids?.[ACTIVITY_GRID_KEY] ?? undefined;
}

/** Render the settings of the costs: rates, natures, categories and activities. */
export default async function CostSettingsPage({
  searchParams,
}: {
  searchParams: Promise<PageSearchParams>;
}) {
  const [search, session] = await Promise.all([
    searchParams.then((asked) => pageSearch(asked)),
    requestSession(),
  ]);
  consultOrNotFound(session, "/reference/costs");
  const permissions = session?.permissions ?? [];
  const grids = session?.display_preferences?.grids ?? undefined;
  const queries = readQueries(search, grids, permissions);
  const { editable } = queries;
  const [settings, [rates, types, categories, activities, natures, typed, selector]] =
    await Promise.all([readReferenceSettings(), readCosts(queries)]);
  // The filters of the rates: in the bar of their grid, or above the sentence that stands for it.
  const rateBar = (
    <RateFilterBar
      filters={queries.rateFilters}
      editable={editable}
      {...rateFiltered(rates, queries.rateFilters)}
    />
  );
  return (
    <Screen density={FUNCTION_DENSITY.cost_settings}>
      <PendingAddress>
        <CostsHeader settings={settings} />
        <CostTypeList
          rows={types.items}
          page={types.meta}
          query={queries.types}
          preferences={grids?.[COST_TYPE_GRID_KEY] ?? undefined}
          state={queries.typeState}
          editable={editable}
          kinds={queries.kinds}
        />
        <CostCategoryList
          rows={categories.items}
          page={categories.meta}
          query={queries.categories}
          preferences={grids?.[COST_CATEGORY_GRID_KEY] ?? undefined}
          state={queries.categoryState}
          editable={editable}
          natures={natures.map(natureChoice)}
          every={typesOf(typed)}
          nature={queries.nature}
        />
        <ActivityList
          rows={activities.items}
          page={activities.meta}
          query={queries.activities.grid}
          preferences={activityPreferences(grids)}
          state={queries.activities.state}
          editable={editable}
        />
        <RatesSection>
          <RateActivityChoice activities={selector.choices} chosen={selector.chosen} />
          {rates.kind === "read" ? (
            <RateGrid
              grid={rates.data}
              currency={settings.currency_code}
              editable={editable}
              query={queries.rates}
              preferences={grids?.[RATE_GRID_KEY] ?? undefined}
              filters={queries.rateFilters}
              panel={rateBar}
              activity={selector.chosen}
            />
          ) : (
            <>
              {rateBar}
              <BoundsRefused />
            </>
          )}
        </RatesSection>
      </PendingAddress>
    </Screen>
  );
}
