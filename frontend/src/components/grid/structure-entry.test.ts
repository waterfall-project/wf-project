// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it } from "vitest";

import { entryReference } from "@/test/reference";

import { employedBy, forgetEntry, natureOf, proposalFor, rememberEntry } from "./structure-entry";

const ENTRY = entryReference();
const LABOUR_TYPE = ENTRY.costTypes.find((each) => each.kind === "labor");
const EXPENSE_TYPE = ENTRY.costTypes.find((each) => each.kind === "non_labor");
const ROLE = ENTRY.roles.find((each) => each.code === "MONT-CAB");
const CATEGORY = ENTRY.categories.find(
  (each) => each.is_active && each.cost_type_kind === "non_labor",
);

beforeEach(() => {
  forgetEntry();
});

describe("what the dialog « Insérer une ligne » proposes", () => {
  it("reads the nature of a role by its category, and of a category by its own [US-3650]", () => {
    expect(natureOf(ENTRY, { kind: "role", id: ROLE?.resource_role_id ?? "" })).toBe(
      LABOUR_TYPE?.cost_type_id,
    );
    expect(natureOf(ENTRY, { kind: "category", id: CATEGORY?.cost_category_id ?? "" })).toBe(
      EXPENSE_TYPE?.cost_type_id,
    );
    expect(natureOf(ENTRY, { kind: "role", id: "unknown" })).toBeUndefined();
  });

  it("lists once the roles and the categories the lines read carry [US-3650]", () => {
    const rows = [
      { estimate_line: { resource_role_id: ROLE?.resource_role_id, cost_category_id: "labour" } },
      { estimate_line: { resource_role_id: ROLE?.resource_role_id } },
      { estimate_line: { resource_role_id: null, cost_category_id: CATEGORY?.cost_category_id } },
      { estimate_line: null },
      {},
    ];
    expect(employedBy(rows)).toEqual([
      ROLE?.resource_role_id,
      "labour",
      CATEGORY?.cost_category_id,
    ]);
  });

  it("proposes the nature of the line it is asked from, else the last employed in the session [US-3650]", () => {
    const onExpense = { estimate_line: { cost_category_id: CATEGORY?.cost_category_id } };
    expect(proposalFor(onExpense, ENTRY).nature).toBe(EXPENSE_TYPE?.cost_type_id);
    expect(proposalFor(undefined, ENTRY).nature).toBeUndefined();
    rememberEntry(ENTRY, { kind: "role", id: ROLE?.resource_role_id ?? "" });
    // The session's last nature is proposed where the row has none of its own — a task —, and
    // yields to that of a line.
    expect(proposalFor(undefined, ENTRY).nature).toBe(LABOUR_TYPE?.cost_type_id);
    expect(proposalFor({}, ENTRY).nature).toBe(LABOUR_TYPE?.cost_type_id);
    expect(proposalFor(onExpense, ENTRY).nature).toBe(EXPENSE_TYPE?.cost_type_id);
  });

  it("proposes the node of the last role employed, or of the role of the line it is asked from [US-3650]", () => {
    const onRole = { estimate_line: { resource_role_id: ROLE?.resource_role_id } };
    expect(proposalFor(onRole, ENTRY).node).toBe(ROLE?.org_node_id);
    const other = ENTRY.roles.find((each) => each.org_node_id !== ROLE?.org_node_id);
    rememberEntry(ENTRY, { kind: "role", id: other?.resource_role_id ?? "" });
    expect(proposalFor(onRole, ENTRY).node).toBe(other?.org_node_id);
    // A category employed after leaves the node of the last role.
    rememberEntry(ENTRY, { kind: "category", id: CATEGORY?.cost_category_id ?? "" });
    expect(proposalFor(undefined, ENTRY).node).toBe(other?.org_node_id);
  });

  it("proposes no node the tree no longer holds [US-3650]", () => {
    rememberEntry(ENTRY, { kind: "role", id: ROLE?.resource_role_id ?? "" });
    expect(proposalFor(undefined, { ...ENTRY, nodes: [] }).node).toBeUndefined();
  });

  it("proposes no nature of another referential, nor a deactivated one, that the session remembers [US-3650]", () => {
    rememberEntry(ENTRY, { kind: "role", id: ROLE?.resource_role_id ?? "" });
    expect(proposalFor(undefined, ENTRY).nature).toBe(LABOUR_TYPE?.cost_type_id);
    // The reference data of another structure: the nature remembered is not among its natures.
    const other = { ...ENTRY, costTypes: ENTRY.costTypes.filter((each) => each !== LABOUR_TYPE) };
    expect(proposalFor(undefined, other).nature).toBeUndefined();
    const deactivated = {
      ...ENTRY,
      costTypes: ENTRY.costTypes.map((each) =>
        each === LABOUR_TYPE ? { ...each, is_active: false } : each,
      ),
    };
    expect(proposalFor(undefined, deactivated).nature).toBeUndefined();
  });

  it("falls back on the node of the row when the node remembered is no longer in the tree [US-3650]", () => {
    const onRole = { estimate_line: { resource_role_id: ROLE?.resource_role_id } };
    const other = ENTRY.roles.find((each) => each.org_node_id !== ROLE?.org_node_id);
    rememberEntry(ENTRY, { kind: "role", id: other?.resource_role_id ?? "" });
    const without = {
      ...ENTRY,
      nodes: ENTRY.nodes.filter((each) => each.org_node_id !== other?.org_node_id),
    };
    expect(proposalFor(onRole, without).node).toBe(ROLE?.org_node_id);
  });
});
