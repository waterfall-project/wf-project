// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the estimate in the page: the dense grid — the one component the grid of the
 * planning renders too —, given its configuration here, on the side of the browser — a
 * configuration reads the rows by functions, which never cross from a server component to a
 * client one. The page hands it data only: the rows of the answer of `listNodes` as the grid
 * reads them (`projectNodes`), the structure they belong to, the categories and roles a line is
 * entered from, whether the revision may be entered, what the address asked, and the
 * settings the session read. A computed cell asks the server what its value depends on, by the
 * structure and its node; a cell entered is written by the structure and its node too; a block
 * pasted, by the structure and the version read of it. What a write answers — the nodes written,
 * the ancestors recalculated, the tasks rescheduled, the lines and tasks moved in time, the totals
 * of the structure — is read as the grid reads it (`nodesWritten`, #218), the totals taken only by
 * a grid read without a search nor a filter, whose totals are those of the structure; a grid read
 * with either reads its own anew by the same request, once its writes answered (`readNodeTotals`).
 * Its tree folds as the planning's, the folds kept for the revision; a filter on a sub-project
 * unfolds the rows above those it retains.
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, useMemo } from "react";

import {
  applyPaste,
  previewPaste,
  readEstimateNodes,
  readNodeTotals,
  updateEstimateLine,
  updateTaskFacet,
} from "@/api/actions/nodes";
import type { Outcome } from "@/api/problem";
import {
  counterOf,
  type EntryGuard,
  enteredOf,
  fieldsOf,
  useEntryGuard,
} from "@/components/revisions/entry-guard";
import { formatPercent } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import { withDifference } from "./compared";
import { AmountDeltasCommand } from "./amount-deltas";
import { DenseGrid } from "./dense-grid";
import {
  ESTIMATE_FIELDS,
  estimateGrid,
  type EstimateNode,
  type EstimateReference,
  type EstimateWrites,
  type EstimateWritten,
  withoutSubprojectIds,
} from "./estimate";
import { useQueuedAccount } from "./gesture-queue";
import { useGridReading } from "./grid-reading";
import { nodeDependencies } from "./node-dependencies";
import { OriginRisksProvider } from "./origin-mark";
import {
  type NodeFilters,
  nodeNarrowing,
  type NodeRows,
  type NodesWritten,
  type NodeSortColumn,
  nodesWritten,
  pasteRequest,
  type StructurePath,
} from "./nodes";
import type { GridQuery } from "./query";
import type { RowChoices } from "./row-choices";
import type { GridPreferences } from "./settings";
import { employedBy } from "./structure-entry";
import { useStructureGestures } from "./structure-gestures";
import { LINES_FIRST } from "./structure-rules";
import { useUndoRedo } from "./undo-run";
import type { UpdatedFirstReading } from "./whole-readings";

/** What the grid of the estimate shows. */
export interface EstimateGridProps {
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
  readonly nodes: NodeRows<EstimateNode>;
  /** The structure the rows belong to. */
  readonly structure: StructurePath;
  /**
   * The version of the structure read with the page, which a paste applied carries and every write
   * of the grid moves on (`NodesWritten.structure_lock_version`, #201).
   */
  readonly structureVersion: number;
  /**
   * What the reading asked of the nodes besides their fields and their sort, as it was sent: one
   * that asks a search or a filter — a sub-project — has totals of its own, which those of the
   * structure a write answers are not, and which the grid reads anew by the same request.
   */
  readonly filters: NodeFilters;
  /** The categories and roles a line is entered from: the server names those it bears. */
  readonly reference: EstimateReference;
  /**
   * Whether the estimate may be entered: the main structure read lists `edit_estimate` available
   * to the caller (`GridScreen.commands`). Otherwise the grid is read only, and offers no entry the
   * API would refuse.
   */
  readonly editable: boolean;
  /**
   * Whether the label of a task may be entered too: it is the planning's (`updateTaskFacet`), which
   * the main structure read lists as `edit_planning`.
   */
  readonly tasksEditable: boolean;
  readonly query: GridQuery<NodeSortColumn>;
  readonly preferences: GridPreferences | undefined;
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
   * What the amount re-estimated, inflation included, is corrected by, which the header of its
   * column names: the year of reference of the revision and the rate of inflation it keeps, as the
   * server rates them; none, and the column bears a definition that names neither.
   */
  readonly inflation?: { readonly referenceYear: number; readonly rate: string } | undefined;
}

/**
 * Told what a write answered: the version the structure moved on to, which the next paste
 * carries; and whether the grid reads the structure whole, whose totals it takes.
 */
