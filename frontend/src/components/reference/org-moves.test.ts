// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import type { Choice } from "./kinds";
import {
  type Beside,
  besideFor,
  descendantsOf,
  mayPlace,
  mayTake,
  notRoots,
  parentsFor,
} from "./org-moves";
import type { OrgNode } from "./resource-grids";

// Where a node of the organisation may go (US-3710, US-4590, WF-REF-0070-A), on the tree read with
// its deactivated nodes: DT, under it BE-AUTO (deactivated, with CEL-ROBOT below), BE-ELEC (with
// AT-CABL below) and ACHATS.
const tree = example("org_nodes_with_inactive") as OrgNode[];
const choices: Choice[] = tree.map((node) => ({
  id: node.org_node_id,
  code: node.code,
  label: node.label,
  level: node.level,
  active: node.is_active,
}));

/** The node of the tree by its code. */
function nodeOf(code: string): OrgNode {
  const found = tree.find((node) => node.code === code);
  if (found === undefined) {
    throw new Error(`the tree holds ${code}`);
  }
  return found;
}

/** The codes of the nodes offered as parents of the nodes of the codes. */
function offeredTo(...codes: string[]): (string | undefined)[] {
  return parentsFor(choices, codes.map(nodeOf)).map((node) => node.code);
}

describe("where a node of the organisation may go", () => {
  it("finds the descendants of a node by the depths of the tree read [WF-REF-0070-A]", () => {
    const direction = descendantsOf(choices, nodeOf("DT").org_node_id);
    expect([...direction]).toHaveLength(5);
    expect([...descendantsOf(choices, nodeOf("BE-ELEC").org_node_id)]).toEqual([
      nodeOf("AT-CABL").org_node_id,
    ]);
    expect(descendantsOf(choices, nodeOf("ACHATS").org_node_id).size).toBe(0);
  });

  it("offers the active nodes only, never the node, a descendant or the node it is under [WF-REF-0070-A]", () => {
    expect(offeredTo("BE-ELEC")).toEqual(["ACHATS"]);
    expect(offeredTo("AT-CABL")).toEqual(["DT", "ACHATS"]);
    expect(offeredTo("DT")).toEqual([]);
  });

  it("offers a selection the nodes none of them holds nor is already under [US-3710]", () => {
    expect(offeredTo("BE-ELEC", "ACHATS")).toEqual([]);
    expect(offeredTo("ACHATS", "AT-CABL")).toEqual(["DT", "BE-ELEC"]);
    expect(
      mayTake(choices, [nodeOf("ACHATS")], { id: nodeOf("DT").org_node_id, active: true }),
    ).toBe(false);
  });

  it("leaves the roots where they are when asked to the root [US-3710]", () => {
    expect(notRoots([nodeOf("DT"), nodeOf("AT-CABL")]).map((node) => node.code)).toEqual([
      "AT-CABL",
    ]);
  });

  it("judges a parent by the one rule, `parentsFor` asking `mayTake` of each node of the tree [WF-REF-0070-A] [US-4590]", () => {
    for (const codes of [
      ["BE-ELEC"],
      ["AT-CABL"],
      ["DT"],
      ["ACHATS", "AT-CABL"],
      ["BE-ELEC", "ACHATS"],
    ]) {
      const moved = codes.map(nodeOf);
      expect(parentsFor(choices, moved)).toEqual(
        choices.filter((node) => mayTake(choices, moved, node)),
      );
    }
  });
});

/** Where the nodes of the codes go put beside a node, as the contract names it: codes, not ids. */
function placedBeside(place: Beside, target: string, ...codes: string[]) {
  const placed = mayPlace(choices, codes.map(nodeOf), { id: nodeOf(target).org_node_id }, place);
  const code = (id: string | null) =>
    id === null ? null : tree.find((n) => n.org_node_id === id)?.code;
  return placed === undefined
    ? undefined
    : { parent: code(placed.parent), after: code(placed.after) };
}

