// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a row of the Gantt draws of a task (`gantt.tsx`): the part of a link that reaches it or
 * passes it by, its bar — a bracket for a summary, a diamond for a milestone, a bar for a task —,
 * and the name of the bar. Drawn from the layout (`layout.ts`), which has placed everything.
 */
"use client";

import { formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import { barShape, BranchBar, bracketClass } from "./branch-bar";
import { type GanttBar, type GanttLinkPart, type GanttRow, percent } from "./layout";

/** The part of a link a row draws: its vertical stretch, and where it arrives its arrow. */
export function LinkPart({ link }: { readonly link: GanttLinkPart }) {
  const out = percent(link.out);
  const span = {
    leaves: link.down ? ["50%", "100%"] : ["0", "50%"],
    passes: ["0", "100%"],
    arrives: link.down ? ["0", "50%"] : ["50%", "100%"],
  }[link.part];
  const rightward = link.in >= link.out;
  return (
    <g data-link="" className="fill-muted-foreground stroke-muted-foreground">
      <line x1={out} x2={out} y1={span[0]} y2={span[1]} />
      {link.part === "arrives" ? (
        <>
          <line x1={out} x2={percent(link.in)} y1="50%" y2="50%" />
          <svg x={percent(link.in)} y="50%" overflow="visible" aria-hidden="true">
            <polygon points={rightward ? "-5,-3 0,0 -5,3" : "5,-3 0,0 5,3"} strokeWidth={0} />
          </svg>
        </>
      ) : null}
    </g>
  );
}

/** The bar of a task: a bracket for a summary, a diamond for a milestone, a bar for a task. */
function Bar({ bar }: { readonly bar: GanttBar }) {
  const { className: shape, dash } = barShape(bar);
  if (bar.nature === "milestone") {
    return (
      <svg x={percent(bar.to)} y="50%" overflow="visible" aria-hidden="true">
        <polygon
          points="0,-6 6,0 0,6 -6,0"
          className={shape}
          strokeWidth={1.5}
          strokeDasharray={dash}
        />
      </svg>
    );
  }
  const x = percent(bar.from);
  const width = percent(Math.max(bar.to - bar.from, 0));
  if (bar.nature === "summary") {
    return (
      <g className={bracketClass(bar)}>
        <rect x={x} y="30%" width={width} height="20%" />
        <rect x={x} y="30%" width={3} height="45%" />
        <svg x={percent(bar.to)} y="30%" overflow="visible" aria-hidden="true">
          <rect x={-3} width={3} height="45%" />
        </svg>
      </g>
    );
  }
  return (
    <rect
      x={x}
      y="25%"
      width={width}
      height="50%"
      rx={2}
      className={shape}
      strokeWidth={1.5}
      strokeDasharray={dash}
    />
  );
}

/**
 * The name of a bar: its dates, as the API gives them, whether it is on the critical path, and the
 * links in conflict it bears, named (WF-PLA-0020).
 */
export function barName(
  task: NonNullable<GanttRow["task"]>,
  locale: Locale,
  name: (start: string, finish: string) => string,
  conflicts: string,
  branch: string,
): string {
  const date = (instant: { readonly date: string } | null | undefined) =>
    instant === null || instant === undefined
      ? ""
      : formatPlanningDate(instant.date, locale, "short");
  return `${name(date(task.start), date(task.finish))}${branch}${conflicts}`;
}

/** The bar of a task, drawn, with what its branch says of it where it marks it (US-4930). */
export function BarOf({
  bar,
  name,
}: {
  readonly bar: GanttBar;
  readonly name: string | undefined;
}) {
  return bar.difference === undefined ? (
    <Bar bar={bar} />
  ) : (
    <BranchBar bar={{ ...bar, difference: bar.difference }} name={name ?? ""}>
      <Bar bar={bar} />
    </BranchBar>
  );
}
