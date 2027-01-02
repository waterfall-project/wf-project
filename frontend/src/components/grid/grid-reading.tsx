// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading a grid of a structure shows (US-5740): the nodes the page read with everything else
 * its screen shows, then, once a gesture of structure, a paste that created rows, an undo or a redo
 * is written, the nodes alone, read anew by a
 * server action (`readPlanningNodes`, `readEstimateNodes`) over the page left as it is — neither
 * the revisions, nor the risks, nor the project are asked again. A grid compared to a base reads
 * its comparison so, after these gestures and after its cells too (`readWritten`, US-5430),
 * whose answers carry no mark. The page puts `GridReading` around
 * its header and its grid: the grid shows the last reading and asks the next (`useGridReading`),
 * the subtitle of the header counts what it holds (`StructureSummary`).
 *
 * Each reading of the page has an identity (`GridScreen.id`), and a reading of the nodes belongs to
 * the page it was asked over: a page read anew — a sort, a filter, another structure,
 * « Précédent », a refresh — takes the place of the nodes read before, and nodes that come late for
 * a page replaced since are shown nowhere (défaut n° 1 of `typescript.md`); among those asked over
 * one page, the last asked alone is taken. A page may also come late: asked before a gesture was
 * written — a sort under way —, and shown after its nodes, it would bring the structure of before.
 * It is told by its version, read ahead of its nodes, lower than the one the gesture reached: its
 * nodes are read anew at once, once.
 *
 * The page is still read whole, by `router.refresh()`, where the nodes would not say all that
 * changes, for the reasons of a closed list (`whole-readings.ts`): of them, this module holds an
 * own estimate updated before it is written (`whole`, which also carries the amendment in
 * arrears), a grid that empties or takes its first row,
 * and a reading of the nodes refused or lost, which would leave the rows of before the gesture.
 *
 * What is read is held in a store of the screen, whose identity never changes: a context whose
 * value changed would render anew the boundary of the cards the page may still be streaming
 * (défaut n° 18). The end of the reading and its rows are one change of it, shown in one commit.
 * No transition holds it: it would wait for every other action under way (défaut n° 25).
 */
"use client";

import { useTranslations } from "next-intl";
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

import type { Outcome } from "@/api/problem";
import { rejectedRead } from "@/components/commands/rejection";

import { useAskCards } from "./cards-reading";
import {
  type GridNode,
  isRemoved,
  type NodeRows,
  type NodesRead,
  type NodeTotals,
  type StructurePath,
} from "./nodes";
import { usePageRead } from "./page-reading";
import { ReachedVersion, useVersionNow } from "./reached-version";
import type { UpdatedFirstReading, WholeReading } from "./whole-readings";

/** What was read of the nodes since the page, and what is being read. */
interface Carried {
  /** The nodes last read alone, and the page they were read over. */
  readonly shown: { readonly over: string; readonly read: NodesRead<GridNode> } | undefined;
  /** The page the reading under way was asked over, and its place among the readings asked. */
  readonly asked: { readonly over: string; readonly number: number } | undefined;
  /** The version the last gesture read this way moved its structure on to. */
  readonly written: { readonly structure: string; readonly version: number } | undefined;
}

const NOTHING: Carried = { shown: undefined, asked: undefined, written: undefined };

/** The store of the readings of a screen. */
interface ReadingStore {
  readonly get: () => Carried;
  readonly change: (change: Partial<Carried>) => void;
  readonly listen: (listener: () => void) => () => void;
}

