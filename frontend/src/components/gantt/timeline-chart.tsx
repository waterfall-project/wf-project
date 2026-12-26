// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A timeline drawn as a frieze (FBS-4.3.1, WF-PLA-0140, US-0530, #1068), apart from the Gantt: on
 * the axis of time of the Gantt, at its levels and its zoom (`GanttRows`, `GanttAxis`), each task
 * inscribed is a rectangle from its start to its finish that holds its name — cut short when the
 * rectangle is too narrow, whole in its tooltip and in its accessible name —, and each milestone a
 * vertical line across the frieze, its name and its date at the foot. The dates are those the API
 * gives; nothing is scheduled here.
 *
 * The rectangles lie in lanes (`lanes.ts`): stacked automatically, in the order of the plan, unless
 * the user placed them, and moved from lane to lane by dragging them with the mouse, or by Alt and
 * the up and down arrows on the rectangle the keyboard is on. A move into a lane where the
 * rectangle would overlap another is refused, said, and nothing moves; Escape gives up a drag. The
 * lanes are a display preference of each user, by timeline (`DisplayPreferences.timelines`,
 * WF-ADM-0040), recorded after a pause as the settings of a grid are; moving a lane modifies no
 * task. Lanes and colours follow the page read anew without the frieze being mounted again
 * (US-4820), by the rule of `kept-values.ts`.
 *
 * Each rectangle and each milestone may be given a colour by the user (US-4300, WF-PLA-0140-A): a
 * display preference too, by timeline and by task (`TimelinePreferences.colors`, `colors.ts`),
 * recorded with the lanes, which the account replaces whole with them. The command « Colour » opens
 * the colour picker over the items selected — Space on the one the keyboard is on, Ctrl or Shift
 * and a click, Ctrl and A for all — or over that one when none is selected; the milestones are
 * coloured as the tasks, and keep their line; the name stays written, in the ink that reads on the
 * colour (`labelInk`, contrast AA), and the image exported draws the colours shown. A colour kept
 * for a task no longer inscribed is ignored; one the service refuses leaves the screen, which goes
 * back to the colours the account holds (`kept-colours.ts`).
 *
 * The frieze is one stop of the keyboard, named after the timeline, which moves among its
 * rectangles and milestones by the left and right arrows (`aria-activedescendant`), the axis
 * scrolling to keep it in view; each rectangle and each milestone is named by its task, its dates
 * and its lane, and the table under the frieze reads the same (WF-IHM-0100). It is exported as a
 * PNG image as it is laid out (the days off are not tinted), with the name of the timeline, the
 * project, the revision and the date of calculation of the dates (WF-IHM-0130), drawn anew on a
 * canvas as every chart is (`exportPng`).
 */
"use client";

