// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The course of the amendments through the history of the revisions (US-4250), as the graph of the
 * history draws it and its column « Avenants » says it: the lane each amendment runs in, and what
 * becomes of it in each revision. The service gives, for each revision, the differentials it
 * carries, and, on the revision one was abandoned from, its last mention (`differentials`, read
 * revision by revision, #6025); the lanes are the front's (EP-42, « Décisions »), computed from the
 * rows in the order the server gives them, the most recent first.
 */
import type { components } from "@/api/generated/schema";

type Differential = components["schemas"]["RevisionDifferential"];

/** The lanes the graph draws, beside the trunk; the amendments beyond are counted, not drawn. */
export const MAX_LANES = 4;

/** A revision of the history, as far as the course of its amendments goes. */
export interface CourseRow {
  readonly revision_id: string;
  readonly differentials: readonly Differential[];
}

/** What a lane draws in a row. */
export interface LaneMark {
  /** The lane, from 0, the nearest to the trunk. */
  readonly lane: number;
  /** The amendment runs on to the row above, a more recent revision. */
  readonly above: boolean;
  /** The amendment comes from the row below, an older revision. */
  readonly below: boolean;
  /** The amendment leaves the trunk here: the revision it was created in. */
  readonly born: boolean;
  /** Where its course ends here: merged into the trunk, or abandoned; none, it goes on. */
  readonly end: "merged" | "abandoned" | undefined;
  /** The revision carries it, unmerged: a point on the lane. */
  readonly carried: boolean;
}

/** What the graph draws in a row: its lanes, and the amendments it mentions that are not drawn. */
export interface GraphRow {
  readonly lanes: readonly LaneMark[];
  readonly hidden: number;
}

/** The graph of the history: a row for each revision, and the number of lanes drawn. */
export interface Graph {
  readonly rows: readonly GraphRow[];
  readonly width: number;
}

/** An amendment across the rows: the rows it spans, and its mention in each. */
interface Course {
  /** The newest row that mentions it. */
  top: number;
  /** The row it was created in when the history holds it, else the oldest that mentions it. */
  bottom: number;
  /** Whether the bottom row is the one it was created in. */
  bornHere: boolean;
  readonly mentions: Map<number, Differential>;
}

/** The course of each amendment, by its lineage, in the order of their creation. */
function courses(rows: readonly CourseRow[]): Course[] {
  const index = new Map(rows.map((row, at) => [row.revision_id, at]));
  const found = new Map<string, Course>();
  rows.forEach((row, at) => {
    for (const mention of row.differentials) {
      const created = index.get(mention.created_revision_id);
      const course = found.get(mention.lineage_id) ?? {
        top: at,
        bottom: created ?? at,
        bornHere: created !== undefined,
        mentions: new Map<number, Differential>(),
      };
      course.top = Math.min(course.top, at);
      if (!course.bornHere) {
        course.bottom = Math.max(course.bottom, at);
      }
      course.mentions.set(at, mention);
      found.set(mention.lineage_id, course);
    }
  });
  // The oldest creation first; those of the same revision in the order the server gives them, by
  // label — the order of the map, which the first mention of each fixed, is not theirs.
  const order = (course: Course) =>
    rows[course.bottom]?.differentials.findIndex(
      (mention) => mention === course.mentions.get(course.bottom),
    ) ?? 0;
  return [...found.values()].sort((a, b) => b.bottom - a.bottom || order(a) - order(b));
}

/**
 * The lanes of the history: each amendment, in the order of its creation, takes the first lane no
 * other occupies from the revision of its birth to that of its end, four at most; one that finds
 * none is not drawn, and counted in each row that mentions it.
 */
export function revisionLanes(rows: readonly CourseRow[]): Graph {
  // The newest row each lane is held up to; a lane is free below it.
  const held: number[] = [];
  const drawn: { course: Course; lane: number }[] = [];
  // In a row, the lanes from the trunk outward.
  const byLane = (a: LaneMark, b: LaneMark) => a.lane - b.lane;
  const hidden: Course[] = [];
  for (const course of courses(rows)) {
    let lane = held.findIndex((top) => top > course.bottom);
    if (lane === -1 && held.length < MAX_LANES) {
      lane = held.length;
    }
    if (lane === -1) {
      hidden.push(course);
      continue;
    }
    held[lane] = course.top;
    drawn.push({ course, lane });
  }
  return {
    rows: rows.map((_, at) => ({
      lanes: drawn
        .flatMap(({ course, lane }) => {
          const mark = laneMark(course, lane, at);
          return mark === undefined ? [] : [mark];
        })
        .sort(byLane),
      hidden: hidden.filter((course) => course.mentions.has(at)).length,
    })),
    width: held.length,
  };
}

/** What a lane draws in a row, or `undefined` outside the course of its amendment. */
function laneMark(course: Course, lane: number, at: number): LaneMark | undefined {
  if (at < course.top || at > course.bottom) {
    return undefined;
  }
  const outcome = course.mentions.get(at)?.outcome;
  return {
    lane,
    above: at > course.top,
    below: at < course.bottom,
    born: at === course.bottom && course.bornHere,
    end:
      at === course.top && (outcome === "merged" || outcome === "abandoned") ? outcome : undefined,
    carried: outcome === "carried",
  };
}

/** What becomes of an amendment in a revision, as the column « Avenants » says it. */
export type AmendmentState = "created" | "carried" | "merged" | "createdMerged" | "abandoned";

/** How an amendment figures in a revision: its state, and the revisions of its course. */
export interface AmendmentWords {
  readonly lineage: string;
  readonly label: string;
  readonly state: AmendmentState;
  /** The revision it was created in. */
  readonly created: string;
  /**
   * How its course ended, where, when it has ended; read on the revision it ended in. `unseen`:
   * it ended in a revision the history, bounded, does not show, so how is not known.
   */
  readonly end: "merged" | "abandoned" | "unseen" | undefined;
  readonly ended: string | null;
}

/**
 * The amendments of a revision, in the order the server gives them, each with what becomes of it
 * there and how its course ends — read on the mention of the revision it ended in, the one that
 * says it merged or abandoned.
 */
export function amendmentWords(
  row: CourseRow,
  rows: readonly CourseRow[],
): readonly AmendmentWords[] {
  return row.differentials.map((mention) => {
    const here = mention.created_revision_id === row.revision_id;
    const state: AmendmentState =
      mention.outcome === "carried"
        ? here
          ? "created"
          : "carried"
        : mention.outcome === "merged" && here
          ? "createdMerged"
          : mention.outcome;
    const endRow = rows.find((one) => one.revision_id === mention.ended_revision_id);
    const last = endRow?.differentials.find(
      (one) => one.lineage_id === mention.lineage_id,
    )?.outcome;
    const end =
      last === "merged" || last === "abandoned"
        ? last
        : mention.ended_revision_id !== null && endRow === undefined
          ? "unseen"
          : undefined;
    return {
      lineage: mention.lineage_id,
      label: mention.label,
      state,
      created: mention.created_revision_id,
      end,
      ended: mention.ended_revision_id,
    };
  });
}
