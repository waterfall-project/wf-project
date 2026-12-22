// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Where the Gantt draws (FBS-4.3.3, WF-PLA-0090): the axis of time over the tasks of the answer,
 * and the links between them. Neither server nor client: the cells of the Gantt read it in the
 * browser, its tests in the project `node`.
 *
 * Nothing is scheduled here. The dates are those the API gives (`TaskFacet.start`, `finish`), and
 * the Gantt only places them on its axis, as a chart places the points it is given: at the scale of
 * the day, a task running from its start to its finish, a milestone standing at its finish.
 *
 * Each instant is placed at its day plus its hours over the hours of that day on the calendar of
 * the task (`calendar_hours`). Without a calendar (the frieze of a timeline) or on a day without
 * hours, a task runs from the start of its first day to the end of its last, a finish at hour 0
 * of a day being its very start.
 *
 * The axis runs from the first of the month of the earliest start to the first of the month after
 * the latest finish (`monthTicks`), and a place on it is a share of its width: the drawing follows
 * the width of its column, whatever the user sets it to.
 *
 * A link joins the place its type names on the predecessor — its finish, or its start for a link
 * from start — to the place it names on the task — its start, or its finish for a link to finish
 * (WF-PLA-0030); a lag is already in the dates. A predecessor the answer does not hold — out of
 * what a search retained — draws no link: its row is not there.
 */
import type { components } from "@/api/generated/schema";
import { monthTicks } from "@/components/chart/ticks";
import { shareOfDecimal } from "@/i18n/format";

/** The hours of each day of the week of the calendar that applies to a task. */
type WeeklyHours = components["schemas"]["WeeklyHours"];

/** A start or a finish of a task: a date, and the hours of work elapsed that day. */
type WorkInstant = components["schemas"]["WorkInstant"];

/** A link of a task to one of its predecessors. */
type Predecessor = components["schemas"]["Predecessor"];

/** What the Gantt reads of a task: its dates, its nature, the critical path. */
export interface GanttTask {
  /** Its label, which the image of the Gantt writes beside its bar. */
  readonly label?: string;
  readonly start?: WorkInstant | null;
  readonly finish?: WorkInstant | null;
  readonly is_summary: boolean;
  readonly is_milestone: boolean;
  readonly is_critical?: boolean;
  /** The links this task is in conflict by, named by the bar (WF-PLA-0020). */
  readonly link_conflicts?: components["schemas"]["LinkConflict"][];
  /** The hours of each weekday of its calendar: a day at 0 hours is a day off (US-0530/L5). */
  readonly calendar_hours?: WeeklyHours;
}

/**
 * What the base of a branch carried of a task that the Gantt draws (`Node.base`): the dates and the
 * duration it held, only those that differ.
 */
type GanttTaskBase = NonNullable<components["schemas"]["ComparedNodeBase"]["task"]>;

/** What the Gantt reads of a row: its identity, its task, its links. */
export interface GanttRow {
  readonly node_id: string;
  /** Its row number, which names a link in conflict. */
  readonly row_number?: number;
  /** Its level in the tree, which indents its name in the image of the Gantt. */
  readonly level?: number;
  readonly task?: GanttTask | null;
  readonly predecessors?: readonly Predecessor[];
  /** What the base of a branch carried of a task modified, as the server gives it (US-4930). */
  readonly base?: { readonly task?: GanttTaskBase } | null;
}

/** What a branch does to a task, as its bar says it: added, modified or removed (US-4930). */
export type GanttDifference = "added" | "modified" | "removed";

const DIFFERENCES: readonly GanttDifference[] = ["added", "modified", "removed"];

/** A day, in milliseconds. */
const DAY = 86_400_000;

/** An exact decimal of the contract that reads as zero: `0`, `0.00`. */
export const ZERO = /^-?0+(\.0+)?$/;

/** The midnight that starts a date of planning, in UTC, which no time zone moves. */
function midnight(date: string): number {
  return Date.parse(`${date}T00:00:00Z`);
}

/** The days of the week by `Date.getUTCDay`, Sunday first. */
const WEEKDAYS = [
  "sunday",
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
] as const;

/**
 * The share of its day that the hours of an instant take on a calendar: the hours elapsed over the
 * hours of that weekday, from 0 to 1 (WF-PLA-0090, FPL-04). Undefined without a calendar, for a day
 * without hours, or for hours that are no decimal of the contract: the instant is then placed by
 * the day. The decimals are never read through a float (`shareOfDecimal`).
 */
