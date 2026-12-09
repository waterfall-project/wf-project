// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The mark « Début » on the axis of the Gantt (US-4280): a stroke where the planning start date of
 * the structure falls (`GanttLayout.start`), so that the date stays readable once the line above
 * the grid is gone. It is drawn in the SVG of the axis, from the middle of its height, under the
 * upper row, and says its name beside the stroke.
 */
"use client";

import { useTranslations } from "next-intl";

/** The stroke and the name of the start, at a share of the drawn width; nothing without a place. */
export function StartMark({
  at,
  drawn,
}: {
  /** The place of the start on the axis, a share of its width; none, and nothing is drawn. */
  readonly at: number | undefined;
  /** The width the axis is drawn at, in pixels. */
  readonly drawn: number;
}) {
  const t = useTranslations("gantt");
  if (at === undefined) {
    return null;
  }
  return (
    <g data-start-mark="">
      <line
        x1={at * drawn}
        x2={at * drawn}
        y1="50%"
        y2="100%"
        className="stroke-primary"
        strokeWidth={2}
      />
      <text x={at * drawn} dx={4} y="68%" className="fill-primary text-[10px] font-medium">
        {t("start")}
      </text>
    </g>
  );
}
