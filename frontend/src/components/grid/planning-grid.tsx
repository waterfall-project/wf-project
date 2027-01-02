// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the planning in the page: the dense grid — the one component the grid of the
 * estimate renders too —, given its configuration here, on the side of the browser, where the
 * functions of a configuration live. The page hands it data only: the rows of the answer of
 * `listNodes` as the grid reads them (`projectNodes`), the structure they belong to and its
 * version, what the address asked, the settings the session read, the posts and the lots of the
 * work breakdown read whole when the planning may be entered, and what the revision offers of its
 * skeleton. A computed cell asks the server what its value depends on, by the structure and its
 * node. The Gantt, its last column, lays out the rows the grid shows once for all its cells
 * (`GanttRows`) — those the tree leaves unfolded, so that both fold alike (WF-PLA-0090) —; the
 * folds are kept for the revision the structure belongs to. Given the hours of a day of the
 * installation, the Gantt zooms down to the worked hours; given where it comes from, it is exported
 * as an image (`gantt`).
 *
 * Where the planning may be entered, the cells of a task are written by `updateTaskFacet`, each
 * alone (US-0470): its label, its description, its mode, its duration with its unit, the dates of a
 * manual task, its attachment — and its predecessors, the whole list at once, by `setPredecessors`,
 * the tasks it redates taking their place with it, a row number the rows read do not name asked of
 * the server first (`resolveRowNumber`, US-0650) —; a refusal is said at its cell by the reason of
 * its field — a loop of links, naming its tasks, the task
 * that bears the item already, those the write would move out of the subtree of its lot
 * (WF-PLA-0170, EP-14/L44d), a date the server computes. In the empty grid, the skeleton
 * is offered as the revision lists it (`generate_skeleton`, WF-PRJ-0030): unavailable, with its
 * condition, once the structure bears a task; generated, its tasks fill the grid as long as the
 * version the structure moved on to is more recent than the one read — a page read anew that reads
 * it prevails —, and the screen says so where the command stood, the focus there. The grid ends
 * with an empty row where a suite of tasks is typed (`EntryRow`, US-4450), where the gestures offer
 * the creation of a task and the reading is whole — no filter, no search — and compared to nothing.
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import {
  type ReactNode,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  applyPaste,
  generatePlanningSkeleton,
  previewPaste,
  readNodeTotals,
  readPlanningNodes,
  resolveRowNumber,
  setPredecessors,
  updateTaskFacet,
} from "@/api/actions/nodes";
import type { Outcome } from "@/api/problem";
import { counterOf, enteredOf, fieldsOf, useEntryGuard } from "@/components/revisions/entry-guard";
import { Command } from "@/components/commands/command";
import { rejectedRead, rejectedWrite } from "@/components/commands/rejection";
import { commandIcon, REVISION_COMMAND_ICONS } from "@/components/commands/icons";
import type { CommandOffer } from "@/components/commands/offer";
import {
  type GanttExported,
  GanttLegend,
  GanttRows,
  GanttZoomItems,
} from "@/components/gantt/gantt";
import { useNoteMessage } from "@/components/notices/message-history";
import { useShownProjectLabel } from "@/components/shell/shown-project";
import { editableDecimal } from "@/i18n/format";

import { withDifference } from "./compared";
import { DenseGrid } from "./dense-grid";
import { DetailsPanel, useDescriptionLedger } from "./details-panel";
import type { RowEntry } from "./entry-row";
import type { DetailsView } from "./details-pane";
import { useQueuedAccount } from "./gesture-queue";
import { useGridReading } from "./grid-reading";
import { RowNumbers } from "./link-conflicts";
import { nodeDependencies } from "./node-dependencies";
import { OriginRisksProvider } from "./origin-mark";
import {
  type NodeFilters,
  nodeNarrowing,
  type NodeRows,
  type NodeSortColumn,
  type NodeTotals,
  type NodesWritten,
  nodesWritten,
  pasteRequest,
  type StructurePath,
} from "./nodes";
import {
  PLANNING_FIELDS,
  type PlanningAttachment,
  planningGrid,
  type PlanningNode,
  type PlanningTexts,
  type PlanningWrites,
} from "./planning";
import type { BreakdownItem } from "./planning-attachment";
import { PlanningStart } from "./planning-start";
import { predecessorsText } from "./predecessors-entry";
import type { GridQuery } from "./query";
import type { ChoiceOption, RowChoices } from "./row-choices";
import type { GridPreferences } from "./settings";
import { useStructureGestures } from "./structure-gestures";
import { TASKS_FIRST } from "./structure-rules";
import { useUndoRedo } from "./undo-run";
import type { RowCommands } from "./undo-commands";
import type { UpdatedFirstReading } from "./whole-readings";