function shareOfDay(instant: WorkInstant, calendar: WeeklyHours | undefined): number | undefined {
  if (calendar === undefined) {
    return undefined;
  }
  const weekday = WEEKDAYS[new Date(midnight(instant.date)).getUTCDay()];
  return weekday === undefined ? undefined : shareOfDecimal(instant.hours, calendar[weekday]);
}

/**
 * Where a task starts on the axis: its day, plus its hours over those of that day on its calendar —
 * the start of its first day without a calendar, or on a day without hours.
 */
export function startTime(instant: WorkInstant, calendar?: WeeklyHours): number {
  return midnight(instant.date) + (shareOfDay(instant, calendar) ?? 0) * DAY;
}

/**
 * Where a task finishes on the axis: its day, plus its hours over those of that day on its
 * calendar. Without a calendar, or on a day without hours, the end of its last day, or its start at
 * hour 0.
 */
export function finishTime(instant: WorkInstant, calendar?: WeeklyHours): number {
  const share = shareOfDay(instant, calendar) ?? (ZERO.test(instant.hours) ? 0 : 1);
  return midnight(instant.date) + share * DAY;
}

/**
 * The bar of the base of a task a branch modifies, drawn beside its own as a reference (US-4930):
 * where the base started and finished, shares of the axis kept within it, and the dates it carried,
 * which its tooltip says.
 */
export interface GanttBaseBar {
  readonly from: number;
  readonly to: number;
  /** The start and the finish of the base, as dates; those of the task where it kept them. */
  readonly start: string | undefined;
  readonly finish: string | undefined;
}

/** A task as the Gantt draws it: where it starts and finishes, a share of the axis each. */
export interface GanttBar {
  readonly from: number;
  readonly to: number;
  readonly nature: "summary" | "milestone" | "task";
  readonly critical: boolean;
  /** What its branch does to it; none for a task of the project, or that the grid does not mark. */
  readonly difference: GanttDifference | undefined;
  /** The bar of its base, for a task modified whose base carries a date or the duration. */
  readonly base: GanttBaseBar | undefined;
}

/** The part of a link a row draws, its places shares of the axis. */
export interface GanttLinkPart {
  /** Where the link leaves the predecessor, and runs along the rows between. */
  readonly out: number;
  /** Where it reaches the task. */
  readonly in: number;
  /** What the row draws of it: its start, a stretch passing by, or its end and its arrow. */
  readonly part: "leaves" | "passes" | "arrives";
  /** Whether the link runs down the grid, the task below its predecessor. */
  readonly down: boolean;
  /** What names the link, on the part that draws its arrow (WF-PLA-0090, US-3390). */
  readonly name?: GanttLinkName;
}

/** The link as the arrow names it: the row of its predecessor, its type, the row it reaches. */
export interface GanttLinkName {
  readonly predecessor: number | undefined;
  readonly type: string;
  readonly successor: number | undefined;
}

/** The axis of the Gantt over an answer, and what each of its rows draws. */
export interface GanttLayout {
  /** The first of each month the axis marks, in milliseconds; the first and last bound it. */
  readonly ticks: readonly number[];
  /** The place of an instant on the axis, a share of its width from 0 to 1. */
  readonly at: (time: number) => number;
  /**
   * The place of the planning start date on the axis (US-4280), a share of its width, drawn as the
   * mark « Début »: none without a date given, or a date out of the axis.
   */
  readonly start: number | undefined;
  /** The bar of a task, none without dates. */
  readonly bar: (row: GanttRow) => GanttBar | undefined;
  /** The differences of its branch the bars of the answer bear, which the legend names. */
  readonly differences: readonly GanttDifference[];
  /** Whether a bar of the answer has the bar of its base beside it. */
  readonly based: boolean;
  /** The parts of the links a row draws, by the identity of its node. */
  readonly links: (nodeId: string) => readonly GanttLinkPart[];
  /**
   * The parts of the links that run across the row of a run folded away (#3785), which stands
   * between the rows of the layout: given the index of the row just after it, each link with an end
   * before it and an end from that row on, a stretch passing by.
   */
  readonly crossing: (before: number) => readonly GanttLinkPart[];
}

/** A link between two rows of the answer, its places shares of the axis. */
interface Link {
  readonly from: number;
  readonly to: number;
  readonly out: number;
  readonly in: number;
  readonly name: GanttLinkName;
}

/**
 * The place a link names on a task: its finish or its start — a milestone's is always where it
 * stands, at its finish.
 */
