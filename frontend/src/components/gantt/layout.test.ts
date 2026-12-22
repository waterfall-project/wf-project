// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { NodeList } from "@/components/grid/nodes";
import { example } from "@/test/fixtures";

import { finishTime, ganttLayout, type GanttRow, startTime } from "./layout";
import { fittedLevel, levelsWith } from "./scale";

// The studies of the witness, without their lines: the summary from 2 March to 24 April 2026, the
// detailed studies, the desks in manual mode, the review after the studies, the reception at its
// end — a milestone, also linked from start to start to the desks —, and the design file.
const planning = example("nodes_planning") as NodeList;
const [studies, detailed, desks, review, reception, dossier] = planning.items;

/** The midnight that starts a day, in UTC. */
function day(date: string): number {
  return Date.parse(`${date}T00:00:00Z`);
}

describe("the layout of the Gantt", () => {
  it("places a task from the start of its first day to the end of its last, as the API dates it", () => {
    expect(startTime({ date: "2026-03-02", hours: "0" })).toBe(day("2026-03-02"));
    expect(finishTime({ date: "2026-04-10", hours: "8" })).toBe(day("2026-04-11"));
    // A finish at hour 0 is the very start of its day.
    expect(finishTime({ date: "2026-04-10", hours: "0.00" })).toBe(day("2026-04-10"));
  });

  it("runs its axis over the months of the dates, the first of each month a tick", () => {
    const layout = ganttLayout(planning.items);
    expect(layout.ticks.map((tick) => new Date(tick).toISOString().slice(0, 10))).toEqual([
      "2026-03-01",
      "2026-04-01",
      "2026-05-01",
    ]);
    expect(layout.at(day("2026-03-01"))).toBe(0);
    expect(layout.at(day("2026-05-01"))).toBe(1);
  });

  it("places the planning start date on the axis, which extends to it, none without one [US-4280]", () => {
    const layout = ganttLayout(planning.items, "2026-03-02");
    expect(layout.start).toBe(layout.at(day("2026-03-02")));
    expect(layout.start).toBeGreaterThan(0);
    // The first of May, at the end of the tasks, opens a month: the axis runs to the first of June.
    expect(ganttLayout(planning.items, "2026-05-01").ticks.at(-1)).toBe(day("2026-06-01"));
    expect(ganttLayout(planning.items).start).toBeUndefined();
    // A start date outside the dates of the tasks extends the axis to itself: the mark is drawn.
    const later = ganttLayout(planning.items, "2026-06-15");
    expect(later.start).toBe(later.at(day("2026-06-15")));
    expect(later.start).toBeLessThan(1);
    expect(later.ticks.at(-1)).toBe(day("2026-07-01"));
    const earlier = ganttLayout(planning.items, "2026-02-27");
    expect(earlier.start).toBe(earlier.at(day("2026-02-27")));
    expect(earlier.start).toBeGreaterThan(0);
    expect(earlier.ticks[0]).toBe(day("2026-02-01"));
    // Without a date in the rows there is no axis, and so no mark.
    expect(ganttLayout([], "2026-03-02").start).toBeUndefined();
  });

  // aucune exigence : propre à l'US (US-4280, #6072, le choix gardé : l'axe s'étend sans borne).
  it("lets a far start date stretch the axis and coarsen the fitted level of the zoom, as chosen [US-4280]", () => {
    // A column of 1 000 points, the levels of a Gantt that knows no hours of a day.
    const fitted = (start?: string) => {
      const { ticks } = ganttLayout(planning.items, start);
      return fittedLevel((ticks.at(-1) ?? 0) - (ticks[0] ?? 0), 1000, levelsWith(undefined));
    };
    // The tasks alone, or with a start date among them: the months over the weeks.
    expect(fitted()).toBe(2);
    expect(fitted("2026-03-02")).toBe(2);
    // A start date mistyped in 2020 is kept: the axis runs back to it, and the fitted level falls
    // to the quarters over the years, where the bars are narrow.
    const far = ganttLayout(planning.items, "2020-01-06");
    expect(far.ticks[0]).toBe(day("2020-01-01"));
    expect(fitted("2020-01-06")).toBe(0);
    expect(far.at(day("2026-04-24")) - far.at(day("2026-03-02"))).toBeLessThan(0.03);
  });

  it("draws a bar for a task, a bracket for a summary, a diamond at its finish for a milestone, the critical path apart", () => {
    const layout = ganttLayout(planning.items);
    const at = (date: string) => layout.at(day(date));
    expect(studies && layout.bar(studies)).toEqual({
      from: at("2026-03-02"),
      to: at("2026-04-25"),
      nature: "summary",
      critical: true,
    });
    expect(detailed && layout.bar(detailed)).toEqual({
      from: at("2026-03-02"),
      to: at("2026-04-11"),
      nature: "task",
      critical: true,
    });
    expect(reception && layout.bar(reception)).toEqual({
      from: at("2026-04-25"),
      to: at("2026-04-25"),
      nature: "milestone",
      critical: true,
    });
    // The desks, in manual mode, are on no critical path; the dossier has its float.
    expect([desks, dossier].map((task) => task && layout.bar(task)?.critical)).toEqual([
      false,
      false,
    ]);
  });

  it("joins each task to its predecessors: from the finish or the start the link names, to the start or the finish", () => {
    const layout = ganttLayout(planning.items);
    const at = (date: string) => layout.at(day(date));
    // The review follows the detailed studies, finish to start: the link leaves the studies at
    // their finish, passes by the desks, and reaches the review at its start.
    const link = { out: at("2026-04-11"), in: at("2026-04-13"), down: true };
    expect(layout.links(detailed?.node_id ?? "")).toContainEqual({ ...link, part: "leaves" });
    expect(layout.links(desks?.node_id ?? "")).toContainEqual({ ...link, part: "passes" });
    expect(layout.links(review?.node_id ?? "")).toContainEqual({
      ...link,
      part: "arrives",
      name: { predecessor: 2, type: "finish_to_start", successor: 5 },
    });
    // The reception follows the desks from start to start, two rows up: it is reached where it
    // stands, a milestone, at its finish.
    expect(layout.links(reception?.node_id ?? "")).toContainEqual(
      expect.objectContaining({
        out: at("2026-03-02"),
        in: at("2026-04-25"),
        down: true,
        part: "arrives",
      }),
    );
    // The summary, above every link, draws none.
    expect(layout.links(studies?.node_id ?? "")).toEqual([]);
  });

  it("draws no link to a predecessor the answer does not hold, and nothing for a task without dates", () => {
    const retained = planning.items.filter((node) => node.node_id !== detailed?.node_id);
    const layout = ganttLayout(retained);
    // The review, whose one predecessor is gone, is reached by no link; the links of the
    // reception, below it, still pass it by and leave it, in the order of the plan.
    expect(layout.links(review?.node_id ?? "").map((link) => link.part)).toEqual([
      "passes",
      "leaves",
    ]);
    const undated = { node_id: "undated", task: { is_summary: false, is_milestone: false } };
    expect(layout.bar(undated)).toBeUndefined();
    expect(layout.links("unknown")).toEqual([]);
    expect(ganttLayout([undated]).ticks).toEqual([]);
  });

  describe("at the hour", () => {
    // The contract example, its two tasks linked from finish to start brought to one day of 8
    // hours, Monday 13 April: A (the detailed studies) works the first four, B (the review) the
    // last four.
    const same = (task: typeof detailed, from: string, to: string) =>
      task?.task === undefined || task.task === null
        ? undefined
        : {
            ...task,
            task: {
              ...task.task,
              start: { date: "2026-04-13", hours: from },
              finish: { date: "2026-04-13", hours: to },
            },
          };
    const a = same(detailed, "0", "4");
    const b = same(review, "4", "8");

    it("places a task at its day plus its hours over those of the day on its calendar [WF-PLA-0090-A]", () => {
      expect(a?.task.calendar_hours.monday).toBe("8");
      const calendar = a?.task.calendar_hours;
      expect(startTime({ date: "2026-04-13", hours: "4" }, calendar)).toBe(
        day("2026-04-13") + 43_200_000,
      );
      expect(finishTime({ date: "2026-04-13", hours: "8" }, calendar)).toBe(day("2026-04-14"));
      expect(finishTime({ date: "2026-04-13", hours: "0" }, calendar)).toBe(day("2026-04-13"));
      // Without a calendar, or on a day without hours, the placement stays at the day.
      expect(finishTime({ date: "2026-04-13", hours: "4" })).toBe(day("2026-04-14"));
      expect(startTime({ date: "2026-04-13", hours: "4" })).toBe(day("2026-04-13"));
      const sunday = { date: "2026-04-12", hours: "4" };
      expect(finishTime(sunday, calendar)).toBe(day("2026-04-13"));
    });

    it("bounds the share of the day to 0 and 1, and reads a decimal of hours exactly [WF-PLA-0090-A]", () => {
      const calendar = a?.task.calendar_hours;
      // More hours than the day has: the end of the day. Negative hours: its start.
      expect(finishTime({ date: "2026-04-13", hours: "10" }, calendar)).toBe(day("2026-04-14"));
      expect(startTime({ date: "2026-04-13", hours: "10" }, calendar)).toBe(day("2026-04-14"));
      expect(finishTime({ date: "2026-04-13", hours: "-2" }, calendar)).toBe(day("2026-04-13"));
      expect(startTime({ date: "2026-04-13", hours: "-2" }, calendar)).toBe(day("2026-04-13"));
      // 2.5 hours of 8 take 0.3125 of the day.
      expect(startTime({ date: "2026-04-13", hours: "2.5" }, calendar)).toBe(
        day("2026-04-13") + 0.3125 * 86_400_000,
      );
    });

    it("puts the bar of A on the first half of the day, that of B on the second, the link reaching to the right [WF-PLA-0090-A]", () => {
      const rows = [a, b].filter((row) => row !== undefined);
      const layout = ganttLayout(rows);
      const noon = (date: string) => layout.at(day(date) + 43_200_000);
      const [barA, barB] = rows.map((row) => layout.bar(row));
      expect(barA?.from).toBe(layout.at(day("2026-04-13")));
      expect(barA?.to).toBe(noon("2026-04-13"));
      expect(barB?.from).toBe(noon("2026-04-13"));
      expect(barB?.to).toBe(layout.at(day("2026-04-14")));
      const link = layout.links(b?.node_id ?? "").find(({ part }) => part === "arrives");
      expect(link?.out).toBe(noon("2026-04-13"));
      expect(link?.in).toBe(noon("2026-04-13"));
      expect((link?.in ?? 0) >= (link?.out ?? 1)).toBe(true);
    });
  });

  describe("the links across a run of rows folded away", () => {
    it("gives the stretch of each link with an end before the run and one after it, and none for the others [WF-PLA-0090-A]", () => {
      const row = (id: string, from: string, predecessor?: string): GanttRow => ({
        node_id: id,
        predecessors:
          predecessor === undefined
            ? []
            : [
                {
                  predecessor_node_id: predecessor,
                  predecessor_row_number: 1,
                  link_type: "finish_to_start",
                  lag: { value: "0", unit: "d" },
                },
              ],
        task: {
          start: { date: from, hours: "0" },
          finish: { date: from, hours: "8" },
          is_summary: false,
          is_milestone: false,
        },
      });
      const rows = [
        row("a", "2026-04-13"),
        row("b", "2026-04-14"),
        row("c", "2026-04-15"),
        row("d", "2026-04-16", "a"),
        row("e", "2026-04-17", "d"),
      ];
      const layout = ganttLayout(rows);
      // Index 0 is before « a »: no link has an end before it.
      // Indexes 1, 2 and 3 are before « b », « c » and « d »: « a » to « d » passes there.
      // Index 4 is before « e »: « d » to « e » passes there, « a » to « d » having ended.
      // Index 5 is after « e »: no link has an end after it.
      expect(layout.crossing(1).map(({ part, down }) => [part, down])).toEqual([["passes", true]]);
      expect(layout.crossing(3)).toHaveLength(1);
      expect(layout.crossing(4)).toHaveLength(1);
      expect(layout.crossing(0)).toEqual([]);
      expect(layout.crossing(5)).toEqual([]);
    });

    it("gives a stretch going up for a link whose predecessor is under its successor [WF-PLA-0090-A]", () => {
      const task = (from: string) => ({
        start: { date: from, hours: "0" },
        finish: { date: from, hours: "8" },
        is_summary: false,
        is_milestone: false,
      });
      const rows: GanttRow[] = [
        {
          node_id: "s",
          predecessors: [
            {
              predecessor_node_id: "p",
              predecessor_row_number: 3,
              link_type: "finish_to_start",
              lag: { value: "0", unit: "d" },
            },
          ],
          task: task("2026-04-16"),
        },
        { node_id: "m", predecessors: [], task: task("2026-04-14") },
        { node_id: "p", predecessors: [], task: task("2026-04-13") },
      ];
      const layout = ganttLayout(rows);
      expect(layout.crossing(1).map(({ part, down }) => [part, down])).toEqual([["passes", false]]);
      expect(layout.crossing(2).map(({ part, down }) => [part, down])).toEqual([["passes", false]]);
    });
  });

  describe("on a branch", () => {
    const task = (from: string, to: string) => ({
      start: { date: from, hours: "0" },
      finish: { date: to, hours: "8" },
      is_summary: false,
      is_milestone: false,
    });
    // A task moved from 6-10 April to 13-17 April, one added, one removed, one whose cost alone
    // changes, one whose duration alone changes.
    const rows: GanttRow[] = [
      {
        node_id: "moved",
        task: task("2026-04-13", "2026-04-17"),
        base: { task: { start: { date: "2026-04-06", hours: "0" } } },
      },
      { node_id: "added", task: task("2026-04-13", "2026-04-14"), base: null },
      { node_id: "removed", task: task("2026-04-06", "2026-04-08") },
      { node_id: "cost", task: task("2026-04-06", "2026-04-08"), base: { task: {} } },
      {
        node_id: "longer",
        task: task("2026-04-06", "2026-04-10"),
        base: { task: { duration: { value: "3", unit: "d" } } },
      },
    ];
    const marks: Record<string, string | undefined> = {
      moved: "modified",
      added: "added",
      removed: "removed",
      cost: "unchanged",
      longer: "modified",
    };
    const layout = ganttLayout(rows, undefined, (row) => marks[row.node_id]);
    const rowOf = (id: string): GanttRow =>
      rows.find((row) => row.node_id === id) ?? { node_id: id };
    const bar = (id: string) => layout.bar(rowOf(id));

    // US-4930 : propre à l'US, la barre d'une tâche ajoutée, modifiée ou retirée porte sa
    // différence.
    it("gives the bar of a task added, modified or removed its difference, none to the others", () => {
      expect(["moved", "added", "removed", "cost"].map((id) => bar(id)?.difference)).toEqual([
        "modified",
        "added",
        "removed",
        undefined,
      ]);
      expect(layout.differences).toEqual(["added", "modified", "removed"]);
      expect(ganttLayout(rows).differences).toEqual([]);
      expect(ganttLayout(rows).bar(rowOf("moved"))?.difference).toBeUndefined();
    });

    // US-4930 : une tâche dont seul le coût change n'est pas marquée.
    it("does not mark a task the grid leaves unmarked, whatever its base holds", () => {
      expect(bar("cost")?.difference).toBeUndefined();
      expect(bar("cost")?.base).toBeUndefined();
    });

    // US-4930 : propre à l'US (retenu le 2026-12-13), la barre de la base, fine, en regard.
    it("places the bar of the base of a task modified at the dates the base carries, the other date kept", () => {
      const moved = bar("moved");
      expect(moved?.base?.from).toBeCloseTo(layout.at(day("2026-04-06")));
      expect(moved?.base?.to).toBeCloseTo(moved?.to ?? Number.NaN);
      expect(moved?.base?.start).toBe("2026-04-06");
      expect(moved?.base?.finish).toBe("2026-04-17");
      expect(layout.based).toBe(true);
    });

    it("draws the bar of the base for a duration alone, at the dates of the task, none for a task added", () => {
      expect(bar("longer")?.base).toMatchObject({
        from: bar("longer")?.from,
        to: bar("longer")?.to,
      });
      expect(bar("added")?.base).toBeUndefined();
    });

    // US-4930 : une tâche retirée est dessinée à sa place, aux dates de sa base.
    it("draws a task removed at the dates of its base where it carries them, at its own otherwise", () => {
      expect(bar("removed")?.from).toBe(layout.at(day("2026-04-06")));
      const carried: GanttRow = {
        ...rowOf("removed"),
        node_id: "gone",
        base: { task: { start: { date: "2026-04-01", hours: "0" } } },
      };
      const gone = ganttLayout([carried], undefined, () => "removed").bar(carried);
      expect(gone?.from).toBe(0);
      expect(gone?.base).toBeUndefined();
    });

    // US-4930 : la barre de la base n'est pas tronquée, l'axe l'atteint.
    it("reaches the axis to the dates of the base of a task modified, so that its bar is not cut", () => {
      const early: GanttRow = {
        ...rowOf("moved"),
        node_id: "early",
        base: { task: { start: { date: "2026-02-02", hours: "0" } } },
      };
      const alone = ganttLayout([early, rowOf("added")], undefined, (row) =>
        row.node_id === "early" ? "modified" : "added",
      );
      expect(alone.ticks[0]).toBe(day("2026-02-01"));
      expect(alone.bar(early)?.base?.from).toBeGreaterThan(0);
      expect(alone.bar(early)?.base?.from).toBeCloseTo(alone.at(day("2026-02-02")));
      expect(alone.bar(early)?.base?.to).toBeLessThanOrEqual(1);
      // Without a branch, the axis is that of the dates of the rows.
      expect(ganttLayout([early]).ticks[0]).toBe(day("2026-04-01"));
    });

    it("reaches the axis to the base of a task removed, drawn within it", () => {
      const gone: GanttRow = {
        ...rowOf("removed"),
        node_id: "gone",
        base: { task: { start: { date: "2026-01-05", hours: "0" } } },
      };
      const layout = ganttLayout([gone, rowOf("moved")], undefined, (row) =>
        row.node_id === "gone" ? "removed" : undefined,
      );
      expect(layout.bar(gone)?.from).toBeGreaterThanOrEqual(0);
      expect(layout.bar(gone)?.to).toBeLessThanOrEqual(1);
      expect(layout.ticks[0]).toBe(day("2026-01-01"));
    });
  });
});