/** What the grid of the planning shows. */
export interface PlanningGridProps {
  /**
   * The reading of the page the nodes come of (`GridScreen.id`), under `GridReading`: a gesture of
   * structure then reads the nodes alone (US-5740); none, and it reads the page anew.
   */
  readonly page?: string | undefined;
  /**
   * Why the structure is updated before it is written (`updatedFirstReading`): a gesture then reads
   * the page whole, whose commands and note the update changes.
   */
  readonly updatedFirst?: UpdatedFirstReading | undefined;
  /** The rows of the answer of `listNodes`, as the grid reads them, and its totals. */
  readonly nodes: NodeRows<PlanningNode>;
  /** The structure the rows belong to. */
  readonly structure: StructurePath;
  /**
   * The version of the structure read with the page, which the writes of the grid go on from and
   * the skeleton generated moves on: always given, never guessed (#819.7).
   */
  readonly structureVersion: number;
  /**
   * What the reading asked of the nodes besides their fields and their sort, as it was sent — the
   * search, a sub-project —: the rows above those it retains unfold.
   */
  readonly filters: NodeFilters;
  readonly query: GridQuery<NodeSortColumn>;
  readonly preferences: GridPreferences | undefined;
  /**
   * Whether the main structure read lists `edit_planning` available (`GridScreen.commands`): its
   * grid places undo and redo, which act on the entries of the planning once EP-06 keeps them;
   * none, and it places none.
   */
  readonly undoable?: boolean | undefined;
  /**
   * Whether the structure lists `edit_planning` available: the cells of the tasks are entered
   * (US-0470), and the tasks created and deleted from the grid (US-0460). Not, and the grid is read
   * only, offering no gesture of structure.
   */
  readonly editable?: boolean | undefined;
  /**
   * The posts and the lots of the work breakdown read whole, which the attachment of a task is
   * chosen among, given where the planning may be entered; none, and the attachment is read only.
   */
  readonly breakdown?: readonly BreakdownItem[] | undefined;
  /**
   * The planning start date of the structure read (`CostStructure.planning_start_on`) and how the
   * screen names the structure: shown above the grid, and entered where the structure lists
   * `edit_planning` (`updateCostStructure`, WF-PLA-0020), where `editable` says so — the page says
   * it once: not for the own estimate of a risk, which has none of its own, the main structure's
   * being copied (WF-RIS-0030). None, and the grid shows none.
   */
  readonly planningStart?:
    { readonly on: string; readonly label: string; readonly editable: boolean } | undefined;
  /** What the revision offers of the skeleton (`generate_skeleton`); none, it does not list it. */
  readonly skeleton?: CommandOffer | undefined;
  /**
   * The timelines of the project: they name the inscriptions of the tasks (the column «
   * Chronologies ») and are the boxes of the submenu of the cells (US-0480). None when the API
   * refused the list, and the grid then names no timeline and offers no submenu.
   */
  readonly timelines?: readonly ChoiceOption[] | undefined;
  /**
   * What the project lists of `manage_timelines`, which creates a timeline from the submenu of the
   * cells; none, and the submenu does not offer it.
   */
  readonly timelineCreation?: CommandOffer | undefined;
  /**
   * Whether the structure read is a differential, whose nodes bear the difference the server marks:
   * the grid then has its column of marks (US-0500).
   */
  readonly differential?: boolean | undefined;
  /**
   * The marked revision the grid reads its comparison to, by its identifier: its rows then bear the
   * mark of a difference, its cells that differ the value of the base, and the choice of the
   * columns offers those of the differences (WF-IHM-0150); none when it compares nothing.
   */
  readonly base?: string | undefined;
  /**
   * The labels of the risks occurred, by their identifier, which the mark of a row a risk merged
   * names it by (`OriginMark`); none, and the mark says a risk without its name.
   */
  readonly origins?: Readonly<Record<string, string>> | undefined;
  /** The filters of the screen, as menus in the bar of the grid (#2916/L6). */
  readonly treeFilters?: ReactNode;
  /**
   * What the Gantt reads besides the rows: the graduations of hours of a day (`hoursOfDay`), and
   * where it comes from, which its exported image names. None, it stops at days and is not
   * exported.
   */
  readonly gantt?: PlanningGantt | undefined;
  /**
   * The task the address targets (`planning-target.ts`): once hydrated, the grid unfolds the rows
   * above it and sets its active cell on it (WF-DEV-0090). None, and it opens on its first row.
   */
  readonly target?: string | undefined;
}

