// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import { alike, answersOf, reread, shownRow, take } from "./answers";
import { ESTIMATE_FIELDS } from "./estimate";
import {
  type AnyNodeFields,
  type NodeList,
  type NodesWritten,
  nodeFresher,
  nodeKey,
  nodesWritten,
  projectNodes,
} from "./nodes";
import { PLANNING_FIELDS, type PlanningNode } from "./planning";

// A duration lengthened in the planning of the witness (`task_lengthened`), the core incrusted at
// the head of the structure of a thousand tasks (#376): the task written, its two summaries
// recalculated, and the tasks of its chain rescheduled — those before it given less float, their
// dates as they were; its successor, and those after it in the chain, moved into 2027. The nodes
// and their figures are read from the examples, never written here (#400).
const volume = example("volume/nodes_thousand") as NodeList;
const lengthened = example("volume/task_lengthened") as NodesWritten;
const MOUNTING = lengthened.nodes[0]?.node_id ?? "";
const [shrunk] = lengthened.rescheduled;
const DESIGN_FILE = shrunk?.node_id ?? "";
const FLOAT = shrunk?.total_float;

/** The fields of a grid that reads the amounts a write may move in time. */
const AMOUNTS = {
  node: [],
  task: ["budgeted_amount", "reestimated_amount"],
  line: ["budgeted_amount", "reestimated_amount"],
} as const satisfies AnyNodeFields;

/** The rows of the witness planning, as the grid of the planning reads them. */
const rows = projectNodes(volume, PLANNING_FIELDS).items;

/** A row of the witness planning, by its node. */
function row(id: string): PlanningNode {
  const found = rows.find((node) => node.node_id === id);
  if (found === undefined) {
    throw new Error(`no node ${id} in the planning of the witness`);
  }
  return found;
}

