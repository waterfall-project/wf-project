// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of a grid — the columns hidden, the widths set, the sort chosen —, a display
 * preference of the account (WF-ADM-0040, WF-IHM-0060): personal, and without effect on the
 * data. The grid starts from those the session read, when there are any — the page sorts by the
 * one kept when the address asks none —, and records each change under its key
 * (`updateGridPreferences`), the API replacing that grid whole: what the grid does not set — the
 * filters kept there — goes back as it came.
 *
 * A column shown or widened is recorded once the user pauses: a column dragged wider changes
 * its width at every move, and only the last one is written; it sends back the sort as the
 * account keeps it. A sort is recorded once the page shows it, with the settings of then — only
 * a header writes the sort. What still waits is written when the page is left or hidden, before a
 * search, and when the grid goes: at best, for a server action carries no `keepalive`, and a
 * browser closing a tab may cut it short. Only the outcome of the last write is told: an
 * earlier one answering late says nothing of what the grid now shows.
 */
"use client";

import { startTransition, useCallback, useEffect, useRef, useState } from "react";

import { updateGridPreferences } from "@/api/actions/preferences";
import type { components } from "@/api/generated/schema";
import type { Dated, Settled } from "@/api/problem";
import { rejectedWrite } from "@/components/commands/rejection";

import { MAX_WIDTH, MIN_WIDTH, WIDEST } from "./columns";
import { pageSizeOf } from "./query";

/** The settings of a grid, as the account keeps them. */
export type GridPreferences = components["schemas"]["GridPreferences"];

/**
 * The state of the panel « Détails » under a grid (US-3740), as the account keeps it: whether it is
 * open, and its height in pixels, kept while it is closed (`GridPreferences.details_panel`).
 */
export type DetailsPanelState = NonNullable<GridPreferences["details_panel"]>;

/** The height of the panel when the account has set none, and the bounds of the contract. */
export const DETAILS_HEIGHT = 260;
export const DETAILS_MIN = 120;
export const DETAILS_MAX = 800;

/** The state of the panel the account keeps for a grid; none, if it never set it. */
export function keptDetailsOf(
  preferences: GridPreferences | undefined,
): DetailsPanelState | undefined {
  return preferences?.details_panel;
}

/** A height of the panel within the bounds of the contract, whole pixels. */
export function boundedHeight(height: number): number {
  return Math.min(DETAILS_MAX, Math.max(DETAILS_MIN, Math.round(height)));
}

/** The settings of a grid, as the table holds them: visibility and width by column. */
export interface GridSettings {
  /** The columns hidden, each `false`; a column absent shows. */
  readonly visibility: Readonly<Record<string, boolean>>;
  /** The widths the user set, in pixels; a column absent has its width by default. */
  readonly sizing: Readonly<Record<string, number>>;
}

/** How long the grid waits after a change before recording it, in milliseconds. */
export const WRITE_DELAY = 500;

/**
 * What of a column the settings read: its key, whether it can be hidden, and whether it starts
 * hidden.
 */
interface SettledColumn {
  readonly key: string;
  readonly pinned?: boolean | "end";
  readonly hidden?: boolean;
}

/**
 * A width within the bounds of the grid: those of any column, or, for the column pinned at the
 * end, whose bound is the room of its frame, the widest a window holds (`WIDEST`).
 */
function bounded(width: number, max: number): number {
  return Math.min(max, Math.max(MIN_WIDTH, Math.round(width)));
}

/** The keys of the columns a grid pins at its end, bounded by the room of their frame. */
export function endedColumns(columns: readonly SettledColumn[]): ReadonlySet<string> {
  return new Set(columns.filter((c) => c.pinned === "end").map((column) => column.key));
}