function anchor(task: GanttTask | null | undefined, finish: boolean): number | undefined {
  if (finish || task?.is_milestone === true) {
    return task?.finish === null || task?.finish === undefined
      ? undefined
      : finishTime(task.finish, task.calendar_hours);
  }
  return task?.start === null || task?.start === undefined
    ? undefined
    : startTime(task.start, task.calendar_hours);
}

/** The links between the rows of an answer whose ends both have dates, as times. */
function linksOf(rows: readonly GanttRow[], index: ReadonlyMap<string, number>): Link[] {
  return rows.flatMap((row, to) =>
    (row.predecessors ?? []).flatMap((link) => {
      const from = index.get(link.predecessor_node_id);
      const predecessor = from === undefined ? undefined : rows[from]?.task;
      const out = anchor(predecessor, link.link_type.startsWith("finish"));
      const reached = anchor(row.task, link.link_type.endsWith("finish"));
      return from === undefined || out === undefined || reached === undefined
        ? []
        : [
            {
              from,
              to,
              out,
              in: reached,
              name: {
                predecessor: link.predecessor_row_number,
                type: link.link_type,
                successor: row.row_number,
              },
            },
          ];
    }),
  );
}

/** The part of a link a row between its ends draws. */
function partAt(link: Link, index: number, at: (time: number) => number): GanttLinkPart {
  let part: GanttLinkPart["part"] = "passes";
  if (index === link.from) {
    part = "leaves";
  } else if (index === link.to) {
    part = "arrives";
  }
  const drawn = { out: at(link.out), in: at(link.in), part, down: link.to > link.from };
  return part === "arrives" ? { ...drawn, name: link.name } : drawn;
}

/**
 * The parts of the links each row draws, by its index, laid out once: a row reads its own, never
 * every link of the answer.
 */
function partsByRow(
  links: readonly Link[],
  at: (time: number) => number,
): ReadonlyMap<number, readonly GanttLinkPart[]> {
  const parts = new Map<number, GanttLinkPart[]>();
  for (const link of links) {
    for (let row = Math.min(link.from, link.to); row <= Math.max(link.from, link.to); row += 1) {
      const drawn = parts.get(row) ?? [];
      drawn.push(partAt(link, row, at));
      parts.set(row, drawn);
    }
  }
  return parts;
}

/** The nature of a task as its bar shows it. */
function natureOf(task: GanttTask): GanttBar["nature"] {
  if (task.is_summary) {
    return "summary";
  }
  return task.is_milestone ? "milestone" : "task";
}

/** The difference a bar bears: none for a row the grid leaves unmarked, or unchanged. */
function differenceOf(marked: string | null | undefined): GanttDifference | undefined {
  return marked === "added" || marked === "modified" || marked === "removed" ? marked : undefined;
}

/** What a base carried of the dates of a task: where it started and finished. */
interface CarriedDates {
  readonly start: number;
  readonly finish: number;
  readonly startDate: string | undefined;
  readonly finishDate: string | undefined;
  /** Whether it carried a date: a base that carries the duration alone dates nothing. */
  readonly dated: boolean;
}

/** Whether a base carries the duration of a task. */
function carriesDuration(held: GanttTaskBase): boolean {
  return Object.hasOwn(held, "duration") && held.duration != null;
}

/** Where a base placed a start or a finish: the instant it carried, the task's where it kept. */
function placeOf(
  task: GanttTask,
  held: WorkInstant | undefined,
  finish: boolean,
): number | undefined {
  if (held === undefined) {
    return anchor(task, finish);
  }
  return (finish ? finishTime : startTime)(held, task.calendar_hours);
}

/** The day of an instant a base carried, or of the task's own where it kept it. */
function dayOf(held: WorkInstant | undefined, own: WorkInstant | null | undefined) {
  return (held ?? own)?.date;
}

/**
 * The dates a base carried of a task, as times: the start and the finish it held, the date of the
 * task where it kept it. None without a date nor a duration in it: nothing of the dates differs.
 */
function carriedBy(task: GanttTask, held: GanttTaskBase | undefined): CarriedDates | undefined {
  const [start, finish] = [held?.start ?? undefined, held?.finish ?? undefined];
  const dated = start !== undefined || finish !== undefined;
  if (held === undefined || !(dated || carriesDuration(held))) {
    return undefined;
  }
  const [from, to] = [placeOf(task, start, false), placeOf(task, finish, true)];
  return from === undefined || to === undefined
    ? undefined
    : {
        start: from,
        finish: to,
        startDate: dayOf(start, task.start),
        finishDate: dayOf(finish, task.finish),
        dated,
      };
}

