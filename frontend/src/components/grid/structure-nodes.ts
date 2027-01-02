// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The one request a grid of a structure reads its nodes by (`listNodes`), and the one it reads them
 * by compared to a base (`compareRevisions`): the fields its columns read, its sort, and what
 * narrows it — the kinds, the search, the filters. The page makes it as it is read
 * (`readStructureNodes` of `grid-screen.ts`), and a server action makes it again, alone, once a
 * gesture of structure has been written (`readPlanningNodes`, `readEstimateNodes`, US-5740), or a
 * cell of a grid compared (US-5430): written once, the two never ask otherwise.
 */
import "server-only";

import type { ApiClient } from "@/api/client";
import type { Answer } from "@/api/problem";

import {
  type AnyNodeFields,
  nodeFieldNames,
  type NodeFilters,
  type NodesAnswer,
  type NodeSortColumn,
  type StructurePath,
} from "./nodes";
import type { GridSort } from "./query";

/** What a grid asks of the nodes, as `listNodes` and `compareRevisions` both take it. */
function nodesQuery(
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
): Promise<Answer<NodesAnswer>> {
  return client.GET(
    "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes",
    { params: { path: structure, query: nodesQuery(fields, sort, filters) } },
  );
}

/**
 * Ask the nodes of the main structure of a revision compared to a base, as a grid reads them —
 * and, for the remaining to commit, every node in difference its filters leave out
 * (`include_differences`).
 */
export function askComparedNodes(
  client: ApiClient,
  { project_id, revision_id }: Omit<StructurePath, "structure_id">,
  base: string,
  fields: AnyNodeFields,
  sort: GridSort<NodeSortColumn> | undefined,
  filters: NodeFilters & { readonly include_differences?: boolean },
): Promise<Answer<NodesAnswer>> {
  return client.GET("/projects/{project_id}/revisions/comparison", {
    params: {
      path: { project_id },
      query: {
        from_revision_id: base,
        to_revision_id: revision_id,
        ...nodesQuery(fields, sort, filters),
      },
    },
  });
}