interface Moved {
  readonly to: (version: number) => void;
  readonly whole: boolean;
  /**
   * Read the nodes anew, at the version a paste reached, for the rows it created, which take their
   * place among the server's: only while the grid still shows the structure pasted in.
   */
  readonly readAnew: (reached: number) => void;
}

/**
 * What the API wrote, as the grid of the estimate reads it; the version the structure moved on to
 * is told, for the next paste.
 */
function readWritten(written: NodesWritten, moved: Moved): EstimateWritten {
  moved.to(written.structure_lock_version);
  return nodesWritten(written, ESTIMATE_FIELDS, moved.whole);
}

/** What the API answered a write with, as the grid of the estimate reads it. */
function asWritten(outcome: Outcome<NodesWritten>, moved: Moved): Outcome<EstimateWritten> {
  return outcome.kind === "done"
    ? { kind: "done", data: readWritten(outcome.data, moved) }
    : outcome;
}

/**
 * How the grid pastes a block in the structure: from the node of the active cell and its column,
 * under the name of its column in the contract (#200); the plan confirmed, with the version of the
 * structure last read or answered (#201), what it wrote read as any write, and the rows it refused
 * kept as answered. The preview tells what the grid shows, and the language its cells are read in
 * (#3339).
 */
function structurePaste(
  structure: StructurePath,
  version: number,
  moved: Moved,
  language: Locale,
  guard: EntryGuard,
): EstimateWrites["paste"] {
  return {
    preview: (node, column, block, shown, mode, source) =>
      previewPaste(
        structure,
        pasteRequest("estimate", language, mode, { node, column }, block, shown, source),
      ),
    apply: async (plan) => {
      // A block has no node of its own: the service places it, and judges it by the counter of the
      // structure — read again, when the own estimate was updated first.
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
      // The tasks and the lines the paste created are in the answer, but the rows they take their
      // place among are the server's: the grid reads its nodes anew, as after any creation (#2559).
      if (plan.created > 0) {
        moved.readAnew(outcome.data.structure_lock_version);
      }
      return {
        kind: "done",
        data: { written: readWritten(outcome.data, moved), rejected: outcome.data.rejected },
      };
    },
  };
}

/**
 * How the grid writes the cells of a structure: each write carries the field entered and the
 * version of the node read (`lock_version`), nothing else (#178). The label of a task is written
 * only where the planning may be entered. A reading narrowed by a search or a filter reads its
 * totals anew by its own request, which the writes do not answer.
 */
function structureWrites(
  structure: StructurePath,
  version: number,
  moved: Moved,
  tasks: boolean,
  filters: NodeFilters,
  language: Locale,
  guard: EntryGuard,
): EstimateWrites {
  const totalsAnew = () => readNodeTotals(structure, filters);
  return {
    paste: structurePaste(structure, version, moved, language, guard),
    totals: moved.whole ? undefined : totalsAnew,
    totalsAnew,
    line: async (node, change) =>
      asWritten(
        await guard({
          nodes: [node.node_id],
          fields: fieldsOf("estimate_line", change),
          entered: enteredOf(node, "estimate_line", change),
          send: (fresh) =>
            updateEstimateLine(structure, node.node_id, {
              ...change,
              lock_version: counterOf(fresh, node.node_id, node.lock_version),
            }),
        }),
        moved,
      ),
    task: tasks
      ? async (node, label) =>
          asWritten(
            await guard({
              nodes: [node.node_id],
              fields: ["task.label"],
              entered: enteredOf(node, "task", { label }),
              send: (fresh) =>
                updateTaskFacet(structure, node.node_id, {
                  label,
                  lock_version: counterOf(fresh, node.node_id, node.lock_version),
                }),
            }),
            moved,
          )
      : undefined,
  };
}