/** What a base carried of the dates, if it dated the task. */
function datedBy(carried: CarriedDates | undefined): CarriedDates | undefined {
  return carried?.dated === true ? carried : undefined;
}

/** The bar of the base a task carries, on the axis that reaches it; none for a task without. */
function baseBar(
  carried: CarriedDates | undefined,
  at: (time: number) => number,
): GanttBaseBar | undefined {
  return carried === undefined
    ? undefined
    : {
        from: at(carried.start),
        to: at(carried.finish),
        start: carried.startDate,
        finish: carried.finishDate,
      };
}

/**
 * The layout of the Gantt over the rows of an answer, in its order: the axis over their dates, the
 * bar of each task, the links between the rows. An answer without a date has an axis without ticks,
 * and no bar. The planning start date of the structure (`start`, a day of the calendar) is placed
 * on the axis at the start of its day, the axis extending to include it when the rows have dates.
 *
 * On a branch, `difference` tells what the grid marks on a row (US-4930): the bar of a task
 * added, modified or removed bears it, a task removed is drawn at the dates of its base, and a task
 * modified whose base carries a date or the duration has the bar of its base beside it. The axis is
 * that of the dates the rows have, reaching the dates the base carried of the rows marked, so
 * that no base bar is cut; the layout compares nothing, the base is the server's.
 */
export function ganttLayout<Row extends GanttRow>(
  rows: readonly Row[],
  start?: string,
  difference?: (row: Row) => string | null | undefined,
): GanttLayout {
  const marks = new Map(
    difference === undefined ? [] : rows.map((row) => [row.node_id, differenceOf(difference(row))]),
  );
  // What the base carried of a row marked modified or removed, which the bar of the base shows.
  const carriedOf = (row: GanttRow) => {
    const kind = marks.get(row.node_id);
    const { task } = row;
    if (kind === undefined || task === null || task === undefined) {
      return undefined;
    }
    const carried = carriedBy(task, row.base?.task);
    return kind === "removed" ? datedBy(carried) : carried;
  };
  const times = rows
    .flatMap((row) => {
      const { task } = row;
      const carried = carriedOf(row);
      return [
        anchor(task, false) ?? [],
        anchor(task, true) ?? [],
        carried?.start ?? [],
        carried?.finish ?? [],
      ];
    })
    .flat();
  // The axis reaches the planning start date, so that its mark is always drawn: a structure whose
  // tasks all begin after it, or whose dates are all before it, still shows where it stands.
  if (start !== undefined && times.length > 0) {
    times.push(midnight(start));
  }
  const ticks = monthTicks(
    times.map((time) => new Date(time).toISOString()),
    true,
  );
  const first = ticks[0] ?? 0;
  const span = (ticks.at(-1) ?? first + DAY) - first;
  const at = (time: number) => (time - first) / span;
  const index = new Map(rows.map((row, at) => [row.node_id, at]));
  const links = linksOf(rows, index);
  const parts = partsByRow(links, at);
  const marked = start === undefined ? undefined : at(midnight(start));
  const barOf = (row: GanttRow): GanttBar | undefined => {
    const { task } = row;
    const [start, finish] = [anchor(task, false), anchor(task, true)];
    if (task === null || task === undefined || start === undefined || finish === undefined) {
      return undefined;
    }
    const kind = marks.get(row.node_id);
    const carried = carriedOf(row);
    // A task removed is read in its place, which its base gave it: at its dates, of the base where
    // the branch carries them (`carriedOf` has kept those it dated only).
    const moved = kind === "removed" ? carried : undefined;
    return {
      from: at(moved?.start ?? start),
      to: at(moved?.finish ?? finish),
      nature: natureOf(task),
      critical: task.is_critical === true,
      difference: kind,
      base: kind === "modified" ? baseBar(carried, at) : undefined,
    };
  };
  const bars = difference === undefined ? [] : rows.flatMap((row) => barOf(row) ?? []);
  return {
    differences: DIFFERENCES.filter((kind) => bars.some((bar) => bar.difference === kind)),
    based: bars.some((bar) => bar.base !== undefined),
    ticks,
    at,
    start: marked !== undefined && ticks.length > 1 ? marked : undefined,
    bar: barOf,
    links: (nodeId) => {
      const row = index.get(nodeId);
      return (row === undefined ? undefined : parts.get(row)) ?? [];
    },
    crossing: (before) =>
      links
        .filter(
          (link) => Math.min(link.from, link.to) < before && Math.max(link.from, link.to) >= before,
        )
        .map((link) => ({ ...partAt(link, -1, at), part: "passes" as const })),
  };
}