/**
 * The settings a grid starts with, from the preferences the session read: the columns it has
 * and may hide, the widths of the columns it has. A key of another version of the grid is left
 * aside, and a width out of bounds is brought within them. An account that has kept no list of
 * hidden columns starts from the columns the grid hides (`GridColumn.hidden`); one that has kept
 * a list, empty or not, hides what it names, and shows a column it does not name if the grid knew
 * it then (`known_columns`): a column the grid offers since takes what the grid gives it by
 * default — hidden if the grid hides it (EP-16/US-0650, #1260). A grid recorded before the list
 * existed knew none, as the contract reads it: a column hidden by default is hidden there, though
 * the account had chosen to show it (`docs/api/DECISIONS.md`).
 */
export function initialSettings(
  preferences: GridPreferences | undefined,
  columns: readonly SettledColumn[],
): GridSettings {
  const hideable = new Set(columns.filter((column) => column.pinned !== true).map((c) => c.key));
  const known = new Set(columns.map((column) => column.key));
  const ended = endedColumns(columns);
  const byDefault = columns.filter((column) => column.hidden === true).map((column) => column.key);
  const knownThen = new Set(preferences?.known_columns ?? []);
  const kept =
    preferences?.hidden_columns === undefined
      ? byDefault
      : [...preferences.hidden_columns, ...byDefault.filter((key) => !knownThen.has(key))];
  const hidden = kept.filter((key) => hideable.has(key));
  const widths = Object.entries(preferences?.column_widths ?? {}).filter(([key]) => known.has(key));
  return {
    visibility: Object.fromEntries(hidden.map((key) => [key, false])),
    sizing: Object.fromEntries(
      widths.map(([key, width]) => [key, bounded(width, ended.has(key) ? WIDEST : MAX_WIDTH)]),
    ),
  };
}

/**
 * The settings a grid has by default, those of an account that has kept none: the columns the grid
 * hides (`GridColumn.hidden`) hidden, every width its own. « Colonnes par défaut » (US-3720) sets
 * them; nothing else of the preferences of the grid changes.
 */
export function defaultSettings(columns: readonly SettledColumn[]): GridSettings {
  return initialSettings(undefined, columns);
}

/**
 * What the preferences of a grid record of its columns besides their settings: those pinned at its
 * end, whose width is bounded by the room of their frame, and the keys of all it offers, which it
 * records as the columns it knows (`known_columns`).
 */
export interface GridShape {
  readonly ended: ReadonlySet<string>;
  readonly known: readonly string[];
}

/**
 * The most columns the contract lets a grid record in each of its lists: those known
 * (`known_columns`, `maxItems`), those hidden (`hidden_columns`, `maxItems`) and those whose width
 * is set (`column_widths`, `maxProperties`).
 */
export const KNOWN_BOUND = 256;

/**
 * The shape of a grid, from its columns. A grid of more columns than the contract records — one
 * for each month of a plan of fifteen years (US-2040) — records first those it hides by default,
 * the only ones the list decides on (`initialSettings`), then the others in their order, up to the
 * bound: a column it does not hide is shown whether it is known or not.
 */
export function gridShape(columns: readonly SettledColumn[]): GridShape {
  const keys = (hidden: boolean) =>
    columns.filter((column) => (column.hidden === true) === hidden).map((column) => column.key);
  const known =
    columns.length <= KNOWN_BOUND
      ? columns.map((column) => column.key)
      : [...keys(true), ...keys(false)].slice(0, KNOWN_BOUND);
  return { ended: endedColumns(columns), known };
}

/** The number of rows per page the account keeps for a grid; none, the default of the contract. */
export function keptPageSize(preferences: GridPreferences | undefined): number | undefined {
  return preferences?.page_size;
}

/** The sort the account keeps for a grid, as the contract gives it: none is `null`. */
export type KeptGridSort = GridPreferences["sort"];

/**
 * What a grid records of its panels besides its columns, its sort, its filters and its pages:
 * whether the panel of its filters is open, and the state of its panel « Détails ». Each one is
 * recorded only once it is known: a grid that never set it records none, and what the account keeps
 * goes back as it came.
 */