/** What the Gantt of the planning reads besides its rows. */
export interface PlanningGantt {
  readonly hoursPerDay: number | undefined;
  readonly exported: GanttExported;
}

/**
 * Whether a reading is narrowed by neither a filter (`whole`) nor a search. The search field trims
 * what it enters (`searchHref`), but an address typed by hand may carry a blank one, which the grid
 * reads (`readGridQuery` keeps any non-empty text) and sends: it is then a search, as the server
 * gets it.
 */
function unnarrowed(whole: boolean, query: GridQuery<NodeSortColumn>): boolean {
  return whole && (query.search ?? "") === "";
}

/**
 * The creation of the tasks typed in the empty row at the end of the grid (US-4450), where the
 * gestures offer it and the grid shows it; none elsewhere.
 */
function entryWhere(
  gestures: RowCommands<PlanningNode> | undefined,
  whole: boolean,
  base: string | undefined,
): RowEntry<PlanningNode> | undefined {
  return whole && base === undefined ? gestures?.entry : undefined;
}

/** Where the Gantt comes from, its dates calculated at the instant the nodes read last say. */
function exportedAt(
  gantt: PlanningGantt | undefined,
  scheduledAt: string | undefined,
): GanttExported | undefined {
  return gantt === undefined || scheduledAt === undefined
    ? gantt?.exported
    : { ...gantt.exported, scheduledAt };
}

/** The skeleton generated on a structure: its tasks as the grid reads them, and its version. */
interface Generated {
  readonly structure: string;
  readonly rows: NodeRows<PlanningNode>;
  readonly version: number;
}

/**
 * The skeleton offered in the empty grid, as the revision lists it; once generated, what the screen
 * says in its place, which takes the focus the command had — the command gone, it would fall to the
 * page —, noted in the history of the messages.
 */
function SkeletonOffer({
  offer,
  generate,
  generated,
}: {
  readonly offer: CommandOffer | undefined;
  readonly generate: () => Promise<Outcome<unknown>>;
  readonly generated: Generated | undefined;
}) {
  const t = useTranslations();
  const told = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    told.current?.focus();
  }, [generated]);
  const sentence =
    generated === undefined
      ? undefined
      : t("planningGrid.skeletonGenerated", { tasks: generated.rows.totals.task_count });
  useNoteMessage(
    generated,
    sentence === undefined ? undefined : { tone: "success", sentence },
    useShownProjectLabel(),
  );
  if (sentence !== undefined) {
    return (
      <p ref={told} role="status" tabIndex={-1} className="text-sm outline-none">
        {sentence}
      </p>
    );
  }
  return (
    <Command
      offer={offer}
      label={t("enums.RevisionCommand.generate_skeleton")}
      help={t("commands.revision.generate_skeleton.help")}
      icon={commandIcon(REVISION_COMMAND_ICONS.generate_skeleton)}
      action={generate}
    />
  );
}

/**
 * The task a row number names (WF-PLA-0030), among the rows the grid read: the row of that number —
 * a task — or, for a task a search left out, the predecessor of a row read that has that number,
 * whose number the API gives in the numbering of the whole structure. None for a number no row read
 * names.
 */