describe("what a write answers, as a grid reads it", () => {
  it("gives the nodes written and their ancestors whole, and the tasks rescheduled by their schedule alone", () => {
    const written = nodesWritten(lengthened, PLANNING_FIELDS, true);
    expect(written.rows.map(nodeKey)).toEqual([MOUNTING]);
    expect(written.changed.map(nodeKey)).toEqual(lengthened.ancestors.map(nodeKey));
    expect(written.changed).toHaveLength(2);
    expect(written.parts.map((part) => part.key)).toEqual(
      lengthened.rescheduled.map((each) => each.node_id),
    );
    expect(written.totals).toEqual(lengthened.totals);
    expect(written.order).toBe(lengthened.structure_lock_version);

    // The schedule laid over the row shown, the rest of it as it was: less float, no date moved.
    const [file] = written.parts;
    const later = file?.change(row(DESIGN_FILE));
    expect(later?.task).toEqual({ ...row(DESIGN_FILE).task, total_float: FLOAT });
    expect(later?.lock_version).toBe(row(DESIGN_FILE).lock_version);
  });

  // [US-3920] (#4434, FGR-06): a write that lengthens a task past the date a manual successor keeps
  // answers the predecessor in `rescheduled` with the link it can no longer satisfy; the flag of
  // the cell of the predecessors and that of the Gantt follow it without a reload. This proves the
  // field reaches the row the grid shows; that the flags are drawn from the row's `link_conflicts`
  // is the part of « names the link in conflict on the manual task and on its predecessor »
  // (`planning.dom.test.tsx`) and « names the link in conflict in the bar of the manual task and in
  // that of its predecessor » (`gantt/gantt.dom.test.tsx`). The row the schedule is laid over is a
  // task of the witness: the example answers the schedule, not a read.
  it("lays the conflicting links a write answered over the task it rescheduled, and keeps them from a grid that reads none [US-3920]", () => {
    const conflicting = example("task_dates_conflicting") as NodesWritten;
    const answered = conflicting.rescheduled.find((each) => each.link_conflicts.length > 0);
    expect(answered?.link_conflicts).toHaveLength(1);

    const part = nodesWritten(conflicting, PLANNING_FIELDS, true).parts.find(
      (each) => each.key === answered?.node_id,
    );
    const laid = part?.change(row(DESIGN_FILE));
    expect(laid?.task?.link_conflicts).toEqual(answered?.link_conflicts);
    expect(laid?.task?.is_critical).toBe(true);

    // A grid that reads no link, no date either: nothing of the schedule is laid.
    const estimate = nodesWritten(conflicting, ESTIMATE_FIELDS, false);
    expect(estimate.parts).toEqual([]);
  });

  // [US-3920] (#4434, FGR-06): the conflict is lifted as it is laid. A write that answers the
  // predecessor with no link in conflict any more takes the conflict off the row that carried it:
  // the flags follow it without a reload, as they followed its raising. This test covers the state
  // of the row; the marks (cell of the predecessors, Gantt) follow that state, as the DOM tests of
  // the conflict raised prove.
  it("takes the conflicting links off the task a write rescheduled once none is left in conflict [US-3920]", () => {
    const conflicting = example("task_dates_conflicting") as NodesWritten;
    const answered = conflicting.rescheduled.find((each) => each.link_conflicts.length > 0);
    expect(answered?.link_conflicts).toHaveLength(1);
    // The row that carries the conflict is the one the answer of the conflict laid, not a cast.
    const raised = nodesWritten(conflicting, PLANNING_FIELDS, true).parts.find(
      (each) => each.key === answered?.node_id,
    );
    const withConflict = raised?.change(row(DESIGN_FILE));
    expect(withConflict?.task?.link_conflicts).toHaveLength(1);

    const resolved: NodesWritten = {
      ...conflicting,
      rescheduled: conflicting.rescheduled.map((each) =>
        each === answered ? { ...each, link_conflicts: [] } : each,
      ),
    };
    const part = nodesWritten(resolved, PLANNING_FIELDS, true).parts.find(
      (each) => each.key === answered?.node_id,
    );
    expect(withConflict && part?.change(withConflict).task?.link_conflicts).toEqual([]);
  });

  it("gives no schedule to a grid that reads no date, and no totals to a filtered one", () => {
    // Its schedule alone: the amounts moved in time are the next test's.
    const written = nodesWritten({ ...lengthened, reinflated: [] }, ESTIMATE_FIELDS, false);
    expect(written.parts).toEqual([]);
    expect(written.totals).toBeUndefined();
  });

  // The successor of the task lengthened, pushed into 2027: rescheduled, its lines corrected anew
  // on the year they are now consumed, and the task itself, which sums them.
  const SUCCESSOR = lengthened.reinflated[0]?.node_id ?? "";
  const amountOf = new Map(lengthened.reinflated.map((each) => [each.node_id, each]));

  it("lays the amounts the server answered over the lines and the task a write moved into the next year, the rest of each as it was", () => {
    const rows = projectNodes(volume, AMOUNTS).items;
    const written = nodesWritten(lengthened, AMOUNTS, true);
    // The grid of the estimate reads no date: the amounts alone, the successor and its lines.
    expect(written.parts.map((part) => part.key)).toEqual([...amountOf.keys()]);
    expect(written.parts[0]?.key).toBe(SUCCESSOR);
    for (const part of written.parts) {
      const before = rows.find((node) => node.node_id === part.key);
      if (before === undefined) {
        throw new Error(`no node ${part.key} in the volume`);
      }
      const { budgeted_amount, reestimated_amount } = amountOf.get(part.key) ?? {};
      expect(part.change(before)).toEqual(
        before.task === undefined || before.task === null
          ? {
              ...before,
              estimate_line: { ...before.estimate_line, budgeted_amount, reestimated_amount },
            }
          : { ...before, task: { ...before.task, budgeted_amount, reestimated_amount } },
      );
    }
  });

  it("gives no amounts to a grid that reads none", () => {
    const parts = nodesWritten(lengthened, PLANNING_FIELDS, true).parts;
    expect(parts.map((part) => part.key)).toEqual(
      lengthened.rescheduled.map((each) => each.node_id),
    );
  });

  // A grid that reads both the schedule of a task and its amount corrected for inflation.
  const BOTH = {
    node: [],
    task: ["start", "finish", "budgeted_amount"],
    line: ["budgeted_amount"],
  } as const satisfies AnyNodeFields;
  const bothRows = projectNodes(volume, BOTH).items;
  type BothRow = (typeof bothRows)[number];
  const moved = {
    start: lengthened.rescheduled.find((each) => each.node_id === SUCCESSOR)?.start,
    budgeted_amount: lengthened.reinflated[0]?.budgeted_amount,
  };

  it("lays both the schedule and the amount of a task one write answers in both lists", () => {
    const written = nodesWritten(lengthened, BOTH, true);
    // One part by row, the schedule and the amount composed.
    const keys = written.parts.map((part) => part.key);
    expect(new Set(keys).size).toBe(keys.length);
    const answers = answersOf<BothRow, unknown>(bothRows);
    take(answers, written, nodeKey);
    expect(shownRow(answers, nodeKey, SUCCESSOR)?.task).toMatchObject(moved);
  });

  it("lays both the schedule and the amount of a task two writes answer one after the other, whatever the order they come back in", () => {
    const dated = nodesWritten({ ...lengthened, reinflated: [] }, BOTH, true);
    const priced = nodesWritten({ ...lengthened, rescheduled: [] }, BOTH, true);
    for (const [first, second] of [
      [
        { ...dated, order: 2 },
        { ...priced, order: 3 },
      ],
      [
        { ...priced, order: 3 },
        { ...dated, order: 2 },
      ],
    ] as const) {
      const answers = answersOf<BothRow, unknown>(bothRows);
      take(answers, first, nodeKey);
      take(answers, second, nodeKey);
      expect(shownRow(answers, nodeKey, SUCCESSOR)?.task).toMatchObject(moved);
    }
  });
});

