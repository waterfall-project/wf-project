// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading a grid of a structure shows (US-5740): the nodes the page read with everything else
 * its screen shows, then, once a gesture of structure is written, the nodes alone, read anew by a
 * server action (`readPlanningNodes`, `readEstimateNodes`) over the page left as it is — neither
 * the revisions, nor the risks, nor the project are asked again. The page puts `GridReading` around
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
 * changes: a grid compared to a base, whose marks and totals of the base come with the comparison;
 * a structure updated before it is written — an own estimate in arrears —, whose commands and note
 * change with it (`whole`); a grid that empties, or takes its first row, the skeleton and its offer
 * being the revision's; a reading of the nodes refused or lost, which would leave the rows of
 * before the gesture: the page then shows them, or says why it cannot.
 *
 * What is read is held in a store of the screen, whose identity never changes: a context whose
 * value changed would render anew the boundary of the cards the page may still be streaming
 * (défaut n° 18). The end of the reading and its rows are one change of it, shown in one commit.
 * No transition holds it: it would wait for every other action under way (défaut n° 25).
 */
"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  useTransition,
} from "react";

import type { Outcome } from "@/api/problem";
import { rejectedRead } from "@/components/commands/rejection";

import { useAskCards } from "./cards-reading";
import type { GridNode, NodeRows, NodesRead, NodeTotals, StructurePath } from "./nodes";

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
  return <ReadingContext value={store}>{children}</ReadingContext>;
}

const NO_LISTENING = () => () => undefined;
const getNothing = () => NOTHING;

/** What the store of the screen holds; nothing out of a screen that has one. */
function useCarried(store: ReadingStore | undefined): Carried {
  const get = store?.get ?? getNothing;
  return useSyncExternalStore(store?.listen ?? NO_LISTENING, get, get);
}

/**
 * The version of a structure as the screen last knew it: the one the page read, or the one a
 * gesture whose nodes alone were read moved it on to since, which the page does not say.
 */
export function useReadVersion(structure: string, read: number): number {
  const { written } = useCarried(useContext(ReadingContext));
  return written?.structure === structure ? Math.max(read, written.version) : read;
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
  /** Whether the nodes alone would not say what a gesture changes: compared, or updated first. */
  readonly whole: boolean;
}

/** How a grid reads its nodes alone once a gesture is written. */
export interface NodesReading {
  /**
   * Read them, at the version the gesture moved the structure on to, if it is known — the page
   * whole in their place where they would not say all that changes.
   */
  readonly read: (version: number | undefined) => void;
  /** Whether they are being read, or the page in their place. */
  readonly reading: boolean;
}

/** The reading a grid shows, and how it reads the next. */
export interface ShownReading<Row> {
  readonly nodes: NodeRows<Row>;
  /** The instant of the last calculation of the dates, once the nodes were read alone. */
  readonly scheduledAt: string | undefined;
  /** None out of a screen that carries its reading: its gestures read the page anew. */
  readonly rereads: NodesReading | undefined;
}

/**
 * Whether a grid reads its page whole after a gesture: compared to a base, or on a structure
 * updated before it is written.
 */
export function isReadWhole(
  comparing: boolean | undefined,
  updatedFirst: boolean | undefined,
): boolean {
  return comparing === true || updatedFirst === true;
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

/**
 * The reading a grid shows — the nodes read alone since the page it is on, or those of the page —,
 * and how it reads them anew by `read`, the request of the page made again.
 */
export function useGridReading<Row extends GridNode>(
  page: PageReading<Row>,
  read: () => Promise<Outcome<NodesRead<Row>>>,
): ShownReading<Row> {
  const store = useContext(ReadingContext);
  const router = useRouter();
  const askCards = useAskCards();
  const [refreshing, refresh] = useTransition();
  const carried = useCarried(store);
  const own = readOver(carried, page);
  // One grid alone reads in a screen, and what it shows is what its own `read` brought.
  const nodes = (own?.nodes as NodeRows<Row> | undefined) ?? page.nodes;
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
  /** Read the page whole: it brings all there is, and nothing is left to catch up with. */
  const readPage = (from: ReadingStore) => {
    from.change({ asked: undefined, written: undefined });
    refresh(() => {
      router.refresh();
    });
  };
  // The readings asked so far: each has its own number, whichever page it is asked over.
  const count = useRef(0);
  const readNodes = (from: ReadingStore, version: number | undefined) => {
    const now = current.current;
    if (now?.page.id === undefined) {
      return;
    }
    if (now.page.whole || now.empty) {
      readPage(from);
      return;
    }
    const over = now.page.id;
    const structure = now.page.structure.structure_id;
    count.current += 1;
    const number = count.current;
    from.change({
      asked: { over, number },
      ...(version === undefined ? {} : { written: { structure, version } }),
    });
    void now
      .read()
      .catch(rejectedRead)
      .then((outcome) => {
        const { asked: last } = from.get();
        if (last?.over !== over || last.number !== number) {
          return;
        }
        if (current.current?.page.id !== over) {
          from.change({ asked: undefined });
          return;
        }
        if (outcome.kind !== "done" || outcome.data.nodes.items.length === 0) {
          readPage(from);
          return;
        }
        from.change({ shown: { over, read: outcome.data }, asked: undefined });
        // The page is not read anew: its cards, whose figures the gesture changes, are asked as
        // after an entry, once the grid is served — Next sends one action at a time.
        askCards?.();
      });
  };
  const behind = isBehind(carried, page);
  const reading = isAsked(carried, page);
  useEffect(() => {
    if (store !== undefined && behind && !reading) {
      if (page.whole) {
        readPage(store);
      } else {
        readNodes(store, undefined);
      }
    }
  });
  return {
    nodes,
    scheduledAt: own?.scheduledAt,
    rereads:
      store === undefined || page.id === undefined
        ? undefined
        : {
            read: (version) => {
              readNodes(store, version);
            },
            reading: reading || behind || refreshing,
          },
  };
}