function taskOfRow(rows: readonly PlanningNode[], number: number): string | undefined {
  const own = rows.find((node) => node.row_number === number && node.task != null);
  if (own !== undefined) {
    return own.node_id;
  }
  for (const node of rows) {
    const found = node.predecessors?.find((link) => link.predecessor_row_number === number);
    if (found !== undefined) {
      return found.predecessor_node_id;
    }
  }
  return undefined;
}

/**
 * The task a row number names, among the rows read or those the server was asked, and the asking.
 */
interface RowNames {
  readonly resolve: (number: number) => string | null | undefined;
  readonly ask: (numbers: readonly number[]) => Promise<void>;
}

/**
 * The task a row number names among the rows the grid reads (`taskOfRow`), or, for a number they do
 * not name, among those the server was asked (`resolveRowNumber`, US-0650): a node that is no task
 * — a line of the estimate — or a number no node bears (404) names none. Functions for the life of
 * the grid, reading the rows of the reading committed last — the entry asks them in an event
 * handler, never while rendering — so that a reading anew does not build the configuration anew.
 * The numbers asked are forgotten with the reading and the version they were asked on, which a
 * write may have renumbered; an answer to a number asked before is dropped, and asked once more.
 */
function useRowNames(
  rows: readonly PlanningNode[],
  structure: StructurePath,
  version: number,
): RowNames {
  const read = useRef(rows);
  const asked = useRef(new Map<number, string | null>());
  useLayoutEffect(() => {
    read.current = rows;
    asked.current = new Map();
  }, [rows, version]);
  const resolve = useCallback(
    (number: number) => taskOfRow(read.current, number) ?? asked.current.get(number),
    [],
  );
  const ask = useCallback(
    async (numbers: readonly number[]) => {
      // Asked once more if the reading or the version changed meanwhile: the numbering may have,
      // and the answer then no longer holds.
      for (let attempt = 0; attempt < 2; attempt += 1) {
        const into = asked.current;
        await Promise.all(
          numbers.map(async (number) => {
            const outcome = await resolveRowNumber(structure, number).catch(rejectedRead);
            if (outcome.kind === "done") {
              into.set(number, outcome.data.kind === "task" ? outcome.data.node_id : null);
            } else if (outcome.kind !== "unreachable" && outcome.problem.status === 404) {
              into.set(number, null);
            }
          }),
        );
        if (into === asked.current) {
          return;
        }
      }
    },
    [structure],
  );
  return useMemo(() => ({ resolve, ask }), [resolve, ask]);
}

