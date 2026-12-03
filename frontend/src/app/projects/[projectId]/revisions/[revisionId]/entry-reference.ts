// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the dialog « Insérer une ligne » of the estimate and of the remaining to commit creates a
 * line from (US-3650): the natures — the active cost types —, the categories and the roles the
 * screen has read for its cells, and the tree of the organisation the roles are filtered and
 * grouped by. The cost types and the tree are read once with the screen, never by the gesture; they
 * are read under `cost_settings.read` (`listCostTypes`, the active ones) and
 * `resource_settings.read` (`listOrgNodes`), the service refusing them otherwise (404,
 * WF-ADM-0020-A); a refusal leaves the list out, and with it the lines of the grid.
 */
import "server-only";

import { readEveryPageUnlessRefused } from "@/api/every-page";
import type { components } from "@/api/generated/schema";
import { OPTIONAL_READ_REFUSALS, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import type { EntryReference } from "@/components/grid/structure-rules";

type CostCategory = components["schemas"]["CostCategory"];
type ResourceRole = components["schemas"]["ResourceRole"];

/** What the dialog reads beyond the categories and the roles of the screen. */
export interface EntryExtras {
  readonly costTypes: readonly components["schemas"]["CostType"][] | undefined;
  readonly nodes: readonly components["schemas"]["OrgNode"][] | undefined;
}

/**
 * The natures and the tree of the organisation, read in the same wave as the categories and the
 * roles of the screen — which they do not depend on —, and only where a line may be created: the
 * caller reads them when its screen is entered.
 */
export async function readEntryExtras(): Promise<EntryExtras> {
  const client = serverClient();
  const [costTypes, nodes] = await Promise.all([
    readEveryPageUnlessRefused("listCostTypes", OPTIONAL_READ_REFUSALS, (page) =>
      client.GET("/reference/cost-types", { params: { query: page } }),
    ),
    readUnlessRefused("listOrgNodes", OPTIONAL_READ_REFUSALS, () =>
      client.GET("/reference/org-nodes"),
    ),
  ]);
  return { costTypes, nodes };
}

/**
 * The reference data a line is created from, from the categories and the roles the screen read and
 * the natures and the tree (`readEntryExtras`) — none when the categories were refused or the cost
 * types are, the roles refused leaving the natures of expense alone, the tree refused leaving the
 * roles ungrouped.
 */
export function entryReferenceOf(
  categories: readonly CostCategory[] | undefined,
  roles: readonly ResourceRole[] | undefined,
  extras: EntryExtras | undefined,
): EntryReference | undefined {
  if (categories === undefined || extras?.costTypes === undefined) {
    return undefined;
  }
  return { costTypes: extras.costTypes, categories, roles: roles ?? [], nodes: extras.nodes ?? [] };
}
