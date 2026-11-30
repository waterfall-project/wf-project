// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import type { Choice } from "./kinds";
import { descendantsOf, mayTake, notRoots, parentsFor } from "./org-moves";
import type { OrgNode } from "./resource-grids";

// Where a node of the organisation may go (US-3710, WF-REF-0070-A), on the tree read with its
// deactivated nodes: DT, under it BE-AUTO (deactivated, with CEL-ROBOT below), BE-ELEC (with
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
});