describe("the answers of a reading", () => {
  it("lay a schedule answered later over a row an earlier write answers whole after it, never keeping that row out", () => {
    const answers = answersOf<PlanningNode, unknown>(rows);
    // The schedule of the next write arrives first, alone.
    const later = nodesWritten(lengthened, PLANNING_FIELDS, true);
    take(answers, { ...later, rows: [], changed: [], order: 3 }, nodeKey);
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.task?.total_float).toEqual(FLOAT);
    // Then the earlier write answers the same task whole: its label and its version stand, the
    // later schedule laid over them.
    const before = row(DESIGN_FILE);
    const task = before.task;
    if (task === undefined || task === null) {
      throw new Error("a task of the chain lengthened is a task");
    }
    const renamed: PlanningNode = {
      ...before,
      lock_version: before.lock_version + 1,
      task: { ...task, label: "Dossier" },
    };
    take(
      answers,
      { rows: [renamed], changed: [], parts: [], totals: undefined, order: 2 },
      nodeKey,
    );
    const shown = shownRow(answers, nodeKey, DESIGN_FILE);
    expect(shown?.task?.label).toBe("Dossier");
    expect(shown?.lock_version).toBe(before.lock_version + 1);
    expect(shown?.task?.total_float).toEqual(FLOAT);
  });

  it("lay two parts of the calendar of one task answered in the wrong order so that the later wins, and let go of those a later row whole covers", () => {
    const answers = answersOf<PlanningNode, unknown>(rows);
    // A task given its float by the write of order 3, another by that of order 2; the later
    // answers first.
    const schedule = lengthened.rescheduled.find((each) => each.node_id === DESIGN_FILE);
    if (schedule === undefined) {
      throw new Error("the duration lengthened reschedules a task of its chain");
    }
    const earlier: NodesWritten = {
      ...lengthened,
      rescheduled: [{ ...schedule, total_float: { value: "1", unit: "d" } }],
    };
    const parts = (written: NodesWritten, order: number) => ({
      ...nodesWritten(written, PLANNING_FIELDS, true),
      rows: [],
      changed: [],
      order,
    });
    take(answers, parts(lengthened, 3), nodeKey);
    take(answers, parts(earlier, 2), nodeKey);
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.task?.total_float).toEqual(FLOAT);
    expect(answers.parts.get(DESIGN_FILE)?.map((part) => part.order)).toEqual([2, 3]);
    // The design file answered whole by the write of order 2: its part of order 2 is covered, let
    // go; that of order 3 stands over the row (#355).
    const whole = (order: number) => ({
      rows: [row(DESIGN_FILE)],
      changed: [],
      parts: [],
      totals: undefined,
      order,
    });
    take(answers, whole(2), nodeKey);
    expect(answers.parts.get(DESIGN_FILE)?.map((part) => part.order)).toEqual([3]);
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.task?.total_float).toEqual(FLOAT);
    take(answers, whole(3), nodeKey);
    expect(answers.parts.has(DESIGN_FILE)).toBe(false);
    // A part that comes after a later row whole is covered as it comes: never kept.
    take(answers, whole(5), nodeKey);
    take(answers, parts(lengthened, 3), nodeKey);
    expect(answers.parts.has(DESIGN_FILE)).toBe(false);
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.task?.total_float).toEqual(
      row(DESIGN_FILE).task?.total_float,
    );
  });

  it("keep no schedule that changes nothing of what the grid reads, which then keeps out no row", () => {
    const estimateRows = projectNodes(volume, ESTIMATE_FIELDS).items;
    const answers = answersOf<(typeof estimateRows)[number], unknown>(estimateRows);
    const schedules = nodesWritten(lengthened, PLANNING_FIELDS, true).parts;
    take(
      answers,
      {
        rows: [],
        changed: [],
        parts: schedules.map((part) => ({
          key: part.key,
          change: (node) => node,
        })),
        totals: undefined,
        order: 3,
      },
      nodeKey,
    );
    expect(answers.parts.size).toBe(0);
  });
});