/** Render the grid of the estimate, its totals counting the tasks and the lines retained. */
export function EstimateGrid({
  page,
  updatedFirst,
  nodes: pageNodes,
  structure,
  structureVersion,
  filters,
  reference,
  editable,
  tasksEditable,
  query,
  preferences,
  differential,
  base,
  origins,
  treeFilters,
  inflation,
}: EstimateGridProps) {
  const t = useTranslations("estimateGrid");
  const locale = useLocale();
  // The own estimate of a risk in arrears is updated before the first entry (US-3140).
  const guard = useEntryGuard();

  // The version of the structure moves with each write answered: the highest one told — writes
  // of different rows leave together, and an answer may come back after a later one —, or the
  // one read with the page when a new reading is more recent.
  // A gesture asked while one is under way waits its turn (US-5740).
  const account = useQueuedAccount(structure.structure_id, structureVersion, editable);
  const { version, reach, shows, writing } = account;
  // The sub-project of a line is chosen from the menu of its cell, among those of the project,
  // where the estimate may be entered and the project lists its sub-projects.
  const { subprojects } = reference;
  // The nodes last read: with the page, or alone once a gesture was written — then without the
  // identifiers of the sub-projects the page leaves out, where none is entered.
  const {
    nodes,
    rereads,
    readWritten: rereadWritten,
  } = useGridReading<EstimateNode>(
    {
      id: page,
      structure,
      version: structureVersion,
      nodes: pageNodes,
      whole: updatedFirst,
    },
    async () => {
      const outcome = await readEstimateNodes(structure, { sort: query.sort, filters, base });
      return outcome.kind !== "done" || subprojects !== undefined
        ? outcome
        : {
            kind: "done",
            data: { ...outcome.data, nodes: withoutSubprojectIds(outcome.data.nodes) },
          };
    },
  );
  // Undo and redo ask the server's history, where the estimate may be entered.
  const undo = useUndoRedo(structure, account, editable, rereads);
  const { read: readNodes } = rereads;
  // A reader for each reading: an answer names rows a new reading may have renumbered.
  const dependencies = useMemo(
    () => nodeDependencies(structure, nodes.items),
    [structure, nodes.items],
  );
  // A reading that asks nothing but its fields and its sort is the whole structure.
  const whole = Object.keys(filters).length === 0;
  const choices = useMemo<RowChoices<EstimateNode> | undefined>(
    () =>
      !editable || subprojects === undefined
        ? undefined
        : {
            subproject: {
              subprojects: subprojects.map(({ id, label, code }) => ({ id, label, code })),
              current: (node) => node.estimate_line?.subproject_id ?? null,
            },
          },
    [editable, subprojects],
  );
  // The tasks and the lines are created and deleted where the estimate may be entered; the tasks
  // where the planning may too. The version the structure moves on to is the next paste's.
  const employed = useMemo(() => employedBy(nodes.items), [nodes.items]);
  const gestures = useStructureGestures<EstimateNode>(
    editable
      ? {
          structure,
          tasks: tasksEditable,
          lines: true,
          entry: reference.entry,
          employed,
          rows: nodes.items,
          version,
          layout: LINES_FIRST,
          duplicates: true,
        }
      : undefined,
    account,
    (written) => nodesWritten(written, ESTIMATE_FIELDS, whole),
    choices,
    rereads,
  );
  const read = useMemo(() => {
    const told: Moved = {
      to: reach,
      whole,
      // Busy until they are shown, so that no gesture, no undo starts from those before.
      readAnew: (reached) => {
        if (shows(structure.structure_id)) {
          writing(readNodes(reached), "reading");
        }
      },
    };
    return estimateGrid(
      reference,
      editable
        ? structureWrites(structure, version, told, tasksEditable, filters, locale, guard)
        : undefined,
      inflation === undefined
        ? undefined
        : { year: String(inflation.referenceYear), rate: formatPercent(inflation.rate, locale) },
      () => employed,
    );
  }, [
    reference,
    editable,
    tasksEditable,
    structure,
    version,
    reach,
    shows,
    writing,
    readNodes,
    filters,
    whole,
    inflation,
    locale,
    guard,
    employed,
  ]);
  // Its rows are copied, read only or not, naming the structure they come from (US-3980).
  const config = useMemo(
    () => ({
      ...withDifference(read, differential, base !== undefined),
      copied: structure,
      readWritten: rereadWritten,
    }),
    [read, differential, base, structure, rereadWritten],
  );
  return (
    <OriginRisksProvider names={origins}>
      <DenseGrid
        config={config}
        rows={nodes.items}
        totals={nodes.totals}
        comparison={nodes.comparison}
        totalsCaption={(totals) =>
          t("totals", { tasks: totals.task_count, lines: totals.estimate_line_count })
        }
        query={query}
        preferences={preferences}
        dependencies={dependencies}
        foldScope={structure.revision_id}
        narrowing={nodeNarrowing(filters)}
        undoable={editable}
        undo={undo}
        commands={gestures}
        treeFilters={treeFilters}
        ending={
          nodes.comparison === undefined ? undefined : (
            <AmountDeltasCommand deltas={nodes.comparison.amounts} />
          )
        }
      />
    </OriginRisksProvider>
  );
}
