// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a grid of the structure of a revision reads before it shows — the planning, the
 * estimate, the remaining to commit —, the same for each (EP-02, « Grille dense »): the reading
 * context of the address (WF-IHM-0020), the structure of the revision it reads — the one the
 * address names (`structure`) on the planning and the estimate, the main one by default and on
 * every other grid (US-0500) —, its version and its commands, and its nodes as the address asks
 * them — the sort, the search, the filtered sub-project, the progress of the tasks the screen
 * narrows to, what a view that is no grid has the server select (`narrowed`), the lot or the post a
 * grid that filters by them retains (`byBreakdown`), all named as the contract names them —, the
 * sort the account keeps for the grid when the address asks none. A grid asks the server what to
 * render (`kinds`): the planning, the tasks alone; and, of each node, the fields it reads alone
 * (`fields`). A grid filtered by a lot or a post reads the work breakdown whole besides, which
 * offers them (`getWorkBreakdown`): the screen does without it, and offers no filter, when the API
 * refuses it — unless the screen needs it otherwise (`needsBreakdown`). A project or a revision the
 * API does not find is not found, as at the other screens of a project; so is a structure the
 * address names that the revision does not list.
 *
 * A grid that compares — the planning, the estimate, the remaining to commit — reads the comparison
 * of its revision to the base its address names (`base_revision_id`, `compareRevisions`) in place
 * of its structure, when it reads the main one, with the same filters, the same sort, the same
 * search and the same fields: its rows bear the mark of a differential (US-2330) — and, for the
 * remaining to commit, every node in difference its progress filter leaves out besides
 * (`include_differences`, US-2340); on another structure, it reads its structure, compared to
 * nothing. A base that is no marked revision of the project is refused by the API, and said as any
 * refusal of a read: a revision of another project is not found, a revision under way is an
 * unexpected answer (`readOrFail`), never a grid half read.
 */
import "server-only";

import { randomUUID } from "node:crypto";

import { notFound } from "next/navigation";