/** Render the grid of the planning, its totals counting the tasks the answer retained. */
export function PlanningGrid({
  page,
  updatedFirst,
  nodes: pageNodes,
  structure,
  structureVersion,
  filters,
  query,
  preferences,
  undoable,
  editable,
  breakdown,
  skeleton,
  planningStart,
  timelines,
  timelineCreation,
  differential,
  base,
  origins,
  treeFilters,
  gantt,
  target,
}: PlanningGridProps) {
  const t = useTranslations("planningGrid");
  // The language of the interface, in which the server reads the cells of a paste (#4435).
  const locale = useLocale();
  // The own estimate of a risk in arrears is updated before the first entry (US-3140).
  const guard = useEntryGuard();
  const descriptions = useDescriptionLedger();
  const kinds = useTranslations("enums.WorkBreakdownKind");
  const modes = useTranslations("enums.SchedulingMode");
  const units = useTranslations("enums.DurationUnit");
  const lagUnits = useTranslations("enums.LagUnit");
  // The skeleton generated, for the structure it was generated on: a grid of another structure — a
  // revision left while it was generated — never shows it.
  const [generated, setGenerated] = useState<Generated>();
  const ours = generated?.structure === structure.structure_id ? generated : undefined;
  // One account of the writes of the structure: the version they moved it on to, whichever write
  // moved it, and those under way, which the gestures wait for.
  // A gesture asked while one is under way waits its turn (US-5740).
  const account = useQueuedAccount(structure.structure_id, structureVersion, editable === true);
  const { version, reach, shows, writing } = account;
  const filled = ours !== undefined && ours.version > structureVersion ? ours.rows : undefined;
  // The nodes last read: with the page, or alone once a gesture was written.
  const { nodes, scheduledAt, rereads, readWritten } = useGridReading<PlanningNode>(
    {
      id: page,
      structure,
      version: structureVersion,
      nodes: pageNodes,
      generated: filled,
      whole: updatedFirst,
    },
    () => readPlanningNodes(structure, { sort: query.sort, filters, base }),
  );
  const { read: readNodes } = rereads;
  // Undo and redo ask the server's history, where the planning may be entered.
  const undo = useUndoRedo(structure, account, undoable, rereads);
  const shown = filled ?? nodes;
  const names = useRowNames(shown.items, structure, version);
  // A reader for each reading: an answer names rows a new reading may have renumbered.
  const dependencies = useMemo(
    () => nodeDependencies(structure, shown.items),
    [structure, shown.items],
  );
  // The totals of the structure a write answers are those of the reading when it narrows nothing
  // but the kinds it renders, which leave the totals as they are.
  const whole = Object.keys(nodeNarrowing(filters)).length === 0;
  // A copy writes a task as its cells show it, in the language of the interface, and names the
  // structure its rows come from, read only or not (US-3980).
  const texts = useMemo<PlanningTexts>(
    () => ({
      mode: (mode) => modes(mode),
      duration: ({ value, unit }) =>
        t("duration", { value: editableDecimal(value, locale), unit: units(unit) }),
      predecessors: (value) =>
        predecessorsText(value, locale, {
          code: (link) => t("linkCode", { link }),
          suffix: (unit) => lagUnits(unit),
          resolve: names.resolve,
        }),
    }),
    [modes, units, lagUnits, t, locale, names.resolve],
  );
  const read = useMemo(() => {
    if (editable !== true) {
      return planningGrid(undefined, timelines, texts);
    }
    const attachment: PlanningAttachment | undefined =
      breakdown === undefined
        ? undefined
        : {
            items: new Map(breakdown.map((item) => [item.id, item])),
            choices: () =>
              breakdown.map((item) => ({
                id: item.id,
                label: item.label,
                code: kinds(item.kind),
                active: true,
              })),
          };
    // What a write of a node answers, as the grid reads it; the version the structure moved on to
    // is told the account.
    const answered = (outcome: Outcome<NodesWritten>) => {
      if (outcome.kind !== "done") {
        return outcome;
      }
      reach(outcome.data.structure_lock_version);
      return { kind: "done" as const, data: nodesWritten(outcome.data, PLANNING_FIELDS, whole) };
    };
    const writes: PlanningWrites = {
      // The cell of the block, from the node of the active cell and its column (#200): the server
      // judges it, the grid judges nothing; the plan confirmed carries the version of the
      // structure.
      paste: {
        preview: (node, column, block, pasted, mode, source) =>
          previewPaste(
            structure,
            pasteRequest("planning", locale, mode, { node, column }, block, pasted, source),
          ),
        apply: async (plan) => {
          // A block has no node of its own: the counter of the structure, read again when the own
          // estimate was updated first, is all the service judges it by.
          const outcome = await guard({
            nodes: [],
            fields: [],
            send: (fresh) =>
              applyPaste(structure, {
                paste_id: plan.paste_id,
                confirmed: true,
                lock_version: fresh?.structureLockVersion ?? version,
              }),
          });
          if (outcome.kind !== "done") {
            return outcome;
          }
          reach(outcome.data.structure_lock_version);
          // The tasks the paste created are in the answer, but the rows they take their place
          // among are the server's: the grid reads its nodes anew, as after any creation (#2559),
          // busy until they are shown, so that no gesture, no undo starts from the neighbours of
          // before them. Only while the grid still shows the structure pasted in: the reading would
          // be another's.
          if (plan.created > 0 && shows(structure.structure_id)) {
            writing(readNodes(outcome.data.structure_lock_version), "reading");
          }
          return {
            kind: "done",
            data: {
              written: nodesWritten(outcome.data, PLANNING_FIELDS, whole),
              rejected: outcome.data.rejected,
            },
          };
        },
      },
      totalsAnew: () => readNodeTotals(structure, filters),
      // The field entered and the version of the node read, nothing else (#178).
      task: async (node, change) =>
        answered(
          await guard({
            nodes: [node.node_id],
            fields: fieldsOf("task", change),
            entered: enteredOf(node, "task", change),
            send: (fresh) =>
              updateTaskFacet(structure, node.node_id, {
                ...change,
                lock_version: counterOf(fresh, node.node_id, node.lock_version),
              }),
          }),
        ),
      // The links of the task in place of its own, with the version of the node read: the rows the
      // server answers, the tasks the links redate with them, take the place of the rows read.
      predecessors: {
        code: (link) => t("linkCode", { link }),
        suffix: (unit) => lagUnits(unit),
        resolve: names.resolve,
        ask: names.ask,
        write: async (node, predecessors) =>
          answered(
            await guard({
              nodes: [node.node_id],
              fields: ["task.predecessors"],
              entered: enteredOf(node, "task", { predecessors }),
              send: (fresh) =>
                setPredecessors(structure, node.node_id, {
                  predecessors: [...predecessors],
                  lock_version: counterOf(fresh, node.node_id, node.lock_version),
                }),
            }),
          ),
      },
      modes: (mode) => modes(mode),
      suffix: (unit) => units(unit),
      written: (value, unit) => t("duration", { value, unit: units(unit) }),
      attachment,
    };
    return planningGrid(writes, timelines, texts);
  }, [
    texts,
    editable,
    breakdown,
    kinds,
    modes,
    units,
    lagUnits,
    t,
    structure,
    version,
    filters,
    whole,
    reach,
    shows,
    writing,
    readNodes,
    timelines,
    names,
    locale,
    guard,
  ]);
  const config = useMemo(
    () => ({
      ...withDifference(read, differential, base !== undefined),
      copied: structure,
      readWritten,
    }),
    [read, differential, base, structure, readWritten],
  );
  // The skeleton moves the structure on as any write of the grid does: counted in the account, the
  // gestures wait for it (#1224). The command calls it in its transition, which would hold the
  // count back until the answer: the write is sent, and counted, once out of it.
  const generate = (): Promise<Outcome<NodesWritten>> => {
    const asked = structure.structure_id;
    const send = async (): Promise<Outcome<NodesWritten>> => {
      const outcome = await generatePlanningSkeleton(structure.project_id, structure.revision_id);
      if (outcome.kind === "done") {
        reach(outcome.data.structure_lock_version);
        const written = nodesWritten(outcome.data, PLANNING_FIELDS, true);
        setGenerated({
          structure: asked,
          rows: { items: written.rows, totals: outcome.data.totals },
          version: outcome.data.structure_lock_version,
        });
      }
      return outcome;
    };
    return Promise.resolve().then(() => {
      const write = send();
      account.writing(write);
      return write;
    });
  };
  // The timelines a task is inscribed to are chosen where the planning may be entered, among those
  // the project lists.
  const choices = useMemo<RowChoices<PlanningNode> | undefined>(
    () =>
      timelines === undefined
        ? undefined
        : {
            tracking: {
              project: structure.project_id,
              timelines,
              creation: timelineCreation,
              entries: (node) => node.task?.tracking ?? [],
            },
          },
    [timelines, timelineCreation, structure.project_id],
  );
  const gestures = useStructureGestures<PlanningNode>(
    editable === true
      ? {
          structure,
          tasks: true,
          lines: false,
          entry: undefined,
          employed: [],
          rows: shown.items,
          version,
          layout: TASKS_FIRST,
          duplicates: true,
          typed: true,
        }
      : undefined,
    account,
    (written) => nodesWritten(written, PLANNING_FIELDS, whole),
    choices,
    rereads,
  );
  // The exported image names the last calculation of the dates, which a gesture moves on.
  const exported = exportedAt(gantt, scheduledAt);
  // The zoom of the Gantt in the menu of a cell too, after the gestures, as its buttons in the
  // header of the Gantt (`GanttZoom`).
  const zoomed: RowCommands<PlanningNode> =
    gestures === undefined
      ? { bar: () => null, menu: () => <GanttZoomItems separated={false} /> }
      : {
          ...gestures,
          menu: (row, opened) => (
            <>
              {gestures.menu(row, opened)}
              <GanttZoomItems separated />
            </>
          ),
        };
  // The description of a task, written from the pane « Détails » as a cell is: by `updateTaskFacet`
  // from the version it was given, counted in the account, the row answered taking the place of the
  // one read (`applied`). Its answer is the version the task now has.
  const describe = (
    nodeId: string,
    version: number,
    description: string | null,
    applied: DetailsView<PlanningNode, NodeTotals>["applied"],
  ): Promise<Outcome<number>> => {
    const write = updateTaskFacet(structure, nodeId, { description, lock_version: version })
      .catch(rejectedWrite())
      .then((outcome): Outcome<number> => {
        if (outcome.kind !== "done") {
          return outcome;
        }
        reach(outcome.data.structure_lock_version);
        applied(nodesWritten(outcome.data, PLANNING_FIELDS, whole));
        const written = outcome.data.nodes.find((node) => node.node_id === nodeId);
        return { kind: "done", data: written?.lock_version ?? version };
      });
    account.writing(write);
    return write;
  };
  // The skeleton is for a structure with no task: a search or a filter that retains none leaves an
  // empty grid that says so, with its totals (#819.4), and the skeleton filling it would ignore
  // them.
  const offered = (nodes.items.length === 0 && unnarrowed(whole, query)) || ours !== undefined;
  // The empty row at the end of the grid, where a suite of tasks is typed (US-4450): where the
  // structure offers the creation of a task — none on a revision marked —, the reading whole, and
  // compared to nothing; under a filter or a search the task created could leave the view.
  const typing = entryWhere(gestures, unnarrowed(whole, query), base);
  // The row of a task of the rows read, by its node, which a link in conflict is named by.
  const rowNumbers = useMemo(() => {
    const numbers = new Map(shown.items.map((node) => [node.node_id, node.row_number]));
    return (nodeId: string) => numbers.get(nodeId);
  }, [shown.items]);
  return (
    <>
      {offered && (skeleton !== undefined || ours !== undefined) ? (
        <SkeletonOffer offer={skeleton} generate={generate} generated={ours} />
      ) : null}
      <RowNumbers value={rowNumbers}>
        <OriginRisksProvider names={origins}>
          <DenseGrid
            config={config}
            rows={shown.items}
            totals={shown.totals}
            comparison={shown.comparison}
            totalsCaption={(totals) => t("totals", { tasks: totals.task_count })}
            query={query}
            preferences={preferences}
            dependencies={dependencies}
            foldScope={structure.revision_id}
            narrowing={nodeNarrowing(filters)}
            target={target}
            undoable={undoable}
            undo={undo}
            commands={zoomed}
            entry={typing}
            treeFilters={treeFilters}
            ending={
              planningStart === undefined
                ? undefined
                : {
                    inline: (
                      <PlanningStart
                        structure={structure}
                        planningStart={planningStart.on}
                        read={structureVersion}
                        label={planningStart.label}
                        account={account}
                        editable={planningStart.editable}
                      />
                    ),
                  }
            }
            details={(view) => (
              <DetailsPanel
                node={view.row}
                editable={editable === true}
                ledger={descriptions}
                queue={account.queue}
                save={(nodeId, version, description) =>
                  describe(nodeId, version, description, view.applied)
                }
              />
            )}
            around={(rows, table, active, difference) => (
              <GanttRows
                rows={rows}
                active={active}
                scope={`${config.key}:${structure.revision_id}`}
                hoursPerDay={gantt?.hoursPerDay}
                exported={exported}
                start={planningStart?.on}
                difference={difference}
              >
                {table}
                <GanttLegend />
              </GanttRows>
            )}
          />
        </OriginRisksProvider>
      </RowNumbers>
    </>
  );
}