export interface RecordedExtra {
  readonly filtersOpen?: boolean | undefined;
  readonly details?: DetailsPanelState | undefined;
}

/**
 * The preferences to record for a grid: its settings, the sort to keep — the one a header just
 * asked, or the one the account kept, as it came —, the filters to keep — those the page last
 * showed (`kept-filters.ts`), or, for a grid whose screen keeps none, those the account kept, as
 * they came —, the size of its pages, the one chosen last, and what the account kept of it besides,
 * as it came: the grid is replaced whole. Each width is bounded as the reading bounds it — the room
 * of a window for a column pinned at the end (`GridShape.ended`), the widest column for the
 * others —, and the columns the grid offers are recorded as those it knows (`known_columns`); no
 * shape given, those the account kept go back as they came.
 */
export function recordedPreferences(
  preferences: GridPreferences | undefined,
  settings: GridSettings,
  sort: KeptGridSort,
  filters?: Readonly<Record<string, string>>,
  size?: number,
  shape?: GridShape,
  extra: RecordedExtra = {},
): GridPreferences {
  const ended = shape?.ended ?? new Set<string>();
  const recorded: GridPreferences = {
    ...preferences,
    ...(shape === undefined ? {} : { known_columns: [...shape.known] }),
    // Past the bound of the contract — a grid of a month a column, US-2040 —, the first columns
    // set stay, in the order the settings hold them, and the others are not recorded: a column
    // hidden shows again, a column widened has its width by default, on the next visit. The
    // session itself keeps all its settings.
    hidden_columns: Object.entries(settings.visibility)
      .filter(([, visible]) => !visible)
      .map(([key]) => key)
      .slice(0, KNOWN_BOUND),
    column_widths: Object.fromEntries(
      Object.entries(settings.sizing)
        .slice(0, KNOWN_BOUND)
        .map(([key, width]) => [key, bounded(width, ended.has(key) ? WIDEST : MAX_WIDTH)]),
    ),
  };
  const sized = pageSizeOf(size);
  const paged = sized === undefined ? recorded : { ...recorded, page_size: sized };
  const sorted = sort === undefined ? paged : { ...paged, sort };
  const opened =
    extra.filtersOpen === undefined ? sorted : { ...sorted, filters_open: extra.filtersOpen };
  const detailed =
    extra.details === undefined ? opened : { ...opened, details_panel: extra.details };
  return filters === undefined ? detailed : { ...detailed, filters };
}

/** What the writer of the settings gives the grid. */
export type SettingsWriter = KeptWriter<GridPreferences>;

/** What a writer of preferences gives its screen, whatever the preferences it keeps (`P`). */
export interface KeptWriter<P> {
  /** Record preferences once the user pauses — or once the page is shown, if it is awaited. */
  readonly record: (preferences: P) => void;
  /** The same, the preferences built when they go rather than when they are asked. */
  readonly recordLater: (build: () => P) => void;
  /**
   * Record preferences once the page shows what they go with (`shown`), built then — from the
   * settings of that moment —, whatever waited dropped: they replace it. Left, hidden or gone
   * before, the page writes them as it writes what waits.
   */
  readonly recordShown: (build: () => P) => void;
  /** The page shows what it was asked: record at once what awaited it, if anything. */
  readonly shown: () => void;
  /** Record at once what waits, if anything. */
  readonly flush: () => void;
  /** Record these preferences at once, without waiting for a pause: `record`, then `flush`. */
  readonly writeNow: (preferences: P) => void;
  /** The outcome of the last write that failed; nothing once it succeeded. */
  readonly outcome: Settled | undefined;
  /** Forget the outcome told. */
  readonly clear: () => void;
  /** Whether a change waits to be written, or a write is in flight. Stable. */
  readonly pending: () => boolean;
}

/** Record the settings of a grid under its key: after a pause, or once the page is shown. */
export function useSettingsWriter(grid: string): SettingsWriter {
  return useKeptWriter(grid, updateGridPreferences);
}

