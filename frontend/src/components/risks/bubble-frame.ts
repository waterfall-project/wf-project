// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The frame of the bubble chart of the risks, in pixels and in the units of its axes (US-4350):
 * the margins of the plot, the room the bubbles are moved apart in, the band of the opportunities
 * and the sizes of a bubble. A module of its own, with no component in it, so that the parcours of
 * bout en bout read the same figures as the drawing and do not copy them.
 */

/**
 * The diameter of the bubble of the heaviest risk, and the least a bubble measures, in pixels: the
 * diameter is proportional to the severity in amount, never under what leaves a bubble visible and
 * a target a pointer reaches.
 */
export const BUBBLE = { smallest: 12, largest: 40 } as const;

/**
 * The legend above the plot, in pixels: the padding ECharts gives it, the most lines it takes —
 * its five entries in a drawing of 320 points —, the height of its text, and the gap ECharts
 * leaves between two entries, across and down. The icons are narrow enough for the three zones to
 * share a line at 320 points (#6162).
 */
export const LEGEND = {
  padding: 5,
  lines: 3,
  textHeight: 16,
  itemGap: 6,
  itemWidth: 18,
  itemHeight: 14,
} as const;

/**
 * The height of a line of the legend, in pixels: the higher of its icon and its text. The drawing
 * gives it to its text (`textStyle.lineHeight`), so that the margin above the plot follows it.
 */
export const LEGEND_LINE = Math.max(LEGEND.itemHeight, LEGEND.textHeight);

/** The room left between the foot of the legend and the top of the plot, in pixels. */
const UNDER_LEGEND = 5;

/** The margins of the plot in the drawing, in pixels: that above holds the legend (`LEGEND`). */
export const GRID = {
  left: 76,
  right: 24,
  top:
    LEGEND.padding +
    LEGEND.lines * LEGEND_LINE +
    (LEGEND.lines - 1) * LEGEND.itemGap +
    UNDER_LEGEND,
  bottom: 44,
} as const;

/**
 * The room the bubbles are moved apart in, in pixels: the height of the drawing of `Chart`
 * (18 rem), and the narrowest width it is shown at, the window of 911 points with the navigation
 * open. A wider drawing, or the exported image, only sets them further apart: the room is the
 * least, so no two bubbles moved apart cover each other at any width above it, short of a crowd
 * too dense for the place.
 */
export const ROOM = { width: 560, height: 288 } as const;

/**
 * The band of the opportunities, in the units of the axis of severity: under the matrix — which
 * runs from 0 to the number of its levels —, apart from it by a fifth of a level.
 */
export const BAND = { bottom: -0.8, top: -0.2 } as const;

/** The ordinate of an opportunity: the middle of its band. */
export const IN_BAND = (BAND.bottom + BAND.top) / 2;

/** The space a bubble leaves free on each side of its band, in pixels. */
const BAND_MARGIN = 2;

/**
 * The height of the band of the opportunities in the least room, in pixels, for a matrix of
 * `levels` levels of severity: four at the most shown here.
 */
export function bandHeight(levels = 4): number {
  const unit = (ROOM.height - GRID.top - GRID.bottom) / (levels - BAND.bottom);
  return unit * (BAND.top - BAND.bottom);
}

/**
 * The largest diameter of the bubble of an opportunity, in pixels: the height of its band, less a
 * margin on each side, so that it does not spill over onto the axis nor onto the first row of the
 * matrix.
 */
export function opportunityLargest(levels = 4): number {
  return Math.floor(bandHeight(levels)) - 2 * BAND_MARGIN;
}