describe("the answers of an address read anew", () => {
  it("keep an answer newer than the reading anew whole, and let go of all it gave once the reading caught up with the row it wrote, schedules and totals included", () => {
    const answers = answersOf<PlanningNode, unknown>(rows, "totals read");
    const written = nodesWritten(lengthened, PLANNING_FIELDS, true);
    take(answers, written, nodeKey);
    // Read anew alike: other objects, the same values — the server said nothing newer.
    reread(answers, structuredClone(rows), "totals read", nodeKey, nodeFresher);
    expect(shownRow(answers, nodeKey, MOUNTING)).toEqual(written.rows[0]);
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.task?.total_float).toBe(FLOAT);
    expect(answers.totals?.value).toEqual(lengthened.totals);
    // Read anew past the answer: the mounting and the design file as the server reads them since,
    // the totals read changed — every value the answer gave gives way, the schedules of the other
    // tasks it rescheduled included.
    const changed = structuredClone(rows).map((node) =>
      node.node_id === MOUNTING || node.node_id === DESIGN_FILE
        ? { ...node, lock_version: node.lock_version + 5 }
        : node,
    );
    reread(answers, changed, "totals read anew", nodeKey, nodeFresher);
    expect(shownRow(answers, nodeKey, MOUNTING)).toBe(changed.find((n) => n.node_id === MOUNTING));
    expect(shownRow(answers, nodeKey, DESIGN_FILE)?.lock_version).toBe(
      row(DESIGN_FILE).lock_version + 5,
    );
    expect(answers.parts.size).toBe(0);
    expect(answers.totals).toBeUndefined();
  });

  it("keep a row answered newer than the row read anew, by its version, however otherwise it reads, and let one as new go when it reads otherwise", () => {
    const answers = answersOf<PlanningNode, unknown>(rows);
    const written = nodesWritten(lengthened, PLANNING_FIELDS, true);
    take(answers, written, nodeKey);
    const [mounting] = written.rows;
    // The label read anew changed, the version not: the answer is newer, and stays.
    const relabelled = structuredClone(rows).map((node) =>
      node.node_id === MOUNTING && node.task
        ? { ...node, task: { ...node.task, label: "x" } }
        : node,
    );
    reread(answers, relabelled, undefined, nodeKey, nodeFresher);
    expect(shownRow(answers, nodeKey, MOUNTING)).toEqual(mounting);
    // Read anew at the version answered and otherwise: the reading caught up, and prevails.
    const caughtUp = relabelled.map((node) =>
      node.node_id === MOUNTING ? { ...node, lock_version: mounting?.lock_version ?? 0 } : node,
    );
    reread(answers, caughtUp, undefined, nodeKey, nodeFresher);
    expect(shownRow(answers, nodeKey, MOUNTING)?.task?.label).toBe("x");
  });

  it("let go of a row the reading anew no longer holds", () => {
    const answers = answersOf<PlanningNode, unknown>(rows);
    take(answers, nodesWritten(lengthened, PLANNING_FIELDS, true), nodeKey);
    reread(
      answers,
      rows.filter((node) => node.node_id !== MOUNTING),
      undefined,
      nodeKey,
    );
    expect(answers.rows.has(MOUNTING)).toBe(false);
    expect(shownRow(answers, nodeKey, MOUNTING)).toBeUndefined();
  });

  it("compare the values the API gave, whatever objects hold them", () => {
    expect(alike(row(MOUNTING), structuredClone(row(MOUNTING)))).toBe(true);
    expect(alike({ a: [1, { b: null }] }, { a: [1, { b: null }] })).toBe(true);
    expect(alike({ a: [1, 2] }, { a: [1, 2, 3] })).toBe(false);
    expect(alike({ a: 1 }, { b: 1 })).toBe(false);
    expect(alike([1], { 0: 1 })).toBe(false);
    expect(alike(null, {})).toBe(false);
    expect(alike("1", 1)).toBe(false);
  });
});

