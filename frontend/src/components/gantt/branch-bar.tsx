// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the Gantt of a branch — an amendment, the own estimate of a risk — adds to the bar of a task
 * (US-4930, WF-REV-0110, WF-IHM-0070, WF-IHM-0100): the tint and the sign of its row in the grid of
 * the planning, `+`, `-` and `M`, the stroke of the bar in the colour of the mark and the character
 * beside it, so that a copy in grey levels, or a reader who does not see the colours, tells a task
 * added, modified and removed apart; a task removed drawn dashed and hollow at the place its base
 * gave it; the bar of its base, thin, under that of a task modified, as a reference, its tooltip
 * saying the two dates; and the legend that names them.
 *
 * Nothing is compared here: the layout (`ganttLayout`) places what the server says the base held
 * (`Node.base`), and the grid says which rows it marks (WF-ARC-0020).
 */
"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { markCharacter } from "@/components/grid/diff-mark";
import { formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import type { GanttBar, GanttBaseBar, GanttDifference } from "./layout";
import { percent } from "./scale";

/** The classes of the tokens of the charter that colour what a difference draws. */
const TONES: Readonly<Record<GanttDifference, { stroke: string; fill: string; text: string }>> = {
  added: {
    stroke: "stroke-diff-added-mark",
    fill: "fill-diff-added-mark",
    text: "text-diff-added-mark",
  },
  removed: {
    stroke: "stroke-diff-removed-mark",
    fill: "fill-diff-removed-mark",
    text: "text-diff-removed-mark",
  },
  modified: {
    stroke: "stroke-diff-modified-mark",
    fill: "fill-diff-modified-mark",
    text: "text-diff-modified-mark",
  },
};

/** How a bar is filled and stroked: the critical path, or the difference its branch marks. */
export interface BarShape {
  readonly className: string;
  /** The dashes of the outline of a task removed; none, a solid outline. */
  readonly dash: string | undefined;
}

/**
 * The classes of the bar of a task and of its bracket: the stroke takes the colour of the mark of
 * its difference; a task removed is hollow and dashed, which tells it from a living task without
 * colour.
 */
export function barShape(bar: GanttBar): BarShape {
  const { difference } = bar;
  if (difference === undefined) {
    return {
      className: bar.critical
        ? "fill-destructive stroke-destructive"
        : "fill-background stroke-primary",
      dash: undefined,
    };
  }
  const tone = TONES[difference];
  if (difference === "removed") {
    return { className: `fill-transparent ${tone.stroke}`, dash: "4 2" };
  }
  return {
    className: `${bar.critical ? "fill-destructive" : "fill-background"} ${tone.stroke}`,
    dash: undefined,
  };
}

/** The class that fills the bracket of a summary: the colour of its mark, faded for a removal. */
export function bracketClass(bar: GanttBar): string {
  if (bar.difference === undefined) {
    return "fill-foreground";
  }
  return `${TONES[bar.difference].fill}${bar.difference === "removed" ? " opacity-60" : ""}`;
}

/** The translator of the Gantt. */
type Translate = ReturnType<typeof useTranslations<"gantt">>;

/**
 * What the name of a bar says of its branch: its difference, and the dates of its base where the
 * bar of the base is drawn, so that a reader of the screen has what the sighted one sees.
 */
export function branchName(bar: GanttBar, t: Translate, locale: Locale): string {
  if (bar.difference === undefined) {
    return "";
  }
  const date = (day: string | undefined) =>
    day === undefined ? "" : formatPlanningDate(day, locale, "short");
  const base =
    bar.base === undefined
      ? ""
      : t("baseDates", {
          nature: bar.nature,
          start: date(bar.base.start),
          finish: date(bar.base.finish),
        });
  return `${t("difference", { difference: bar.difference })}${base}`;
}

/** The bar of the base of a task modified: thin, under its own; a small diamond for a milestone. */
function BaseBar({ bar, base }: { readonly bar: GanttBar; readonly base: GanttBaseBar }) {
  if (bar.nature === "milestone") {
    return (
      <svg x={percent(base.to)} y="50%" overflow="visible" aria-hidden="true">
        <polygon
          points="0,-4 4,0 0,4 -4,0"
          className="fill-transparent stroke-muted-foreground"
          strokeWidth={1}
          strokeDasharray="2 1"
        />
      </svg>
    );
  }
  return (
    <rect
      data-base=""
      x={percent(base.from)}
      y="82%"
      width={percent(Math.max(base.to - base.from, 0))}
      height={3}
      className="fill-muted-foreground"
      aria-hidden="true"
    />
  );
}

/**
 * The sign of a bar, `+`, `-` or `M`, on the side of the bar that has the more room — the end of
 * the axis would cut it off.
 */
function Sign({
  bar,
  difference,
}: {
  readonly bar: GanttBar;
  readonly difference: GanttDifference;
}) {
  const before = bar.from > 1 - bar.to;
  const reach = bar.nature === "milestone" ? 9 : 5;
  return (
    <svg x={percent(before ? bar.from : bar.to)} y="50%" overflow="visible" aria-hidden="true">
      <text
        dx={before ? -reach : reach}
        dominantBaseline="central"
        textAnchor={before ? "end" : "start"}
        className={`${TONES[difference].fill} text-xs font-bold select-none`}
        stroke="none"
      >
        {markCharacter(difference)}
      </text>
    </svg>
  );
}

/**
 * The bar of a task its branch adds, modifies or removes, with its sign and the bar of its base: a
 * group that takes the pointer, which is the one drawing of the Gantt that does, so that its
 * tooltip says the dates (`name`). The bar itself is the child.
 */
export function BranchBar({
  bar,
  name,
  children,
}: {
  readonly bar: GanttBar & { readonly difference: GanttDifference };
  readonly name: string;
  readonly children: ReactNode;
}) {
  return (
    <g data-difference={bar.difference} className="pointer-events-auto">
      <title>{name}</title>
      {bar.base === undefined ? null : <BaseBar bar={bar} base={bar.base} />}
      {children}
      <Sign bar={bar} difference={bar.difference} />
    </g>
  );
}

/** The sample of a difference in the legend: its character, in the colour of its mark. */
function Sample({ difference }: { readonly difference: GanttDifference }) {
  const t = useTranslations("enums.NodeDifference");
  return (
    <span className="flex items-center gap-1">
      <span aria-hidden="true" className={`font-bold ${TONES[difference].text}`}>
        {markCharacter(difference)}
      </span>
      <span>{t(difference)}</span>
    </span>
  );
}

/** What the legend of a branch names: the differences it draws, and the bar of the base. */
export function BranchLegend({
  differences,
  based,
}: {
  readonly differences: readonly GanttDifference[];
  readonly based: boolean;
}) {
  const t = useTranslations("gantt");
  return (
    <>
      {differences.map((difference) => (
        <Sample key={difference} difference={difference} />
      ))}
      {based ? (
        <span className="flex items-center gap-1">
          <svg aria-hidden="true" width={20} height={12} className="shrink-0">
            <rect y={4} width={20} height={3} className="fill-muted-foreground" />
          </svg>
          <span>{t("legendBase")}</span>
        </span>
      ) : null}
    </>
  );
}