import type { CustomSeriesOption } from "echarts/charts";
import { Check, ImageDown, Rows3 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import {
  type KeyboardEvent,
  type PointerEvent,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";

import type { components } from "@/api/generated/schema";
import { updateTimelinePreferences } from "@/api/actions/preferences";
import type { Dated } from "@/api/problem";
import {
  type ChartOption,
  type ChartPalette,
  type ChartExport,
  type ChartProvenance,
  type ExportSize,
  exportPng,
  Probes,
  readPalette,
  timeAxis,
  useProvenance,
} from "@/components/chart/chart";
import { ColourCommand, useColours } from "@/components/colours/colour-command";
import type { Colors } from "@/components/colours/colours";
import { useKeptColours } from "@/components/colours/kept-colours";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { UNAVAILABLE } from "@/components/commands/offer";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { pressesKey, shortcutKeys } from "@/components/commands/shortcuts";
import { type KeptWrite, useKeptWriter } from "@/components/grid/settings";
import { Button } from "@/components/ui/button";
import { ColorFill, ColorLine } from "@/components/ui/color-swatch";
import { labelInk, needsRim } from "@/components/ui/color-tint";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatLocale, formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import { KEPT_COLORS, timelinePreferences } from "./colors";
import { GanttAxis, GanttRows, useGanttView, zoomCommands } from "./gantt";
import { useKeptLanes } from "./kept-lanes";
import { percent } from "./scale";
import {
  type LaneMove,
  laneCount,
  type Lanes,
  type LaneSpan,
  keptLanes,
  movedBy,
  movedTo,
  stackLanes,
} from "./lanes";
import { finishTime, startTime } from "./layout";
import type { TimelineTask } from "./timeline";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/**
 * The height of a lane, and the room a rectangle leaves above and below itself in it, in pixels.
 */
const LANE = 32;
const INSET = 4;

/** The height of the foot of the frieze, where the milestones are named. */
const FOOT = 36;

/** The room the drawing of the image leaves on each side and above, the axis below, in pixels. */
const IMAGE_SIDE = 16;
const IMAGE_TOP = 16;
const IMAGE_AXIS = 32;

/** The width a name of a milestone takes at most, centred on its line. */
const MILESTONE_NAME = 128;

/**
 * Where the name of a milestone stands against its line, `at` pixels into an axis of `room`:
 * centred on it, but held within the frame near the edges — written inwards, from the line.
 */
function nameAnchor(at: number, room: number): { readonly shift: number; readonly align: string } {
  if (at < MILESTONE_NAME / 2) {
    return { shift: 0, align: "text-left" };
  }
  if (room - at < MILESTONE_NAME / 2) {
    return { shift: -MILESTONE_NAME, align: "text-right" };
  }
  return { shift: -MILESTONE_NAME / 2, align: "text-center" };
}

/** What the frieze draws of a task: its rectangle or its line, and how it is named. */
interface Drawn {
  readonly id: string;
  readonly label: string;
  readonly from: number;
  readonly to: number;
  readonly start: string;
  readonly finish: string;
}

/**
 * The rectangles and the milestones of the tasks that have dates, in the order of the plan, and
 * all of them together in that order, which the keyboard walks.
 */
function drawnOf(tasks: readonly TimelineTask[], locale: Locale) {
  const rectangles: Drawn[] = [];
  const milestones: Drawn[] = [];
  const all: Drawn[] = [];
  for (const node of tasks) {
    const task = node.task;
    if (task?.start == null || task.finish == null) {
      continue;
    }
    const drawn = {
      id: node.lineage_id,
      label: task.label,
      from: startTime(task.start),
      to: finishTime(task.finish),
      start: formatPlanningDate(task.start.date, locale, "short"),
      finish: formatPlanningDate(task.finish.date, locale, "short"),
    };
    (task.is_milestone ? milestones : rectangles).push(drawn);
    all.push(drawn);
  }
  return { rectangles, milestones, all };
}

/** What the frieze is given: its timeline, its tasks, the lanes kept. */
export interface TimelineChartProps {
  /** The name of the timeline. */
  readonly name: string;
  /** The identifier of the timeline, which its lanes are kept under. */
  readonly timeline: string;
  /** The tasks inscribed to it, in the order of the plan. */
  readonly tasks: readonly TimelineTask[];
  /** The lanes the account kept for it; none, stacked automatically. */
  readonly kept: Readonly<Record<string, number>> | undefined;
  /** The colours the account kept for it, by task; none, every task has the default colour. */
  readonly colors?: Colors | undefined;
  /** The project and the revision, which the exported image names. */
  readonly provenance: ChartProvenance;
  /** When the preferences were read, on the clock of the server of Next (`readAtOf`). */
  readonly readAt: number | undefined;
  /** The instant the dates were last calculated at (`scheduled_at`), which the image names. */
  readonly scheduledAt: string;
  /** The scope the level of the zoom is kept under for the session. */
  readonly scope: string;
}

/** Render a timeline as a frieze, on the axis of the Gantt, at its level of zoom. */
export function TimelineChart(props: TimelineChartProps) {
  return (
    <GanttRows rows={props.tasks} scope={props.scope}>
      <Frieze {...props} />
    </GanttRows>
  );
}

/**
 * The option of the exported image: the rectangles in their lanes as the frieze lays them out, the
 * milestones across, on an axis of time in UTC — dates of planning have no time zone.
 */
function friezeOption(
  palette: ChartPalette,
  locale: Locale,
  drawn: { readonly rectangles: readonly Drawn[]; readonly milestones: readonly Drawn[] },
  lanes: Lanes,
  ticks: readonly number[],
  colors: Colors,
  image: { readonly width: number; readonly foot: number; readonly screen: number },
): ChartOption {
  const first = ticks[0] ?? 0;
  // The axis of the image spans the months of the screen, no month more: ticks are the first of the
  // months up to the first one after the latest instant, so the last tick stands at the very end
  // (`monthTicks` adds a month when an instant falls on a tick).
  const last = ticks.at(-1) ?? first;
  const bounds = [first, Math.max(last - 1, first)];
  const count = Math.max(laneCount(lanes), 1);
  const font = (size: number) => `${String(size)}px ${palette.font}`;
  const rectangle: NonNullable<CustomSeriesOption["renderItem"]> = (params, api) => {
    const lane = Number(api.value(2));
    const colour = colors[drawn.rectangles[params.dataIndex]?.id ?? ""];
    const [x0 = 0, y0 = 0] = api.coord([api.value(0), lane]);
    const [x1 = 0, y1 = 0] = api.coord([api.value(1), lane + 1]);
    return {
      type: "group",
      children: [
        {
          type: "rect",
          shape: { x: x0, y: y0 + INSET, width: Math.max(x1 - x0, 2), height: y1 - y0 - 2 * INSET },
          style: {
            fill: colour ?? palette.background,
            stroke: palette.series[0] ?? palette.mark,
          },
        },
        {
          type: "text",
          x: x0 + 4,
          y: (y0 + y1) / 2,
          style: {
            text: drawn.rectangles[params.dataIndex]?.label ?? "",
            width: Math.max(x1 - x0 - 8, 0),
            overflow: "truncate",
            fill: colour === undefined ? palette.mark : labelInk(colour),
            font: font(11),
            verticalAlign: "middle",
          },
        },
      ],
    };
  };
  const milestone: NonNullable<CustomSeriesOption["renderItem"]> = (params, api) => {
    const each = drawn.milestones[params.dataIndex];
    const colour = colors[each?.id ?? ""];
    const [x = 0, top = 0] = api.coord([api.value(0), 0]);
    const [, bottom = 0] = api.coord([api.value(0), count]);
    return {
      type: "group",
      children: [
        // A colour too close to the background to be a graphic of its own gets a rim of the ink.
        // As on the screen, it is 2 wider than the line, which is thinner here (2, not 3).
        ...(colour !== undefined && needsRim(colour)
          ? [
              {
                type: "line" as const,
                shape: { x1: x, y1: top, x2: x, y2: bottom },
                style: { stroke: palette.mark, lineDash: [4, 3], lineWidth: 4 },
              },
            ]
          : []),
        {
          type: "line",
          shape: { x1: x, y1: top, x2: x, y2: bottom },
          style: {
            stroke: colour ?? palette.mark,
            lineDash: [4, 3],
            lineWidth: colour === undefined ? 1 : 2,
          },
        },
        {
          type: "text",
          x,
          y: bottom + 4,
          style: {
            text: `${each?.label ?? ""}\n${each?.finish ?? ""}`,
            width: MILESTONE_NAME,
            overflow: "truncate",
            // Written as on the screen: centred on its line, inwards near the edges (US-4640).
            align: textAlign(
              nameAnchor(
                ((x - IMAGE_SIDE) / (image.width - 2 * IMAGE_SIDE)) * image.screen,
                image.screen,
              ).align,
            ),
            fill: palette.mark,
            font: font(10),
          },
        },
      ],
    };
  };
  return {
    useUTC: true,
    textStyle: { fontFamily: palette.font, color: palette.text },
    grid: { left: IMAGE_SIDE, right: IMAGE_SIDE, top: IMAGE_TOP, bottom: IMAGE_AXIS + image.foot },
    xAxis: timeAxis(
      palette,
      formatLocale(locale),
      bounds.map((time) => new Date(time).toISOString()),
      true,
      true,
    ),
    yAxis: { type: "value", min: 0, max: count, inverse: true, show: false },
    series: [
      {
        type: "custom",
        clip: true,
        data: drawn.rectangles.map((each) => [each.from, each.to, lanes.get(each.id) ?? 0]),
        encode: { x: [0, 1], y: 2 },
        renderItem: rectangle,
      },
      {
        type: "custom",
        data: drawn.milestones.map((each) => [each.to, 0]),
        encode: { x: 0, y: 1 },
        renderItem: milestone,
      },
    ],
  };
}

/** The alignment of the text of an image for the way the screen writes a name of a milestone. */
function textAlign(anchor: string): "left" | "center" | "right" {
  if (anchor === "text-left") {
    return "left";
  }
  return anchor === "text-right" ? "right" : "center";
}

/**
 * The size of the image of a frieze: the width of its drawing at the zoom shown and the height of
 * its lanes and its foot, between the margins and under the head the image is given (US-4640).
 */
export function friezeSize(drawing: number, lanes: number, foot: number, head: number): ExportSize {
  return {
    width: Math.ceil(drawing) + 2 * IMAGE_SIDE,
    height: head + IMAGE_TOP + lanes * LANE + IMAGE_AXIS + foot,
  };
}

/**
 * Export the frieze as an image, in the palette the document shows now: the whole of the timeline
 * at the scale of the screen (`friezeSize`), not drawn, and the side that passes the bound of a
 * canvas returned, when it would be too large.
 */
function exportFrieze(
  probes: HTMLElement | null,
  option: (palette: ChartPalette, width: number) => ChartOption,
  image: ChartExport,
  drawing: { readonly width: number; readonly lanes: number; readonly foot: number },
): "width" | "height" | undefined {
  if (probes === null) {
    return undefined;
  }
  const palette = readPalette(probes, false);
  const { width } = friezeSize(drawing.width, drawing.lanes, drawing.foot, 0);
  return exportPng(option(palette, width), palette, image, (head) =>
    friezeSize(drawing.width, drawing.lanes, drawing.foot, head),
  );
}

/** What a move says, or nothing for one that changes nothing. */
function said(
  t: ReturnType<typeof useTranslations<"timelines.chart">>,
  move: LaneMove,
  task: Drawn,
  from: number,
  labelOf: (id: string) => string,
): string | undefined {
  switch (move.kind) {
    case "moved":
      return t("moved", { task: task.label, lane: move.lane + 1 });
    case "overlap":
      return t("overlap", {
        task: task.label,
        other: labelOf(move.with),
        lane: move.lane + 1,
        from: from + 1,
      });
    case "edge":
      return t(move.edge, { task: task.label });
    case "stayed":
      return undefined;
  }
}

/** Whether a key of the lanes kept designates an inscribed task, else restacking is for nothing. */
function designatesInscribed(
  placed: Readonly<Record<string, number>> | undefined,
  inscribed: ReadonlySet<string>,
): boolean {
  return Object.keys(placed ?? {}).some((id) => inscribed.has(id));
}

/** The frieze, in the Gantt around it: its commands, its axis, its drawing, its table. */
function Frieze({
  name,
  timeline,
  tasks,
  kept,
  colors,
  readAt,
  provenance,
  scheduledAt,
}: TimelineChartProps) {
  const t = useTranslations("timelines.chart");
  const tz = useTranslations("gantt");
  const commands = useTranslations("commands");
  const tc = useTranslations("chart");
  const tg = useTranslations("grid.columns");
  const locale = useLocale();
  const view = useGanttView();
  const drawn = useMemo(() => drawnOf(tasks, locale), [tasks, locale]);
  const spans: readonly LaneSpan[] = drawn.rectangles;
  const { placed, setPlaced, settled: lanesEnded, reread: rereadLanes } = useKeptLanes(kept);
  const lanes = useMemo(() => stackLanes(spans, placed), [spans, placed]);
  const count = laneCount(lanes);
  // What the keyboard walks: the rectangles and the milestones, in the order of the plan.
  const reachable = drawn.all;
  const [chosen, setActive] = useState(reachable[0]?.id);
  // The item the keyboard is on, the first when the one chosen is no longer among the tasks.
  const active = reachable.some((each) => each.id === chosen) ? chosen : reachable[0]?.id;
  const inscribed = useMemo(() => new Set(tasks.map((node) => node.lineage_id)), [tasks]);
  const [drag, setDrag] = useState<{ readonly id: string; readonly lane: number }>();
  // What was said last, counted: the same sentence said twice is replaced in the live region, and
  // so read again.
  const [message, setMessage] = useState<{ readonly text: string; readonly count: number }>();
  // The colours held, which go back to those the account holds when it refuses a write.
  const {
    colours: coloured,
    setColours: setColoured,
    settled: coloursEnded,
    reread: rereadColours,
  } = useKeptColours(colors);
  const settled = useCallback(
    (sent: TimelinePreferences | null, result: Dated, write: KeptWrite) => {
      lanesEnded(sent, result, write);
      coloursEnded(sent, result, write);
    },
    [lanesEnded, coloursEnded],
  );
  const writer = useKeptWriter<TimelinePreferences | null>(
    timeline,
    updateTimelinePreferences,
    settled,
  );
  // The lanes and the colours of the page read anew, the tasks or the preferences of which are
  // then new objects, unless the page was read before the last write ended.
  const { pending } = writer;
  useEffect(() => {
    const waits = pending();
    rereadLanes(kept, readAt, waits);
    rereadColours(colors, readAt, waits);
  }, [tasks, kept, colors, readAt, pending, rereadLanes, rereadColours]);
  const exported = useProvenance(provenance, name, scheduledAt, t("file"));
  const ids = useId();
  const frame = useRef<HTMLDivElement>(null);
  const drawing = useRef<SVGSVGElement>(null);
  const probes = useRef<HTMLSpanElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const element = frame.current;
    if (element === null) {
      return undefined;
    }
    const size = new ResizeObserver(() => {
      setWidth(element.clientWidth);
    });
    size.observe(element);
    setWidth(element.clientWidth);
    return () => {
      size.disconnect();
    };
  }, []);

  const labelOf = (id: string) => drawn.rectangles.find((each) => each.id === id)?.label ?? id;
  // The status of the chart alone, read out beside it: a gesture of the display (a lane, the
  // stacking of the rectangles) with no object to name, and nothing to note in the history of the
  // messages.
  const say = (text: string) => {
    setMessage((last) => ({ text, count: (last?.count ?? 0) + 1 }));
  };
  // A lane kept for a key that designates no inscribed task — a node identifier kept before 1.6.0,
  // a task taken out — designates nothing: it is left out of what a colour writes, as it is of what
  // a move writes, so that the unknown key disappears at the next write (US-4580).
  const placedKnown =
    placed === undefined
      ? undefined
      : Object.fromEntries(Object.entries(placed).filter(([id]) => inscribed.has(id)));
  // Restacking offers itself only when a key designates an inscribed task: a preference of unknown
  // keys alone would be written as null for nothing (#6493).
  const canRestack = designatesInscribed(placed, inscribed);
  // Recorded after a pause with the lanes, which the account replaces whole with the colours.
  const colouring = useColours({
    colors: coloured,
    setColors: setColoured,
    drawn: inscribed,
    reachable,
    active,
    keeps: "shown",
    limit: { most: KEPT_COLORS, full: t("colorsFull") },
    say,
    record: (next) => {
      writer.record(timelinePreferences(placedKnown, next));
    },
  });
  const { shown, selected, select, toggle } = colouring;
  // Scroll the axis to bring a rectangle into the frame, so that the focus stays seen.
  const show = (id: string | undefined) => {
    const span = reachable.find((each) => each.id === id);
    if (view !== undefined && span !== undefined) {
      view.reveal(view.layout.at(span.from), view.layout.at(span.to));
    }
  };
  const apply = (id: string, move: LaneMove) => {
    const task = drawn.rectangles.find((each) => each.id === id);
    if (task === undefined) {
      return;
    }
    const sentence = said(t, move, task, lanes.get(id) ?? 0, labelOf);
    if (sentence !== undefined) {
      say(sentence);
    }
    if (move.kind === "moved") {
      const recorded = keptLanes(spans, move.lanes, id, placed);
      setPlaced(recorded);
      writer.record(timelinePreferences(recorded, shown));
    }
  };
  const restack = () => {
    if (!canRestack) {
      return;
    }
    setPlaced(undefined);
    writer.record(timelinePreferences(undefined, shown));
    say(t("restacked"));
  };
  const laneAt = (clientY: number) =>
    Math.floor((clientY - (drawing.current?.getBoundingClientRect().top ?? 0)) / LANE);

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape" && drag !== undefined) {
      // A drag given up: the rectangle goes back to its lane, and nothing is written.
      event.preventDefault();
      setDrag(undefined);
    } else if (event.key === "Escape" && selected.size > 0) {
      event.preventDefault();
      select(new Set());
    } else if (
      pressesKey("selectItem", event.key) &&
      active !== undefined &&
      !(event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)
    ) {
      event.preventDefault();
      toggle(active);
    } else if (pressesKey("selectAllItems", event.key) && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      select(new Set(reachable.map((each) => each.id)));
    } else {
      moveByKey(event);
    }
  };
  const moveByKey = (event: KeyboardEvent) => {
    const at = reachable.findIndex((each) => each.id === active);
    if (at === -1) {
      return;
    }
    const step = { ArrowUp: -1, ArrowDown: 1 }[event.key] as -1 | 1 | undefined;
    if (event.altKey && step !== undefined) {
      event.preventDefault();
      // A milestone has no lane: only a rectangle moves, and the milestone says so.
      if (spans.some((span) => span.id === active)) {
        apply(active ?? "", movedBy(spans, lanes, active ?? "", step));
        show(active);
      } else {
        say(t("milestoneFixed"));
      }
      return;
    }
    if (event.altKey || event.ctrlKey || event.metaKey) {
      return;
    }
    const next = {
      ArrowLeft: at - 1,
      ArrowRight: at + 1,
      Home: 0,
      End: reachable.length - 1,
    }[event.key];
    if (next !== undefined) {
      event.preventDefault();
      const reached = reachable[Math.min(Math.max(next, 0), reachable.length - 1)]?.id;
      setActive(reached);
      show(reached);
    }
  };
  const pointer = (id: string) => ({
    onPointerDown: (event: PointerEvent<HTMLDivElement>) => {
      if (event.button !== 0) {
        return;
      }
      event.preventDefault();
      frame.current?.focus();
      setActive(id);
      if (event.ctrlKey || event.metaKey || event.shiftKey) {
        toggle(id);
        return;
      }
      // A plain click replaces the selection: it is lifted, and this item is the one aimed at.
      if (selected.size > 0) {
        select(new Set());
      }
      setDrag({ id, lane: lanes.get(id) ?? 0 });
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    onPointerMove: (event: PointerEvent<HTMLDivElement>) => {
      if (drag?.id === id) {
        setDrag({ id, lane: Math.min(Math.max(laneAt(event.clientY), 0), count) });
      }
    },
    onPointerUp: (event: PointerEvent<HTMLDivElement>) => {
      if (drag?.id === id) {
        setDrag(undefined);
        apply(id, movedTo(spans, lanes, id, laneAt(event.clientY)));
      }
    },
    onPointerCancel: () => {
      setDrag(undefined);
    },
  });

  // A milestone is chosen by the pointer as a rectangle is, and is never dragged.
  const choose = (id: string) => ({
    onPointerDown: (event: PointerEvent) => {
      if (event.button !== 0) {
        return;
      }
      event.preventDefault();
      frame.current?.focus();
      setActive(id);
      if (event.ctrlKey || event.metaKey || event.shiftKey) {
        toggle(id);
      } else if (selected.size > 0) {
        select(new Set());
      }
    },
  });

  if (view === undefined) {
    return null;
  }
  const shownLanes = Math.max(count + (drag === undefined ? 0 : 1), 1);
  const foot = drawn.milestones.length === 0 ? 0 : FOOT;
  const height = shownLanes * LANE + foot;
  const refused =
    drag !== undefined && movedTo(spans, lanes, drag.id, drag.lane).kind === "overlap";
  const exportImage = () => {
    const tooLarge = exportFrieze(
      probes.current,
      (palette, imageWidth) =>
        friezeOption(palette, locale, drawn, lanes, view.layout.ticks, shown, {
          width: imageWidth,
          foot,
          screen: view.width ?? width,
        }),
      exported(),
      { width: view.width ?? width, lanes: Math.max(count, 1), foot },
    );
    if (tooLarge !== undefined) {
      say(t(tooLarge === "width" ? "exportTooWide" : "exportTooHigh"));
    }
  };
  const laneName = (id: string) => (lanes.get(id) ?? 0) + 1;

  return (
    <figure aria-labelledby={`${ids}caption`} className="space-y-2">
      <figcaption className="flex flex-wrap items-start justify-between gap-2">
        <span id={`${ids}caption`} className="font-medium">
          {name}
        </span>
        <span className="flex flex-wrap gap-2">
          <span role="group" aria-label={t("zoom")} className="flex gap-1">
            {zoomCommands(view).map((command) => (
              <CommandTooltip
                key={command.key}
                label={tz(command.key)}
                help={commands(`${command.key}.help`)}
                keys={command.keys}
                unavailable={command.offered ? undefined : commands(`${command.key}.unavailable`)}
              >
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className={`size-8 ${UNAVAILABLE}`}
                  aria-label={tz(command.key)}
                  onClick={() => {
                    if (command.offered) {
                      view.zoomTo(command.step);
                    }
                  }}
                >
                  {command.icon}
                </Button>
              </CommandTooltip>
            ))}
          </span>
          <CommandTooltip
            label={t("restack")}
            help={commands("restack.help")}
            unavailable={!canRestack ? commands("restack.unavailable") : undefined}
          >
            <Button
              type="button"
              variant="outline"
              size="sm"
              className={UNAVAILABLE}
              onClick={restack}
            >
              <Rows3 aria-hidden="true" />
              {t("restack")}
            </Button>
          </CommandTooltip>
          <ColourCommand
            colouring={colouring}
            help={commands("color.help")}
            unavailable={commands("color.unavailable")}
          />
          <Button type="button" variant="outline" size="sm" onClick={exportImage}>
            <ImageDown aria-hidden="true" />
            {tc("exportPng")}
          </Button>
        </span>
      </figcaption>
      <p id={`${ids}hint`} className="text-xs text-muted-foreground">
        {t("hint")}
      </p>
      <span ref={probes} hidden>
        <Probes />
      </span>
      <div className="rounded-md border">
        <div className="relative h-9 border-b">
          <GanttAxis width={Math.max(width, 0)} />
        </div>
        <div className="px-2">
          <div
            ref={frame}
            role="group"
            tabIndex={0}
            aria-label={t("name", { name })}
            aria-describedby={`${ids}hint`}
            aria-keyshortcuts={shortcutKeys("selectItem", "selectAllItems")}
            aria-activedescendant={active === undefined ? undefined : `${ids}${active}`}
            data-gantt=""
            data-timeline=""
            className="group relative overflow-hidden focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
            onKeyDown={onKeyDown}
          >
            <svg
              ref={drawing}
              className="block overflow-visible"
              style={{
                width: view.width ?? "100%",
                height,
                transform:
                  view.width === undefined ? undefined : `translateX(-${String(view.offset)}px)`,
              }}
            >
              {view.lower.map((tick) => (
                <line
                  key={tick}
                  x1={percent(view.layout.at(tick))}
                  x2={percent(view.layout.at(tick))}
                  y1="0"
                  y2={shownLanes * LANE}
                  className="stroke-border"
                />
              ))}
              {Array.from({ length: shownLanes - 1 }, (_, lane) => (
                <line
                  key={lane}
                  x1="0"
                  x2="100%"
                  y1={(lane + 1) * LANE}
                  y2={(lane + 1) * LANE}
                  className="stroke-border"
                  strokeDasharray="2 4"
                />
              ))}
              {drawn.milestones.map((each) => {
                // The name is centred on its line, but held within the frame near its edges.
                const { shift, align } = nameAnchor(
                  view.layout.at(each.to) * (view.width ?? width),
                  view.width ?? width,
                );
                const colour = shown[each.id];
                const chosen = selected.has(each.id);
                return (
                  <svg
                    key={each.id}
                    id={`${ids}${each.id}`}
                    x={percent(view.layout.at(each.to))}
                    overflow="visible"
                    role="img"
                    aria-label={t(chosen ? "milestoneSelected" : "milestone", {
                      task: each.label,
                      date: each.finish,
                    })}
                    {...choose(each.id)}
                  >
                    <title>{each.label}</title>
                    {colour !== undefined && needsRim(colour) ? (
                      <line
                        data-rim=""
                        x1="0"
                        x2="0"
                        y1="0"
                        y2={shownLanes * LANE}
                        className="stroke-foreground"
                        strokeWidth={5}
                        strokeDasharray="4 3"
                      />
                    ) : null}
                    <ColorLine
                      colour={colour}
                      x1="0"
                      x2="0"
                      y1="0"
                      y2={shownLanes * LANE}
                      className="stroke-foreground"
                      strokeWidth={colour === undefined ? 1 : 3}
                      strokeDasharray="4 3"
                    />
                    <foreignObject
                      x={shift}
                      y={shownLanes * LANE + 2}
                      width={MILESTONE_NAME}
                      height={FOOT - 4}
                    >
                      <div
                        data-active={each.id === active}
                        className={`truncate ${align} text-[10px] leading-4 text-foreground group-focus-visible:data-[active=true]:ring-2 group-focus-visible:data-[active=true]:ring-ring ${
                          chosen ? "underline decoration-2" : ""
                        }`}
                      >
                        {chosen ? <Check aria-hidden="true" className="inline size-3" /> : null}
                        {each.label}
                      </div>
                      <div className={`${align} text-[10px] leading-4 text-muted-foreground`}>
                        {each.finish}
                      </div>
                    </foreignObject>
                  </svg>
                );
              })}
              {drawn.rectangles.map((each) => {
                const dragged = drag?.id === each.id;
                const lane = dragged ? drag.lane : (lanes.get(each.id) ?? 0);
                const colour = shown[each.id];
                const chosen = selected.has(each.id);
                return (
                  <foreignObject
                    key={each.id}
                    x={percent(view.layout.at(each.from))}
                    y={lane * LANE + INSET}
                    width={percent(
                      Math.max(view.layout.at(each.to) - view.layout.at(each.from), 0),
                    )}
                    height={LANE - 2 * INSET}
                    className="overflow-visible"
                  >
                    <ColorFill
                      colour={colour}
                      id={`${ids}${each.id}`}
                      role="img"
                      aria-label={t(chosen ? "taskSelected" : "task", {
                        task: each.label,
                        start: each.start,
                        finish: each.finish,
                        lane: laneName(each.id),
                      })}
                      title={each.label}
                      data-active={each.id === active}
                      className={`h-full min-w-2 cursor-grab touch-none truncate rounded-sm border px-1 text-xs leading-[22px] select-none group-focus-visible:data-[active=true]:ring-2 group-focus-visible:data-[active=true]:ring-ring ${
                        colour === undefined ? "bg-secondary text-secondary-foreground" : ""
                      } ${chosen ? "outline-2 outline-offset-1 outline-primary" : ""} ${
                        dragged && refused ? "border-dashed border-destructive" : "border-primary"
                      }`}
                      {...pointer(each.id)}
                    >
                      {chosen ? <Check aria-hidden="true" className="inline size-3" /> : null}
                      {each.label}
                    </ColorFill>
                  </foreignObject>
                );
              })}
            </svg>
          </div>
        </div>
      </div>
      <p role="status" aria-live="polite" className="min-h-5 text-sm">
        {message === undefined ? null : <span key={message.count}>{message.text}</span>}
      </p>
      <OutcomeNotice outcome={writer.outcome} onClear={writer.clear} dismissible />
      <details className="text-sm">
        <summary className="cursor-pointer text-muted-foreground">{t("table")}</summary>
        <Table
          aria-label={t("table")}
          list={t("table")}
          container={{ className: "mt-2 w-fit max-w-full rounded-md border" }}
          className="text-xs tabular-nums"
        >
          <TableHeader>
            <TableRow>
              <TableHead scope="col" className="text-right">
                {tg("rowNumber")}
              </TableHead>
              <TableHead scope="col">{tg("label")}</TableHead>
              <TableHead scope="col">{tg("startDate")}</TableHead>
              <TableHead scope="col">{tg("finishDate")}</TableHead>
              <TableHead scope="col">{t("lane")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {tasks.map((node) => {
              const row = [...drawn.rectangles, ...drawn.milestones].find(
                (each) => each.id === node.lineage_id,
              );
              let lane = t("undrawn");
              if (node.task?.is_milestone === true) {
                lane = t("milestoneLane");
              } else if (row !== undefined) {
                lane = String(laneName(row.id));
              }
              return (
                <TableRow key={node.node_id}>
                  <TableCell className="text-right text-muted-foreground">
                    {node.row_number}
                  </TableCell>
                  <TableCell>{node.task?.label}</TableCell>
                  <TableCell>{row?.start}</TableCell>
                  <TableCell>{row?.finish}</TableCell>
                  <TableCell>{lane}</TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </details>
    </figure>
  );
}