// The direction holds, in its rank, BE-AUTO (deactivated), BE-ELEC and ACHATS; the roots, DT alone.
describe("where a node of the organisation may be put beside a sibling", () => {
  it("puts a node before a sibling after the sibling that precedes it, or at the head [WF-REF-0070-A] [US-4590]", () => {
    expect(placedBeside("before", "BE-ELEC", "ACHATS")).toEqual({ parent: "DT", after: "BE-AUTO" });
    expect(placedBeside("before", "BE-AUTO", "ACHATS")).toEqual({ parent: "DT", after: null });
  });

  it("puts a node after a sibling, which it names as the one it follows [WF-REF-0070-A] [US-4590]", () => {
    expect(placedBeside("after", "ACHATS", "BE-ELEC")).toEqual({ parent: "DT", after: "ACHATS" });
  });

  it("takes the parent of the sibling, the root for a root, and carries the descendants along [WF-REF-0070-A] [US-4590]", () => {
    expect(placedBeside("before", "ACHATS", "AT-CABL")).toEqual({ parent: "DT", after: "BE-ELEC" });
    expect(placedBeside("before", "DT", "AT-CABL")).toEqual({ parent: null, after: null });
    expect(placedBeside("after", "DT", "BE-ELEC")).toEqual({ parent: null, after: "DT" });
  });

  it("leaves out the nodes moved when it counts the siblings, each next after the one before [WF-REF-0070-A] [US-4590]", () => {
    // The two nodes leave their place: before ACHATS, the one before it is BE-AUTO, not BE-ELEC.
    expect(placedBeside("before", "ACHATS", "BE-ELEC", "AT-CABL")).toEqual({
      parent: "DT",
      after: "BE-AUTO",
    });
    expect(placedBeside("after", "BE-AUTO", "ACHATS", "BE-ELEC")).toEqual({
      parent: "DT",
      after: "BE-AUTO",
    });
  });

  it("offers no place that leaves the siblings as they are [WF-REF-0070-A] [US-4590]", () => {
    expect(placedBeside("before", "ACHATS", "BE-ELEC")).toBeUndefined();
    expect(placedBeside("after", "BE-ELEC", "ACHATS")).toBeUndefined();
    expect(placedBeside("after", "BE-AUTO", "BE-ELEC", "ACHATS")).toBeUndefined();
  });

  it("offers no place beside the node itself or a descendant, nor under a deactivated parent [WF-REF-0070-A] [US-4590]", () => {
    expect(placedBeside("before", "BE-ELEC", "BE-ELEC")).toBeUndefined();
    expect(placedBeside("after", "AT-CABL", "BE-ELEC")).toBeUndefined();
    // CEL-ROBOT is under BE-AUTO, which is deactivated.
    expect(placedBeside("before", "CEL-ROBOT", "ACHATS")).toBeUndefined();
    expect(mayPlace(choices, [], { id: nodeOf("DT").org_node_id }, "after")).toBeUndefined();
    expect(mayPlace(choices, [nodeOf("ACHATS")], { id: "unknown" }, "after")).toBeUndefined();
  });

  it("judges the state of the parent only for a node that changes parent, as the service does [WF-REF-0070-A] [US-4590]", () => {
    // A second cell under BE-AUTO, deactivated: the cells may be reordered there, none may come in.
    const robot = nodeOf("CEL-ROBOT");
    const twin: Choice = {
      id: "twin",
      code: "CEL-TWIN",
      label: "Cellule jumelle",
      level: robot.level,
      active: true,
    };
    const at = choices.findIndex((node) => node.id === robot.org_node_id) + 1;
    const wider = [...choices.slice(0, at), twin, ...choices.slice(at)];
    expect(mayPlace(wider, [robot], { id: "twin" }, "after")?.parent).toBe(robot.parent_id);
    expect(mayPlace(wider, [nodeOf("ACHATS")], { id: "twin" }, "after")).toBeUndefined();
  });

  it("lists the nodes a node may be put beside, in the order of the tree [WF-REF-0070-A] [US-4590]", () => {
    const codes = (place: Beside, ...moved: string[]) =>
      besideFor(choices, moved.map(nodeOf), place).map((node) => node.code);
    // Never the node or its descendant, nor a node under a deactivated one, nor a place that
    // changes nothing: before ACHATS, which BE-ELEC precedes already, or after BE-AUTO.
    expect(codes("before", "BE-ELEC")).toEqual(["DT", "BE-AUTO"]);
    expect(codes("after", "BE-ELEC")).toEqual(["DT", "ACHATS"]);
    expect(codes("before")).toEqual([]);
  });
});
