// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it, vi } from "vitest";

import { example, type FakeAnswers, type FakeClient } from "@/test/fixtures";

import { readProvisionOptions } from "./provision-options";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));
vi.mock("@/api/server", async () => {
  const { fakeClient: made } = await import("@/test/fixtures");
  return {
    serverClient: () => {
      const client = made(server.answers);
      server.clients.push(client);
      return client;
    },
  };
});

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const CATEGORIES = "GET /reference/cost-categories";
const ROLES = "GET /reference/resource-roles";
const SUBPROJECTS = "GET /projects/{project_id}/subprojects";
const STRUCTURES = "GET /projects/{project_id}/revisions/{revision_id}/structures";
const NODES = `${STRUCTURES}/{structure_id}/nodes` as const;

interface Category {
  cost_category_id: string;
  cost_type_kind: string;
}
interface Role {
  resource_role_id: string;
  cost_category_id: string;
  is_active: boolean;
}

const EVERY_CATEGORY = (example("volume/cost_categories") as { items: Category[] }).items;
const EVERY_ROLE = (example("resource_roles") as { items: Role[] }).items;
const ACTIVE_ROLES = EVERY_ROLE.filter(({ is_active: active }) => active);

function answering(more: FakeAnswers = {}): void {
  server.answers = {
    [CATEGORIES]: "volume/cost_categories",
    [ROLES]: "resource_roles",
    [SUBPROJECTS]: "subprojects",
    [STRUCTURES]: "structures",
    [NODES]: "nodes",
    ...more,
  };
}

describe("what the form of a risk offers, [US-4990] [WF-RIS-0010-A]", () => {
  it("offers the line the categories of expense and of labour with an active role, never the provision", async () => {
    answering();
    const { line, categories } = await readProvisionOptions(PROJECT, REVISION);
    const provision = EVERY_CATEGORY.filter(({ cost_type_kind: kind }) => kind === "provision");
    expect(categories.map(({ id }) => id)).toEqual(provision.map((c) => c.cost_category_id));
    const offered = line?.categories.map(({ id }) => id) ?? [];
    for (const { cost_category_id: id } of provision) {
      expect(offered).not.toContain(id);
    }
    // A category of labour without an active role makes no line: of the labour categories, only
    // those a role of the example belongs to remain.
    const withRole = new Set(ACTIVE_ROLES.map(({ cost_category_id: id }) => id));
    const labour = EVERY_CATEGORY.filter(({ cost_type_kind: kind }) => kind === "labor");
    expect(labour.length).toBeGreaterThan(withRole.size);
    for (const { cost_category_id: id } of labour) {
      expect(offered.includes(id)).toBe(withRole.has(id));
    }
    const expense = EVERY_CATEGORY.filter(({ cost_type_kind: kind }) => kind === "non_labor");
    expect(offered).toHaveLength(expense.length + withRole.size);
  });

  it("offers the active roles alone, of the categories offered", async () => {
    answering();
    const { line } = await readProvisionOptions(PROJECT, REVISION);
    expect(EVERY_ROLE.some(({ is_active: active }) => !active)).toBe(true);
    expect(line?.roles.map(({ id }) => id)).toEqual(
      ACTIVE_ROLES.map(({ resource_role_id: id }) => id),
    );
  });

  it.each([
    [403, { problem: { code: "PERMISSION_MISSING", status: 403 } }],
    [404, { problem: { code: "NOT_FOUND", status: 404 } }],
  ] as const)(
    "offers no line to a session refused the categories (%i)",
    async (_status, answer) => {
      answering({ [CATEGORIES]: answer });
      const options = await readProvisionOptions(PROJECT, REVISION);
      expect(options.line).toBeUndefined();
      expect(options.categories).toEqual([]);
    },
  );

  it("asks the tasks with their kind, which a projected read returns only when it is named", async () => {
    answering();
    await readProvisionOptions(PROJECT, REVISION);
    const nodes = server.clients
      .flatMap(({ calls }) => calls)
      .find(({ route }) => route === NODES);
    expect(nodes?.query.get("fields")?.split(",")).toEqual(["kind", "task.label"]);
  });

  it("offers expense lines alone to a session refused the roles (403)", async () => {
    answering({ [ROLES]: { problem: { code: "PERMISSION_MISSING", status: 403 } } });
    const { line } = await readProvisionOptions(PROJECT, REVISION);
    expect(line?.roles).toEqual([]);
    const offered = new Set(line?.categories.map(({ id }) => id));
    const labour = EVERY_CATEGORY.filter(({ cost_type_kind: kind }) => kind === "labor");
    expect(labour.some(({ cost_category_id: id }) => offered.has(id))).toBe(false);
    expect(offered.size).toBeGreaterThan(0);
  });
});
