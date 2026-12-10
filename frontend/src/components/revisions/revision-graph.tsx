// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cell of the graph of the history of the revisions (US-4250), at the head of each row, drawn
 * by the front without a library: the trunk of the revisions with a point for each — the reference
 * ringed, the current revision hollow —, and a lane for each amendment beside it, from the revision
 * of its birth, where it leaves the trunk in a curve, to that of its merge, where it curves back
 * into it, or of its abandonment, where it stops on a cross. The lanes are `revisionLanes`'.
 *
 * Each row draws its own `<svg>`, laid over its whole cell — a pixel beyond above and below, over
 * the border between two rows —, its strokes running from edge to edge: the lines of the rows meet
 * whatever the height a description or a list of amendments gives a row. What a row draws around
 * its point is set from the middle of the cell, by a nested `<svg>` at half its height; a stroke to
 * the edge runs far beyond it, and the cell clips it.
 *
 * The graph is hidden from a screen reader: the column « Avenants » says the same in words
 * (WF-IHM-0070). Its colours are the tokens of the theme, the four lanes those of the series of a
 * chart, measured in both modes (`contrast.test.ts`).
 */
import { useTranslations } from "next-intl";

import { TableCell } from "@/components/ui/table";

import { type GraphRow, type LaneMark, MAX_LANES } from "./revision-lanes";

/** The abscissa of the trunk, and the room between two lanes. */
const TRUNK = 8;
const STEP = 12;
/** The rise of the curve of a birth or of a merge. */
const RISE = 8;
/** Beyond any row: a stroke to the edge of the cell runs that far, and the cell clips it. */
const FAR = 10_000;

/** The half side of the cross an abandoned amendment stops on. */
const CROSS = 4;

/** The colour of each lane, a series of a chart, as a stroke and as a fill. */
const LANE_COLOURS = [
  { stroke: "stroke-chart-1", fill: "fill-chart-1" },
  { stroke: "stroke-chart-2", fill: "fill-chart-2" },
  { stroke: "stroke-chart-3", fill: "fill-chart-3" },
  { stroke: "stroke-chart-4", fill: "fill-chart-4" },
] as const;

/**
 * The curve between the trunk, at the middle of a row, and a lane, from one point to the other:
 * bent on the corner where the lane meets the middle, it runs across at the trunk and along the
 * lane at the lane.
 */
function curve(x1: number, y1: number, x2: number, y2: number, lane: number): string {
  return ["M", x1, y1, "Q", lane, 0, x2, y2].join(" ");
}

/** How the point of a revision is drawn. */
export type RevisionPoint = "reference" | "marked" | "current";

/** The abscissa of a lane. */
function laneX(lane: number): number {
  return TRUNK + STEP * (lane + 1);
}

/** The width of the graph, for the lanes it draws. */
export function graphWidth(lanes: number): number {
  return laneX(Math.min(lanes, MAX_LANES) - 1) + TRUNK;
}

/**
 * What a lane draws in a row, around the middle of the cell; its curves leave and join the trunk at
 * the edge of the point of the revision (`start`), which a hollow point leaves empty.
 */
function Lane({ mark, start }: { readonly mark: LaneMark; readonly start: number }) {
  const x = laneX(mark.lane);
  const colour = LANE_COLOURS[mark.lane % LANE_COLOURS.length] ?? LANE_COLOURS[0];
  // Where the lane leaves the middle: above the curve of its birth, below that of its merge.
  const from = mark.born ? -RISE : 0;
  const to = mark.end === "merged" ? RISE : 0;
  return (
    <g className={colour.stroke} fill="none" strokeWidth={2} strokeLinecap="round">
      {mark.above ? <line x1={x} y1={from} x2={x} y2={-FAR} /> : null}
      {mark.below ? <line x1={x} y1={to} x2={x} y2={FAR} /> : null}
      {mark.born ? <path d={curve(start, 0, x, -RISE, x)} data-born="" /> : null}
      {mark.end === "merged" ? <path d={curve(x, RISE, start, 0, x)} data-end="merged" /> : null}
      {mark.born && mark.end === "merged" ? <line x1={x} y1={-RISE} x2={x} y2={RISE} /> : null}
      {mark.end === "abandoned" ? (
        <g data-end="abandoned">
          <line x1={x - CROSS} y1={-CROSS} x2={x + CROSS} y2={CROSS} />
          <line x1={x + CROSS} y1={-CROSS} x2={x - CROSS} y2={CROSS} />
        </g>
      ) : null}
      {mark.carried ? (
        <circle cx={x} cy={from} r={3} className={colour.fill} stroke="none" data-carried="" />
      ) : null}
    </g>
  );
}

/** The point of a revision on the trunk, and the radius the trunk stops at around it. */
function Point({ point }: { readonly point: RevisionPoint }) {
  if (point === "reference") {
    return (
      <g data-point="reference">
        <circle cx={TRUNK} cy={0} r={4} className="fill-primary" />
        <circle
          cx={TRUNK}
          cy={0}
          r={6.5}
          className="stroke-primary"
          fill="none"
          strokeWidth={1.5}
        />
      </g>
    );
  }
  if (point === "current") {
    return (
      <circle
        cx={TRUNK}
        cy={0}
        r={4}
        className="stroke-primary"
        fill="none"
        strokeWidth={2}
        data-point="current"
      />
    );
  }
  return <circle cx={TRUNK} cy={0} r={4} className="fill-primary" data-point="marked" />;
}

/**
 * What the trunk and the curves leave free around the point of a revision: the outer edge of the
 * ring of the reference, of the hollow point of the current revision; nothing around a full point.
 */
const POINT_RADIUS: Record<RevisionPoint, number> = { reference: 7.25, marked: 0, current: 5 };

/** The props of the cell of the graph of a row. */
export interface GraphCellProps {
  /** What the row draws: its lanes, and the amendments it mentions that are not drawn. */
  readonly row: GraphRow;
  /** How the point of its revision is drawn. */
  readonly point: RevisionPoint;
  /** Whether a revision stands above it, more recent, and below it, older. */
  readonly above: boolean;
  readonly below: boolean;
  /** The width of the graph, the same in every row. */
  readonly width: number;
}

/** Render the cell of the graph of a row of the history, hidden from a screen reader. */
export function GraphCell({ row, point, above, below, width }: GraphCellProps) {
  const t = useTranslations("revisionScreen.history");
  const gap = POINT_RADIUS[point];
  return (
    <TableCell className="relative p-0" style={{ minWidth: width }}>
      <svg
        aria-hidden="true"
        width={width}
        className="absolute -top-px left-0 h-[calc(100%+2px)] overflow-hidden"
        focusable="false"
        data-graph=""
      >
        <svg y="50%" overflow="visible">
          <g className="stroke-muted-foreground" strokeWidth={2}>
            {above ? <line x1={TRUNK} y1={-gap} x2={TRUNK} y2={-FAR} /> : null}
            {below ? <line x1={TRUNK} y1={gap} x2={TRUNK} y2={FAR} /> : null}
          </g>
          {row.lanes.map((mark) => (
            <Lane key={mark.lane} mark={mark} start={TRUNK + gap} />
          ))}
          <Point point={point} />
        </svg>
      </svg>
      {row.hidden === 0 ? null : (
        <span
          aria-hidden="true"
          className="block py-1.5 pr-1 text-xs text-muted-foreground tabular-nums"
          style={{ paddingLeft: width }}
        >
          {t("hiddenAmendments", { count: row.hidden })}
        </span>
      )}
    </TableCell>
  );
}