import type { components } from "@/api/generated/schema";
import { readEveryPageUnlessRefused } from "@/api/every-page";
import {
  type Answer,
  type ExpectedRefusal,
  OPTIONAL_READ_REFUSALS,
  readOrFail,
  readOrRefused,
  UnexpectedAnswer,
} from "@/api/problem";
import { serverClient } from "@/api/server";
import type { ChartProvenance } from "@/components/chart/chart";
import { type ProjectReading, readProjectContext } from "@/components/context/reading";
import { type BaseChoices, baseOptions } from "@/components/context/revision";
import {
  type ListedStructure,
  listedStructure,
  STRUCTURE_PARAMETER,
  type StructureChoices,
  type StructureKind,
} from "@/components/context/structure";
import {
  type BreakdownChoices,
  type BreakdownFilter,
  breakdownQuery,
  readBreakdownFilter,
} from "@/components/grid/breakdown-filter";
import {
  type LineField,
  type NodeField,
  type NodeFields,
  type NodeFilters,
  type NodeKind,
  type NodeRow,
  type NodeRows,
  type NodesAnswer,
  type NodeSortColumn,
  projectNodes,
  type StructurePath,
  type TaskField,
} from "@/components/grid/nodes";
import {
  differenceQuery,
  type DifferenceValue,
  readDifferenceFilter,
} from "@/components/grid/difference-filter";
import {
  type OriginChoices,
  type OriginFilter,
  originQuery,
  type OriginRisk,
  readOriginFilter,
  retainedOrigin,
} from "@/components/grid/origin-filter";
import { type BreakdownItem, breakdownItems } from "@/components/grid/planning-attachment";
import { type GridQuery, readGridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { startReading } from "@/components/start-reading";
import { askComparedNodes, askStructureNodes } from "@/components/grid/structure-nodes";
import {
  type PageSearchParams,
  pageSearch,
  type ProjectContext,
  readContext,
  readsBase,
  type NamedSearchParameters,
} from "@/navigation/context";
import { requestSession } from "@/session/request";

import type { RevisionParams } from "./page";

/** A command of entry a structure lists (`CostStructure.available_commands`). */
export type StructureCommand = components["schemas"]["StructureCommand"];

/** The address of a screen of a revision, and the context it names. */
export interface GridAddress {
  readonly revision: RevisionParams;
  readonly pathname: string;
  readonly address: NamedSearchParameters;
  readonly context: ProjectContext;
}

/**
 * The address of the screen of a function of a revision — `planning`, `estimate` —, and the
 * context it names: an address that names no project or no revision is not found before the
 * API is asked anything.
 */
export function gridAddress(
  revision: RevisionParams,
  search: PageSearchParams,
  segment: string,
): GridAddress {
  const pathname = `/projects/${revision.projectId}/revisions/${revision.revisionId}/${segment}`;
  const address = pageSearch(search);
  const context = readContext(pathname, address);
  if (context === undefined) {
    notFound();
  }
  return { revision, pathname, address, context };
}

/**
 * What a grid is: the key of its settings, the columns it sorts, what it renders, and the fields
 * of a node it reads — `N` of the node, `T` of its task, `L` of its line.
 */
export interface GridReading<N extends NodeField, T extends TaskField, L extends LineField> {
  readonly key: string;
  readonly sortable: readonly NodeSortColumn[];
  /** What the server is to render; every kind of node when none is given. */
  readonly kinds?: readonly NodeKind[];
  /** The fields of each node the grid reads, besides those every grid reads. */
  readonly fields: NodeFields<N, T, L>;
  /**
   * The states of the tasks the screen narrows the reading to — the remaining to commit, the tasks
   * started unless the address asks more (WF-RAE-0040) —; every task when none is given.
   */
  readonly progress?: NonNullable<NodeFilters["progress"]>;
  /**
   * Whether a comparison read for the grid retains besides, under `progress`, every node in
   * difference that it leaves out (`include_differences`) — the remaining to commit, where a line
   * in difference of a task not started is shown unasked (WF-IHM-0150) —; not, when none is given,
   * nor out of a comparison.
   */
  readonly exposesDifferences?: boolean;
  /**
   * What the server is to select of the tasks for a view that is not a grid — the summaries down
   * to a level for the task tree, the tasks of a timeline (#463) —, the view selecting nothing.
   */
  readonly narrowed?: Pick<NodeFilters, "summaries_only" | "max_level" | "timeline_id">;
  /**
   * Whether the grid is filtered by a lot or a post of the work breakdown — the planning
   * (WF-PLA-0080), the estimate (WF-DEV-0050) —, which the address names (`work_package_id`,
   * `order_item_id`) and the work breakdown read whole offers; not, when none is given.
   */
  readonly byBreakdown?: boolean;
  /**
   * Whether the grid offers « Écarts seulement » (`difference`, US-0700) — the planning and the
   * estimate —, which the address names and the server applies, on a differential and on the own
   * estimate of a risk (US-3140) alone: the main structure bears no difference, and read as if the
   * address said nothing of it. Not offered, when none is given.
   */
  readonly byDifference?: boolean;
  /**
   * Whether the grid is filtered by the risks occurred (`is_from_risk`, `origin_risk_ids`, US-1020)
   * — the planning and the estimate —, which the address names and the server applies, and marks
   * the nodes a risk merged, naming it among the risks the project lists as occurred. Not offered,
   * when none is given.
   */
  readonly byOrigin?: boolean;
  /**
   * Whether the screen cannot do without the work breakdown, as the reading context says — the
   * planning, where the attachment of a task is entered (WF-PLA-0170) —: a refusal of it then
   * fails the screen, as any read it needs. Never, when none is given. It is judged on the reading
   * context, `edits`, not on the structure (`commands`): it is asked while the structure is read,
   * and only on a refusal, so that it errs on the side of failing a screen the structure would
   * have read only.
   */
  readonly needsBreakdown?: (reading: ProjectReading) => boolean;
  /**
   * Whether the grid reads the structure its address names (`structure`) — the planning and the
   * estimate, on a differential or the own estimate of a risk as on the main structure (US-0500) —;
   * the main structure alone when none is given — the remaining to commit, which only the main one
   * bears (WF-RAE-0040).
   */
  readonly chooses?: boolean;
}

/**
 * What a grid of a revision shows: its context, its structure, the rows of the answer as the
 * grid reads them and the totals of the answer, its settings. The answer whole stays here.
 */
export interface GridScreen<Row> {
  /**
   * What tells this reading of the page from any other: the reading of the nodes alone that follows
   * a gesture belongs to the page it was asked over, and to no other (`grid-reading.tsx`, US-5740).
   */
  readonly id: string;
  readonly reading: ProjectReading;
  /** The label of the structure read. */
  readonly label: string;
  /** What the structure read is: the main one, a differential, the own estimate of a risk. */
  readonly kind: StructureKind;
  /**
   * Whether the nodes bear a difference: a differential, or the own estimate of a risk not yet
   * occurred; not the main structure, nor the own estimate of an occurred risk, which is consumed.
   */
  readonly differential: boolean;
  /**
   * The structure read, which a computed cell names to ask what its value depends on, and which the
   * grid is mounted for: the grid of another structure starts anew (#819.3).
   */
  readonly structure: StructurePath;
  /**
   * The version of the structure read, which every write of the grid goes on from (#201, #819.7).
   */
  readonly structureVersion: number;
  /** The planning start date of the structure read (`CostStructure.planning_start_on`). */
  readonly planningStart: string;
  /**
   * The structure read and those of the revision, which the banner names and offers; none for a
   * grid that reads the main structure alone (`GridReading.chooses`).
   */
  readonly structures: StructureChoices | undefined;
  /** The structure read as the server lists it, on every grid: what says an amendment is late. */
  readonly read: ListedStructure;
  /**
   * The base the grid is compared to and those the banner offers, on a grid that compares read on
   * the main structure (US-2330); none on any other, where the banner offers no base.
   */
  readonly base: BaseChoices | undefined;
  /**
   * The commands of entry the structure read lists available to the caller: what the grid offers —
   * the entry of its cells, the gestures of the structure, the paste —, whatever the phase of the
   * project, which the front does not deduce (WF-IHM-0090). A grid whose command is not in it is
   * read only.
   */
  readonly commands: ReadonlySet<StructureCommand>;
  /**
   * The entry commands the structure lists unavailable for the sole reason that it is out of date
   * (`own_estimate_up_to_date`): the grid is entered all the same, its first entry updating the own
   * estimate (`OwnEstimateScope`, US-3140).
   */
  readonly gated: ReadonlySet<StructureCommand>;
  readonly nodes: NodeRows<Row>;
  /**
   * The level of the deepest summary of the structure, whatever the reading retains
   * (`meta.summary_depth`): the depths the task tree offers (#494).
   */
  readonly summaryDepth: number;
  /**
   * The instant of the last calculation of the dates of the structure read (`meta.scheduled_at`),
   * which the exported images of the planning name (WF-IHM-0130).
   */
  readonly scheduledAt: string;
  /**
   * What the reading asked of the nodes besides their fields and their sort — the kinds, the
   * search, the filters —, as it was sent: one that asks any has totals of its own, never those
   * of the structure a write answers, and reads them anew (`NodesWritten.totals`, #218).
   */
  readonly filters: NodeFilters;
  readonly query: GridQuery<NodeSortColumn>;
  readonly preferences: GridPreferences | undefined;
  /**
   * The lots and the posts a grid filtered by them offers, and the one the address names; none for
   * a grid that is not (`GridReading.byBreakdown`), nor when the API refuses the work breakdown.
   */
  readonly breakdown: BreakdownChoices | undefined;
  /**
   * The lot or the post the reading retains, as the address names it, whether the work breakdown
   * was read or not: the banner shows it active all the same.
   */
  readonly breakdownFilter: BreakdownFilter | undefined;
  /**
   * The differences the reading retains, as the address names them, on a differential of a grid
   * that offers the filter (`GridReading.byDifference`); none otherwise.
   */
  readonly difference: readonly DifferenceValue[] | undefined;
  /**
   * The risks occurred the grid is filtered by (`GridReading.byOrigin`) and the filter the address
   * names; none for a grid that is not.
   */
  readonly origin: OriginChoices | undefined;
}

/** A structure of a revision, as `listCostStructures` lists it. */
type CostStructure = components["schemas"]["CostStructure"];

/**
 * The main structure of a revision, among those it lists. A revision without one, which the
 * contract rules out, is an unexpected answer, not an empty screen.
 */
export function mainStructure(structures: readonly CostStructure[]): CostStructure {
  const main = structures.find((structure) => structure.kind === "main");
  if (main === undefined) {
    throw new UnexpectedAnswer("listCostStructures", 200);
  }
  return main;
}

/**
 * The structure of the revision a grid reads, among those it lists: the one the address names, for
 * a grid that reads it (`chooses`), the main one when it names none — and for any other grid. A
 * structure the address names that the revision does not list is not found. A revision without a
 * main structure, which the contract rules out, is an unexpected answer, not an empty grid.
 */
function readStructure(
  structures: readonly CostStructure[],
  at: GridAddress,
  chooses: boolean,
): CostStructure {
  const main = mainStructure(structures);
  const named = namedStructure(at, chooses);
  return named === undefined
    ? main
    : (structures.find((structure) => structure.structure_id === named) ?? notFound());
}

/** The structure the address names, for a grid that reads it; none, and it reads the main one. */
function namedStructure({ address }: GridAddress, chooses: boolean): string | undefined {
  const named = chooses ? address.get(STRUCTURE_PARAMETER) : null;
  return named === null || named === "" ? undefined : named;
}

/**
 * The structures of the revision, asked at once: a page that reads something else by what they list
 * hands the same reading to `readGridScreen`, and does not wait for the nodes (US-5430).
 */
export function readStructures({ revision }: GridAddress): Promise<readonly CostStructure[]> {
  return startReading(
    readOrFail("listCostStructures", () =>
      serverClient().GET("/projects/{project_id}/revisions/{revision_id}/structures", {
        params: { path: { project_id: revision.projectId, revision_id: revision.revisionId } },
      }),
    ),
  );
}

/**
 * Whether each node of a structure bears a difference: on a differential or an own estimate alone.
 * The own estimate of a risk occurred is consumed: it bears none, and is read as the main structure
 * is (`NodeDifference`, WF-RIS-0060).
 */
function bearsDifferences(read: CostStructure): boolean {
  return read.kind !== "main" && !(read.kind === "risk" && read.is_merged);
}

/** The commands of entry a structure lists available to the caller. */
export function availableCommands(read: CostStructure): ReadonlySet<StructureCommand> {
  return new Set(
    read.available_commands.filter((offer) => offer.is_available).map(({ command }) => command),
  );
}

/**
 * Ask the nodes as the address sorts and narrows them, by the risk retained besides; without it
 * when the server judges that it is none occurred of the project: the risks occurred were not
 * listed to judge it (`retainedOrigin`), the grid is read unfiltered, and its filter shows none,
 * to be chosen anew. The answer, with the filters and the origin it was asked by.
 */
async function askFiltered(
  asked: Promise<GridQuery<NodeSortColumn>>,
  requested: Promise<OriginFilter | undefined>,
  filtersOf: (search: string | undefined) => NodeFilters,
  ask: (
    sort: GridQuery<NodeSortColumn>["sort"],
    filters: NodeFilters,
  ) => Promise<Answer<NodesAnswer>>,
) {
  const { sort, search } = await asked;
  const origin = await requested;
  const unfiltered = filtersOf(search);
  const filters = { ...unfiltered, ...originQuery(origin) };
  const answer = await ask(sort, filters);
  return origin?.kind === "risk" && refusesRisk(answer)
    ? { answer: await ask(sort, unfiltered), filters: unfiltered, origin: undefined }
    : { answer, filters, origin };
}

/**
 * The structure of a revision a grid reads (`readStructure`), and its nodes as the address asks
 * them: sorted, searched, restricted to the filtered sub-project and to the lot or the post
 * `breakdown` names, of the kinds the grid renders, the fields it reads alone — asked of the server
 * (`fields`, `kinds`), and projected (`projectNodes`), the server being free to render more than
 * asked, as the fake back does. A read the API refuses, or cannot answer, is thrown for the pages
 * of the shell to say (`readOrFail`): a grid left empty would say the revision has nothing. The one
 * exception is the risk of the origin filter that the server finds no risk occurred of the project
 * (`UNKNOWN_RISK`): the nodes are read without the filter, which is then said lifted (`origin`).
 * What is asked of the nodes waits for the structures, which say the one read, and for the session
 * when its preferences may sort them. A comparison reads the main structure, which the contract
 * gives every revision: it waits for no structure when the address names none (US-5430).
 */
async function readStructureNodes<N extends NodeField, T extends TaskField, L extends LineField>(
  at: GridAddress,
  {
    kinds,
    fields,
    progress,
    narrowed,
    chooses = false,
    byDifference = false,
    exposesDifferences = false,
  }: GridReading<N, T, L>,
  breakdown: BreakdownFilter | undefined,
  requested: Promise<OriginFilter | undefined>,
  asked: Promise<GridQuery<NodeSortColumn>>,
  listed: Promise<readonly CostStructure[]>,
) {
  const { revision, context } = at;
  const client = serverClient();
  const path = { project_id: revision.projectId, revision_id: revision.revisionId };
  const subproject = context.parameters.get("subproject_id");
  const filtersOf = (search: string | undefined): NodeFilters => ({
    ...(kinds === undefined ? {} : { kinds: [...kinds] }),
    ...(search === undefined ? {} : { search }),
    ...(subproject === null ? {} : { subproject_id: subproject }),
    ...(progress === undefined ? {} : { progress }),
    ...narrowed,
    ...breakdownQuery(breakdown),
  });
  const askCompared = (base: string) =>
    askFiltered(asked, requested, filtersOf, (sort, filters) =>
      askComparedNodes(client, path, base, fields, sort, {
        ...filters,
        ...(exposesDifferences ? { include_differences: true } : {}),
      }),
    );
  const early =
    context.base === undefined || namedStructure(at, chooses) !== undefined
      ? undefined
      : startReading(askCompared(context.base));
  const structures = await listed;
  const read = readStructure(structures, at, chooses);
  const structure = { ...path, structure_id: read.structure_id };
  const difference =
    byDifference && bearsDifferences(read) ? readDifferenceFilter(at.address) : undefined;
  // Compared on the main structure alone, which a base is a revision of.
  const base = read.kind === "main" ? context.base : undefined;
  const nodes = await (early ??
    (base === undefined
      ? askFiltered(
          asked,
          requested,
          (search) => ({ ...filtersOf(search), ...differenceQuery(difference) }),
          (sort, filters) => askStructureNodes(client, structure, fields, sort, filters),
        )
      : askCompared(base)));
  const answer = await readOrFail(base === undefined ? "listNodes" : "compareRevisions", () =>
    Promise.resolve(nodes.answer),
  );
  return {
    label: read.label,
    kind: read.kind,
    differential: bearsDifferences(read),
    structure,
    structureVersion: read.lock_version,
    planningStart: read.planning_start_on,
    read: listedStructure(read),
    structures: chooses
      ? { read: listedStructure(read), listed: structures.map(listedStructure) }
      : undefined,
    commands: availableCommands(read),
    gated: gatedCommands(read),
    nodes: projectNodes(answer, fields, kinds),
    summaryDepth: answer.meta.summary_depth,
    scheduledAt: answer.meta.scheduled_at,
    filters: nodes.filters,
    difference,
    origin: nodes.origin,
  };
}

/**
 * The entry commands a structure lists unavailable for the sole reason that it is out of date — the
 * own estimate of a risk in arrears, whose entries wait for its update (`own_estimate_up_to_date`,
 * WF-RIS-0070): what the screen opens to entry, the update made before the first one (US-3140).
 */
function gatedCommands(read: CostStructure): ReadonlySet<StructureCommand> {
  return new Set(
    read.available_commands
      .filter(
        ({ command, is_available, missing_conditions }) =>
          !is_available &&
          (command === "edit_planning" || command === "edit_estimate") &&
          missing_conditions.length === 1 &&
          missing_conditions[0] === "own_estimate_up_to_date",
      )
      .map(({ command }) => command),
  );
}

/**
 * Whether the server refused a reading of the nodes for a risk that is not one occurred of the
 * project: a 422 whose fields say `UNKNOWN_RISK` (`origin_risk_ids`, WF-RIS-0060).
 */
function refusesRisk({ response, error }: Answer<unknown>): boolean {
  if (response.status !== 422 || typeof error !== "object" || error === null) {
    return false;
  }
  const { fields } = error as { fields?: unknown };
  return (
    Array.isArray(fields) &&
    fields.some((field) => (field as { code?: unknown } | null)?.code === "UNKNOWN_RISK")
  );
}

/**
 * The refusals of the work breakdown a grid does without: the project not found to it, a reading
 * refused, the service unavailable.
 */
const BREAKDOWN_REFUSALS: readonly ExpectedRefusal[] = [
  { status: 404 },
  { status: 422 },
  { status: 503 },
];

/**
 * The lots and the posts of the work breakdown of the project read whole — a reading filtered
 * omits some —; none when the API refuses it (`BREAKDOWN_REFUSALS`) and the screen does without
 * it (`needed`), which then offers no filter. A refusal the screen cannot do without, or any
 * other answer, follows the rule of `readOrFail`.
 */
async function readBreakdownItems(
  { revision }: GridAddress,
  needed: () => Promise<boolean>,
): Promise<readonly BreakdownItem[] | undefined> {
  // The API is called once: the answer is replayed below, by the thunks the reads take.
  const answer = await serverClient().GET("/projects/{project_id}/work-breakdown", {
    params: { path: { project_id: revision.projectId } },
  });
  const read = await readOrRefused("getWorkBreakdown", BREAKDOWN_REFUSALS, () =>
    Promise.resolve(answer),
  );
  if (read.kind === "read") {
    return breakdownItems(read.data);
  }
  return (await needed())
    ? breakdownItems(await readOrFail("getWorkBreakdown", () => Promise.resolve(answer)))
    : undefined;
}

/**
 * The risks occurred of the project, by their identifier and their label, in the order of the API;
 * none (`undefined`) when the session may not read the risks or the project has none to it
 * (`OPTIONAL_READ_REFUSALS`): the filter then offers « Issues d'un risque » alone, and a risk the
 * address names is left to the server to judge. The server is asked for the occurred
 * ones (`states`); a server free to render more than asked, as the fake back is, is not followed:
 * a risk that did not occur is not offered, the API would refuse it (`UNKNOWN_RISK`).
 */
async function readOccurredRisks({
  revision,
}: GridAddress): Promise<readonly OriginRisk[] | undefined> {
  const risks = await readEveryPageUnlessRefused("listRisks", OPTIONAL_READ_REFUSALS, (page) =>
    serverClient().GET("/projects/{project_id}/risks", {
      params: {
        path: { project_id: revision.projectId },
        query: { revision_id: revision.revisionId, states: ["occurred"], ...page },
      },
    }),
  );
  return risks
    ?.filter(({ state }) => state === "occurred")
    .map(({ risk_id: id, label }) => ({ id, label }));
}

/**
 * What the address asks of the nodes, its sort that of the settings kept when it says none: they
 * are waited for then alone, on a grid that sorts.
 */
async function gridQuery(
  { address }: GridAddress,
  sortable: readonly NodeSortColumn[],
  settings: Promise<GridPreferences | undefined>,
): Promise<GridQuery<NodeSortColumn>> {
  const said = readGridQuery(address, sortable);
  return sortable.length === 0 || said.sort !== undefined
    ? said
    : readGridQuery(address, sortable, (await settings)?.sort);
}

/**
 * Read what a grid of a revision shows. The settings the account keeps for the grid — `null`
 * once set back to its defaults, as none —, whose sort serves when the address says nothing of
 * the sort; the session, the structures (`listed`), the reading context and the work breakdown are
 * read together, and only the nodes of a grid the session may sort wait for it.
 */
export async function readGridScreen<N extends NodeField, T extends TaskField, L extends LineField>(
  at: GridAddress,
  grid: GridReading<N, T, L>,
  listed: Promise<readonly CostStructure[]> = readStructures(at),
): Promise<GridScreen<NodeRow<N, T, L>>> {
  const settings = requestSession().then(
    (session) => session?.display_preferences?.grids?.[grid.key] ?? undefined,
  );
  const asked = gridQuery(at, grid.sortable, settings);
  const breakdownFilter = grid.byBreakdown === true ? readBreakdownFilter(at.address) : undefined;
  // The nodes are read for the filtered sub-project alone (`listNodes`): no date (#302).
  const context = readProjectContext(at.pathname, at.context, ["subproject_id"]);
  // Asked on a refusal alone: a reading context that fails is said by the reading itself.
  const needed = () =>
    context.then((read) => read !== "not_found" && grid.needsBreakdown?.(read) === true);
  // The nodes are asked for a risk of the list of the risks occurred alone: they wait for that
  // list when the address names a risk, and only then (#1955). With no filter, or the filter on
  // any risk, the two are read together.
  const occurred = grid.byOrigin === true ? readOccurredRisks(at) : undefined;
  const named = grid.byOrigin === true ? readOriginFilter(at.address) : undefined;
  const requested: Promise<OriginFilter | undefined> =
    named?.kind === "risk"
      ? (occurred ?? Promise.resolve(undefined)).then((risks) => retainedOrigin(named, risks))
      : Promise.resolve(named);
  const [structure, reading, preferences, query, items, risks] = await Promise.all([
    readStructureNodes(at, grid, breakdownFilter, requested, asked, listed),
    context,
    settings,
    asked,
    grid.byBreakdown === true ? readBreakdownItems(at, needed) : undefined,
    occurred,
    // Awaited here as well as by the nodes, which wait for the structures first: a reading of the
    // risks that rejects while they are not yet awaited would leave `requested` without a handler
    // (#1972). Its value is the one `structure` carries.
    requested,
  ]);
  if (reading === "not_found") {
    notFound();
  }
  const breakdown = items === undefined ? undefined : { items, filter: breakdownFilter };
  const { origin: filter, ...nodes } = structure;
  const origin = grid.byOrigin === true ? { risks: risks ?? [], filter } : undefined;
  return {
    id: randomUUID(),
    reading,
    ...nodes,
    base: baseChoices(at, nodes.kind, reading),
    query,
    preferences,
    breakdown,
    breakdownFilter,
    origin,
  };
}

/**
 * The bases a grid that compares offers in the banner, read on the main structure, and the one its
 * address names; none for a grid that compares nothing, nor on another structure (US-2330).
 */
function baseChoices(
  { pathname, context }: GridAddress,
  kind: StructureKind,
  { revision, revisions }: ProjectReading,
): BaseChoices | undefined {
  if (!readsBase(pathname) || kind !== "main" || revision === undefined) {
    return undefined;
  }
  return { chosen: context.base, offered: baseOptions(revisions ?? [], revision) };
}

/**
 * The project and the revision an exported image of the planning names (WF-IHM-0130): the code of
 * the project names its file, its identifier when it has none; the current revision, which has no
 * version name, is named `current`.
 */
export function provenanceOf(reading: ProjectReading, current: string): ChartProvenance {
  return {
    project: reading.project.label,
    code: reading.project.code ?? reading.project.project_id,
    revision: reading.revision?.version_name ?? current,
  };
}
