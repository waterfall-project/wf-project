// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The one request a grid of a structure reads its nodes by (`listNodes`): the fields its columns
 * read, its sort, and what narrows it — the kinds, the search, the filters. The page makes it as it
 * is read (`readStructureNodes` of `grid-screen.ts`), and a server action makes it again, alone,
 * once a gesture of structure has been written (`readPlanningNodes`, `readEstimateNodes`, US-5740):
 * written once, the two never ask otherwise.
 */
import "server-only";

import type { ApiClient } from "@/api/client";
import type { Answer } from "@/api/problem";

import {
  type AnyNodeFields,
  nodeFieldNames,
  type NodeFilters,
  type NodeList,
  type NodeSortColumn,
  type StructurePath,
} from "./nodes";
import type { GridSort } from "./query";

/** What a grid asks of the nodes, as `listNodes` and `compareRevisions` both take it. */
export function nodesQuery(
  fields: AnyNodeFields,
  sort: GridSort<NodeSortColumn> | undefined,
  filters: NodeFilters,
) {
  return {
    fields: nodeFieldNames(fields),
    ...(sort === undefined ? {} : { sort_by: sort.column, sort_order: sort.order }),
    ...filters,
  };
}

/** Ask the nodes of a structure, as a grid reads them. */
export function askStructureNodes(
  client: ApiClient,
  structure: StructurePath,
  fields: AnyNodeFields,
  sort: GridSort<NodeSortColumn> | undefined,
  filters: NodeFilters,
): Promise<Answer<NodeList>> {
  return client.GET(
    "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes",
    { params: { path: structure, query: nodesQuery(fields, sort, filters) } },
  );
}
