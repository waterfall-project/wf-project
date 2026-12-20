// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the form of a risk offers to choose for its provision (WF-RIS-0010, EP-14/L42p, #786): the
 * categories of cost that are of the type provision for risks — active, under a nature active —,
 * read from the reference data (`listCostCategories`, `cost_type_kind`); the sub-projects of the
 * project (`listSubprojects`); and the tasks of the main structure of the revision, which may bear
 * the provision line (`listNodes`). Read on the server when the screen offers a form, and handed to
 * it as data: an identifier and a label for each choice, in the order the API gives them.
 *
 * The cost line a declaration may carry is chosen among the other categories of cost and the roles
 * (`listResourceRoles`), as the grid of the estimate offers a line (US-4990).
 *
 * A session that may not read one of these (403, or 404 for the categories, which
 * `cost_settings.read` gates: US-3500) is offered none of them: the form does not ask for it, and
 * the server, which judges the declaration, says what the risk lacks.
 */
import "server-only";

import { readEveryPageUnlessRefused } from "@/api/every-page";
import {
  OPTIONAL_READ_REFUSALS,
  readOrFail,
  readUnlessRefused,
  UnexpectedAnswer,
} from "@/api/problem";
import { serverClient } from "@/api/server";
import { askSubprojects } from "@/components/context/reading";
import { makesLines } from "@/components/grid/structure-rules";

import type { LineOptions, LineRole, ProvisionChoice, ProvisionOptions } from "./provision-choices";

/**
 * The active categories of cost, of the type provision for risks — what the provision line is
 * written on — and of the others — what the cost line of a declaration is written on (US-4990);
 * none of either when the session may not read them.
 */
async function readCategories(): Promise<{
  readonly provision: ProvisionOptions["categories"];
  readonly line: readonly (ProvisionChoice & { readonly labor: boolean })[] | undefined;
}> {
  const read = await readEveryPageUnlessRefused(
    "listCostCategories",
    OPTIONAL_READ_REFUSALS,
    (page) => serverClient().GET("/reference/cost-categories", { params: { query: page } }),
  );
  const active = (read ?? []).filter(
    ({ cost_type_is_active: natureActive, is_active: active }) => natureActive && active,
  );
  const choice = ({ cost_category_id: id, label }: (typeof active)[number]) => ({ id, label });
  return {
    provision: active.filter(({ cost_type_kind: kind }) => kind === "provision").map(choice),
    line:
      read === undefined
        ? undefined
        : active
            .filter(({ cost_type_kind: kind }) => makesLines(kind))
            .map((category) => ({
              ...choice(category),
              labor: category.cost_type_kind === "labor",
            })),
  };
}

/** The active roles; none when the session may not read them. */
async function readRoles(): Promise<readonly LineRole[]> {
  const read = await readEveryPageUnlessRefused(
    "listResourceRoles",
    OPTIONAL_READ_REFUSALS,
    (page) => serverClient().GET("/reference/resource-roles", { params: { query: page } }),
  );
  return (read ?? [])
    .filter(({ is_active: active }) => active)
    .map(({ resource_role_id: id, label, cost_category_id: categoryId }) => ({
      id,
      label,
      categoryId,
    }));
}

/** The tasks of the main structure of a revision, in the order of the plan. */
async function readTasks(
  projectId: string,
  revisionId: string,
): Promise<ProvisionOptions["tasks"]> {
  const client = serverClient();
  const path = { project_id: projectId, revision_id: revisionId };
  const structures = await readOrFail("listCostStructures", () =>
    client.GET("/projects/{project_id}/revisions/{revision_id}/structures", { params: { path } }),
  );
  const main = structures.find(({ kind }) => kind === "main");
  if (main === undefined) {
    throw new UnexpectedAnswer("listCostStructures", 200);
  }
  const nodes = await readUnlessRefused("listNodes", [{ status: 403 }], () =>
    client.GET("/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes", {
      params: {
        path: { ...path, structure_id: main.structure_id },
        query: { kinds: ["task"], fields: ["kind", "task.label"] },
      },
    }),
  );
  // A read projected returns the `kind` only when it is named: it is, to keep the tasks alone once
  // more — the fake back ignores the filter of the kinds.
  return (nodes?.items ?? []).flatMap(({ node_id: id, kind, task }) =>
    kind === "task" && task !== undefined && task !== null ? [{ id, label: task.label }] : [],
  );
}

/**
 * What the cost line is chosen among: the categories of expense, and those of labour where an
 * active role belongs to them — a category of labour without a role makes no line (`entryOffered`).
 * None when the categories could not be read, or none offers a line.
 */
function lineOptions(
  categories: Awaited<ReturnType<typeof readCategories>>["line"],
  roles: readonly LineRole[],
): LineOptions | undefined {
  const offered = (categories ?? []).filter(
    ({ id, labor }) => !labor || roles.some(({ categoryId }) => categoryId === id),
  );
  return offered.length === 0
    ? undefined
    : {
        categories: offered.map(({ id, label }) => ({ id, label })),
        roles: roles.filter(({ categoryId }) => offered.some(({ id }) => id === categoryId)),
      };
}

/** Read what the form of a risk of a revision chooses its provision among. */
export async function readProvisionOptions(
  projectId: string,
  revisionId: string,
): Promise<ProvisionOptions> {
  const [categories, roles, subprojects, tasks] = await Promise.all([
    readCategories(),
    readRoles(),
    readUnlessRefused("listSubprojects", [{ status: 403 }], () => askSubprojects(projectId)),
    readTasks(projectId, revisionId),
  ]);
  return {
    categories: categories.provision,
    subprojects: (subprojects ?? []).map(({ subproject_id: id, label }) => ({ id, label })),
    tasks,
    line: lineOptions(categories.line, roles),
  };
}
