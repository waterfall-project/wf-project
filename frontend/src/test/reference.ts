// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reference data the grid of the estimate names its categories and roles by, for the unit
 * tests: read from the examples of the contract the fake back serves — the categories of the
 * volumes (`listCostCategories`), the roles of the witness project (`listResourceRoles`) —, as
 * the page of the estimate hands them to its grid.
 */
import type { components } from "@/api/generated/schema";
import type { EstimateReference } from "@/components/grid/estimate";
import type { EntryReference } from "@/components/grid/structure-rules";

import { example } from "./fixtures";

type CostCategory = components["schemas"]["CostCategory"];
type CostType = components["schemas"]["CostType"];
type OrgNode = components["schemas"]["OrgNode"];
type ResourceRole = components["schemas"]["ResourceRole"];
type Subproject = components["schemas"]["Subproject"];

/** A page of a list the server pages, as its example holds it. */
interface Page<T> {
  readonly items: readonly T[];
}

/** What a line is created from, whole, as the examples of the contract hold it. */
export function entryReference(): EntryReference {
  return {
    costTypes: (example("cost_types") as Page<CostType>).items,
    categories: (example("volume/cost_categories") as Page<CostCategory>).items,
    roles: (example("resource_roles") as Page<ResourceRole>).items,
    nodes: example("org_nodes") as readonly OrgNode[],
  };
}

/** The categories and the roles of the examples, as the page hands them to the grid. */
export function estimateReference(): EstimateReference {
  const categories = (example("volume/cost_categories") as Page<CostCategory>).items;
  const roles = (example("resource_roles") as Page<ResourceRole>).items;
  const subprojects = example("subprojects") as Subproject[];
  return {
    entry: entryReference(),
    subprojects: subprojects.map((subproject) => ({
      id: subproject.subproject_id,
      code: subproject.code,
      label: subproject.label,
      active: true,
    })),
    categories: categories.map((category) => ({
      id: category.cost_category_id,
      label: category.label,
      active: category.is_active,
      kind: category.cost_type_kind,
    })),
    roles: roles.map((role) => ({
      id: role.resource_role_id,
      label: role.label,
      active: role.is_active,
    })),
  };
}