/** A store that holds nothing yet: the page alone is shown. */
function readingStore(): ReadingStore {
  let carried = NOTHING;
  const listeners = new Set<() => void>();
  return {
    get: () => carried,
    change: (change) => {
      carried = { ...carried, ...change };
      for (const listener of listeners) {
        listener();
      }
    },
    listen: (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

const ReadingContext = createContext<ReadingStore | undefined>(undefined);

/** Around the header and the grid of a screen: what the grid reads, the header says. */
export function GridReading({ children }: { readonly children: ReactNode }) {
  const [store] = useState(readingStore);
  return (
    <ReachedVersion>
      <ReadingContext value={store}>{children}</ReadingContext>
    </ReachedVersion>
  );
}

/**
 * Whether the nodes of the grid of a screen are being read alone, a reading that asks the cards
 * itself once it is over: a write answered meanwhile leaves them to it. Asked in a callback alone.
 */
export function useNodesUnderWay(): () => boolean {
  const store = useContext(ReadingContext);
  return useCallback(() => store?.get().asked !== undefined, [store]);
}

const NO_LISTENING = () => () => undefined;
const getNothing = () => NOTHING;

/** What the store of the screen holds; nothing out of a screen that has one. */
function useCarried(store: ReadingStore | undefined): Carried {
  const get = store?.get ?? getNothing;
  return useSyncExternalStore(store?.listen ?? NO_LISTENING, get, get);
}

/**
 * What the grid of a screen holds, said under its title: its structure, the tasks retained and, on
 * the estimate, the lines — those of the nodes last read, or of the page.
 */
export function StructureSummary({
  page,
  grid,
  label,
  totals,
}: {
  /** The reading of the page (`GridScreen.id`). */
  readonly page: string;
  readonly grid: "planning" | "estimate";
  /** The label of the structure. */
  readonly label: string;
  /** The totals the page read. */
  readonly totals: NodeTotals;
}) {
  const t = useTranslations();
  const { shown } = useCarried(useContext(ReadingContext));
  const now = shown?.over === page ? shown.read.nodes.totals : totals;
  return grid === "planning"
    ? t("planningGrid.summary", { structure: label, tasks: now.task_count })
    : t("estimateGrid.summary", {
        structure: label,
        tasks: now.task_count,
        lines: now.estimate_line_count,
      });
}

/** What the page read, for the grid it shows. */
export interface PageReading<Row> {
  /** The reading of the page (`GridScreen.id`); none, and the page alone is ever read anew. */
  readonly id: string | undefined;
  readonly structure: StructurePath;
  /** The version of the structure, read ahead of its nodes. */
  readonly version: number;
  readonly nodes: NodeRows<Row>;
  /**
   * Rows the grid shows in place of those nodes, which it was answered by a write of its own — the
   * skeleton generated, until the page is read anew —; none otherwise.
   */
  readonly generated?: NodeRows<Row> | undefined;
  /** Why the nodes alone would not say what a gesture changes, if so (`updatedFirstReading`). */
  readonly whole: UpdatedFirstReading | undefined;
}

/** How a grid reads its nodes alone once a gesture is written. */
export interface NodesReading {
  /**
   * Read them, at the version the gesture moved the structure on to, if it is known — the page
   * whole in their place where they would not say all that changes. The promise settles once the
   * reading is over, shown or not; the function is the same for the life of the grid.
   */
  readonly read: (version: number | undefined) => Promise<void>;
  /** Whether they are being read, or the page in their place. */
  readonly reading: boolean;
  /**
   * Whether the grid has shown one of these nodes, in this reading or one before it, as a node of
   * the structure it reads: a write on it is then one of that structure. A row a differential
   * removes is no such node: it is read in its place, under the identifier of the node of the main
   * structure.
   */
  readonly knows: (nodes: readonly string[]) => boolean;
}

/** The reading a grid shows, and how it reads the next. */
export interface ShownReading<Row> {
  readonly nodes: NodeRows<Row>;
  /** The instant of the last calculation of the dates, once the nodes were read alone. */
  readonly scheduledAt: string | undefined;
  readonly rereads: NodesReading;
  /**
   * Read them for the cells written, whose answers do not say all the grid shows — compared to a
   * base —: at the version they moved the structure on to, unless a reading asked at that version
   * is under way — that of the paste or of the gesture that wrote them.
   */
  readonly readWritten: () => void;
}

/** The nodes read alone over the page shown, if any were. */
function readOver<Row>({ shown }: Carried, { id }: PageReading<Row>) {
  return shown !== undefined && shown.over === id ? shown.read : undefined;
}

/** Whether nodes are being read over the page shown. */
function isAsked<Row>({ asked }: Carried, { id }: PageReading<Row>): boolean {
  return asked !== undefined && asked.over === id;
}

/** Whether the page shown was read before the last gesture was written, and its nodes not since. */
function isBehind<Row>(carried: Carried, page: PageReading<Row>): boolean {
  const { written } = carried;
  return (
    page.id !== undefined &&
    readOver(carried, page) === undefined &&
    written?.structure === page.structure.structure_id &&
    written.version > page.version
  );
}

/** Whether a reading of the nodes is the last asked, whose answer alone is taken. */
function isLastAsked(store: ReadingStore, over: string, number: number): boolean {
  const { asked } = store.get();
  return asked?.over === over && asked.number === number;
}

const NO_CARDS = () => undefined;

/** The nodes a grid has shown of a structure, by their identifier. */
interface Known {
  readonly structure: string;
  readonly nodes: Set<string>;
}

const NO_ROWS: readonly GridNode[] = [];

/** Whether a grid has shown a node of the structure it reads: asked in a callback alone. */
function useKnownNodes(
  structure: string,
  rows: readonly GridNode[],
  generated: readonly GridNode[],
): (nodes: readonly string[]) => boolean {
  const known = useRef<Known>(undefined);
  useLayoutEffect(() => {
    if (known.current?.structure !== structure) {
      known.current = { structure, nodes: new Set() };
    }
    for (const node of [...rows, ...generated]) {
      if (!isRemoved(node)) {
        known.current.nodes.add(node.node_id);
      }
    }
  }, [structure, rows, generated]);
  return useCallback((nodes) => nodes.some((id) => known.current?.nodes.has(id) === true), []);
}

/**
 * The reading a grid shows — the nodes read alone since the page it is on, or those of the page —,
 * and how it reads them anew by `read`, the request of the page made again. Out of a screen that
 * carries its reading, it reads the page.
 */
export function useGridReading<Row extends GridNode>(
  page: PageReading<Row>,
  read: () => Promise<Outcome<NodesRead<Row>>>,
): ShownReading<Row> {
  const store = useContext(ReadingContext);
  const askCards = useAskCards() ?? NO_CARDS;
  const versionNow = useVersionNow();
  const { read: readWhole, reading: refreshing } = usePageRead();
  const carried = useCarried(store);
  const own = readOver(carried, page);
  // One grid alone reads in a screen, and what it shows is what its own `read` brought.
  const nodes = (own?.nodes as NodeRows<Row> | undefined) ?? page.nodes;
  const knows = useKnownNodes(
    page.structure.structure_id,
    nodes.items,
    page.generated?.items ?? NO_ROWS,
  );
  // What the screen shows, as committed: read by an answer, which may come once another page is
  // there; none once the grid is gone.
  const current = useRef<{
    readonly page: PageReading<Row>;
    readonly empty: boolean;
    readonly read: () => Promise<Outcome<NodesRead<Row>>>;
  }>(undefined);
  useLayoutEffect(() => {
    current.current = { page, empty: nodes.items.length === 0, read };
  });
  useLayoutEffect(
    () => () => {
      current.current = undefined;
    },
    [],
  );
  // The readings asked so far: each has its own number, whichever page it is asked over.
  const count = useRef(0);
  const readNodes = useCallback(
    async (version: number | undefined): Promise<void> => {
      const now = current.current;
      if (now === undefined) {
        return;
      }
      if (store === undefined || now.page.id === undefined) {
        await readWhole("otherScreen");
        return;
      }
      /** Read the page whole: it brings all there is, and nothing is left to catch up with. */
      const readPage = (why: WholeReading) => {
        store.change({ asked: undefined, written: undefined });
        return readWhole(why);
      };
      const why = now.page.whole ?? (now.empty ? "emptied" : undefined);
      if (why !== undefined) {
        await readPage(why);
        return;
      }
      const over = now.page.id;
      const structure = now.page.structure.structure_id;
      count.current += 1;
      const number = count.current;
      store.change({
        asked: { over, number },
        ...(version === undefined ? {} : { written: { structure, version } }),
      });
      const outcome = await now.read().catch(rejectedRead);
      if (!isLastAsked(store, over, number)) {
        return;
      }
      if (current.current?.page.id !== over) {
        store.change({ asked: undefined });
        // The writes answered meanwhile left the cards to this reading (`useNodesUnderWay`).
        askCards();
        return;
      }
      if (outcome.kind !== "done") {
        await readPage("lost");
        return;
      }
      if (outcome.data.nodes.items.length === 0) {
        await readPage("emptied");
        return;
      }
      store.change({ shown: { over, read: outcome.data }, asked: undefined });
      // The page is not read anew: its cards, whose figures the gesture changes, are asked as
      // after an entry, once the grid is served — Next sends one action at a time.
      askCards();
    },
    [store, askCards, readWhole],
  );
  const readWritten = useCallback(() => {
    const structure = current.current?.page.structure.structure_id;
    const version = structure === undefined ? undefined : versionNow?.(structure);
    const { asked, written } = store?.get() ?? NOTHING;
    const since = written?.structure === structure ? written?.version : undefined;
    const underWay = asked !== undefined && since !== undefined && since >= (version ?? Infinity);
    if (!underWay) {
      void readNodes(version);
    }
  }, [store, versionNow, readNodes]);
  const behind = isBehind(carried, page);
  const reading = isAsked(carried, page);
  useEffect(() => {
    if (behind && !reading) {
      void readNodes(undefined);
    }
  });
  return {
    nodes,
    scheduledAt: own?.scheduledAt,
    rereads: { read: readNodes, reading: reading || behind || refreshing, knows },
    readWritten,
  };
}