// On a branch, a task a write redates bears its mark and the dates of its base (`NodeSchedule`,
// #6985): « Mise en service », redated by the duration entered of « Reprise des essais de câblage »
// on the amendment, and « Montage des armoires sur site », whose float alone moves.
describe("a task a write on a branch redates", () => {
  const read = projectNodes(example("nodes_amendment") as NodeList, PLANNING_FIELDS).items;
  const entered = example("task_duration_entered_amendment") as NodesWritten;
  const [mounting, commissioning] = entered.rescheduled;

  /** The row read of a task, and the part the write answered of it. */
  function redated(answer: NodesWritten, id: string) {
    const shown = read.find((node) => node.node_id === id);
    const part = nodesWritten(answer, PLANNING_FIELDS, true).parts.find((each) => each.key === id);
    if (shown === undefined || part === undefined) {
      throw new Error(`no row nor part of ${id}`);
    }
    return { shown, laid: part.change(shown) };
  }

  it("takes the dates of the base the answer gives, and keeps the other values of the base read [US-4920]", () => {
    const { shown, laid } = redated(entered, commissioning?.node_id ?? "");
    expect(laid.difference).toBe("modified");
    expect(laid.task?.finish).toEqual(commissioning?.finish);
    expect(laid.base?.task?.start).toEqual(commissioning?.base?.task?.start);
    expect(laid.base?.task?.finish).toEqual(commissioning?.base?.task?.finish);
    expect(laid.base?.task?.duration).toEqual(shown.base?.task?.duration);
    expect(laid.base?.task?.base_amount).toEqual(shown.base?.task?.base_amount);
    expect(laid.base?.predecessors).toEqual(shown.base?.predecessors);
    expect(laid.base?.parent_id).toEqual(shown.base?.parent_id);
  });

  it("drops the dates of the base the answer no longer names, and keeps the values that differ besides [US-4920]", () => {
    // « Montage des armoires sur site » modified by its amounts: the answer names no date.
    const { shown, laid } = redated(entered, mounting?.node_id ?? "");
    expect(mounting?.base).toEqual({});
    expect(laid.difference).toBe("modified");
    expect(laid.base).toEqual(shown.base);
    // A finish of the base read that the answer no longer names, the finish back to the base's.
    const finishOnly: NodesWritten = {
      ...entered,
      rescheduled: entered.rescheduled.map((each) =>
        each === commissioning
          ? { ...each, base: { task: { start: each.base?.task?.start ?? each.start } } }
          : each,
      ),
    };
    const back = redated(finishOnly, commissioning?.node_id ?? "").laid;
    expect(back.base?.task?.start).toEqual(commissioning?.base?.task?.start);
    expect(back.base?.task).not.toHaveProperty("finish");
  });

  it("loses its mark and its base once the answer says it unchanged [US-4920]", () => {
    // Une valeur ramenée à celle de la base perd sa marque, et sa ligne, si plus rien n'y diffère,
    // la sienne.
    const unchanged: NodesWritten = {
      ...entered,
      rescheduled: entered.rescheduled.map((each) =>
        each === commissioning ? { ...each, difference: "unchanged", base: null } : each,
      ),
    };
    const { laid } = redated(unchanged, commissioning?.node_id ?? "");
    expect(laid.difference).toBe("unchanged");
    expect(laid.base).toBeNull();
  });

  it("takes a summary the answer says unchanged, modified by its content alone, with no change and no base (#6986) [US-4920]", () => {
    const summary = entered.ancestors[0];
    const content: NodesWritten = {
      ...entered,
      ancestors: entered.ancestors.map((each) =>
        each === summary ? { ...each, difference: "unchanged", changes: [], base: null } : each,
      ),
    };
    const [changed] = nodesWritten(content, PLANNING_FIELDS, true).changed;
    expect(changed?.node_id).toBe(summary?.node_id);
    expect(changed?.difference).toBe("unchanged");
    expect(changed?.base).toBeNull();
  });

  it("keeps the mark and the base read where the answer gives none: the main structure [US-4920]", () => {
    const main: NodesWritten = {
      ...entered,
      rescheduled: entered.rescheduled.map((each) => ({ ...each, difference: null, base: null })),
    };
    const { shown, laid } = redated(main, commissioning?.node_id ?? "");
    expect(laid.difference).toBe(shown.difference);
    expect(laid.base).toBe(shown.base);
    expect(laid.task?.finish).toEqual(commissioning?.finish);
  });
});
