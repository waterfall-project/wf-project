// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the dialog « Insérer une ligne » of the estimate and of the remaining to commit creates a
 * line from (US-3650): the natures — the active cost types —, the categories and the roles the
 * screen has read for its cells, and the tree of the organisation the roles are filtered and grouped
 * by. The cost types and the tree are read once with the screen, never by the gesture; the active
 * ones are readable by any open session (`listCostTypes`, `listOrgNodes`, WF-REF-0150), a
 * refusal leaves the list out, and with it the lines of the grid.
 */
import "server-only";

import { readEveryPageUnlessRefused } from "@/api/every-page";
import type { components } from "@/api/generated/schema";
import { OPTIONAL_READ_REFUSALS, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import type { EntryReference } from "@/components/grid/structure-rules";

type CostCategory = components["schemas"]["CostCategory"];
type ResourceRole = components["schemas"]["ResourceRole"];

/**
 * The reference data a line is created from, from the categories and the roles the screen read —
 * none when the categories were refused or the cost types are, the roles refused leaving the
 * natures of expense alone.
 */
export async function readEntryReference(
  categories: readonly CostCategory[] | undefined,
  roles: readonly ResourceRole[] | undefined,
): Promise<EntryReference | undefined> {
  if (categories === undefined) {
    return undefined;
  }
  const client = serverClient();
  const [costTypes, nodes] = await Promise.all([
    readEveryPageUnlessRefused("listCostTypes", OPTIONAL_READ_REFUSALS, (page) =>
      client.GET("/reference/cost-types", { params: { query: page } }),
    ),
    readUnlessRefused("listOrgNodes", OPTIONAL_READ_REFUSALS, () =>
      client.GET("/reference/org-nodes"),
    ),
  ]);
  return costTypes === undefined
    ? undefined
    : { costTypes, categories, roles: roles ?? [], nodes: nodes ?? [] };
}