/**
 * A write that ended, as `useKeptWriter` tells it: its rank among the writes sent (`order`, from
 * 1), the rank of the last one sent when it ends (`latest`), and whether no change waits then for
 * its pause or for the page (`idle`). The writes of a key reach the account in the order they are
 * sent: the one accepted of highest rank holds what the account keeps.
 */
export interface KeptWrite {
  readonly order: number;
  readonly latest: number;
  readonly idle: boolean;
}

/**
 * Record the preferences of one key — a grid, a chart — with the action that writes them: after a
 * pause, or once the page is shown, the outcome of the last write alone being told. `settled`,
 * which must be stable, hears each write end — every one, in the order they end, the earlier ones
 * too —, with what it sent and its rank (`KeptWrite`); an accepted one bears what the action gives
 * back of the answer (`A`), nothing for most.
 */
export function useKeptWriter<P, A = null>(
  grid: string,
  write: (key: string, preferences: P) => Promise<Dated<A>>,
  settled?: (sent: P, result: Dated<A>, write: KeptWrite) => void,
): KeptWriter<P> {
  const [outcome, setOutcome] = useState<Settled>();
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  // What waits, built as it is written; and whether it awaits the page shown rather than a pause.
  const waiting = useRef<() => P>(undefined);
  const awaitsPage = useRef(false);
  const latest = useRef(0);
  const inFlight = useRef(0);

  const send = useCallback(
    async (sent: P) => {
      latest.current += 1;
      const order = latest.current;
      inFlight.current += 1;
      const result = await write(grid, sent).catch(rejectedWrite());
      inFlight.current -= 1;
      // Told to the screen that keeps a copy of what it sent, to go back to what was accepted.
      settled?.(sent, result, {
        order,
        latest: latest.current,
        idle: waiting.current === undefined,
      });
      if (order === latest.current) {
        setOutcome(result.kind === "done" ? undefined : result);
      }
    },
    [grid, write, settled],
  );

  const flush = useCallback(() => {
    clearTimeout(timer.current);
    const build = waiting.current;
    waiting.current = undefined;
    awaitsPage.current = false;
    if (build !== undefined) {
      const sent = build();
      startTransition(() => send(sent));
    }
  }, [send]);

  // What waits is written when the page is left or hidden — a tab closed, another opened —,
  // and when the grid goes; at best, as said above.
  useEffect(() => {
    const hidden = () => {
      if (document.visibilityState === "hidden") {
        flush();
      }
    };
    window.addEventListener("pagehide", flush);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      window.removeEventListener("pagehide", flush);
      document.removeEventListener("visibilitychange", hidden);
      flush();
    };
  }, [flush]);

  const recordLater = useCallback(
    (build: () => P) => {
      // Awaiting the page, what waits is built once it is shown, from the settings of then: this
      // change among them.
      if (awaitsPage.current) {
        return;
      }
      waiting.current = build;
      clearTimeout(timer.current);
      timer.current = setTimeout(flush, WRITE_DELAY);
    },
    [flush],
  );
  const record = useCallback(
    (preferences: P) => {
      recordLater(() => preferences);
    },
    [recordLater],
  );
  const writeNow = useCallback(
    (preferences: P) => {
      record(preferences);
      flush();
    },
    [record, flush],
  );
  const recordShown = useCallback((build: () => P) => {
    clearTimeout(timer.current);
    waiting.current = build;
    awaitsPage.current = true;
  }, []);
  const shown = useCallback(() => {
    if (awaitsPage.current) {
      flush();
    }
  }, [flush]);
  const clear = useCallback(() => {
    setOutcome(undefined);
  }, []);
  const pending = useCallback(() => waiting.current !== undefined || inFlight.current > 0, []);
  return { record, recordLater, recordShown, shown, flush, writeNow, outcome, clear, pending };
}
