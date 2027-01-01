// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The server actions of the nodes of a structure — what a computed value depends on
 * (`getComputedValueDependencies`), the node a row number names (`resolveRowNumber`), a cell
 * entered in a grid (`updateTaskFacet`,
 * `updateEstimateLine`, `setLineRemaining`), the state of a task a card of the Kanban sends
 * (`setTaskProgress`), the predecessors of a task (`setPredecessors`), a
 * task or a line created and a node deleted
 * (`createNode`, `deleteNode`), nodes moved under a task (`moveNodes`), the timelines a task is
 * inscribed to (`setNodeTracking`), a block pasted from a
 * spreadsheet (`previewPaste`, `applyPaste`), the totals of a filtered reading read anew
 * (`listNodes`, `readNodeCounters`), the skeleton of the planning generated on an empty main
 * structure (`generatePlanningSkeleton`), the planning start date of a structure written
 * (`updateStructure`), the nodes of the grid of the planning or of the estimate read anew, alone,
 * once a gesture of structure is written (`readPlanningNodes`, `readEstimateNodes`, US-5740), or a
 * cell of a grid compared to a base, by its comparison (US-5430) —: the
 * grid asks the server of Next, which calls the API (§4.3.1), and gets
 * back the outcome the one decoder makes of its answer (`src/api/problem.ts`).
 */
"use server";

import { refresh } from "next/cache";

import type { components, operations } from "@/api/generated/schema";
import { decode, type Outcome } from "@/api/problem";
import { serverClient } from "@/api/server";
import { ESTIMATE_FIELDS, type EstimateNode } from "@/components/grid/estimate";
import {
  type AnyNodeFields,
  type NodesRead,
  type NodeSortColumn,
  type NodeRow,
  projectNodes,
} from "@/components/grid/nodes";
import { PLANNING_FIELDS, type PlanningNode } from "@/components/grid/planning";
import type { GridSort } from "@/components/grid/query";
import { askComparedNodes, askStructureNodes } from "@/components/grid/structure-nodes";

/** The structure a node lives in: its project, its revision, the structure itself. */
type StructurePath = Omit<
  operations["getComputedValueDependencies"]["parameters"]["path"],
  "node_id"
>;

/** A field whose value the server computes. */
type ComputedValueField = components["schemas"]["ComputedValueField"];

/** What a computed value depends on, as the server says it. */
type ComputedValueDependencies = components["schemas"]["ComputedValueDependencies"];

/**
 * What the API answers a write of a grid with: the nodes written, their ancestors recalculated,
 * the totals of the structure and its version (#188, #201).
 */
type NodesWritten = components["schemas"]["NodesWritten"];

/** What a reading of the nodes asks besides the fields it renders and its sort. */
type NodeFilters = Omit<
  NonNullable<operations["listNodes"]["parameters"]["query"]>,
  "fields" | "sort_by" | "sort_order"
>;

/** The totals of a reading of the nodes, which the server computes. */
type NodeTotals = components["schemas"]["NodeTotals"];

/** The path of a node: its structure, and the node itself. */
function nodePath(structure: StructurePath, nodeId: string) {
  return { params: { path: { ...structure, node_id: nodeId } } };
}

/**
 * Read what the value of a field of a node depends on, once the user tried to enter it
 * (WF-IHM-0030): the rules the server computes it by, and the rows it is drawn from, all named
 * whatever the grid shows of them.
 */
export async function readComputedDependencies(
  structure: StructurePath,
  nodeId: string,
  field: ComputedValueField,
): Promise<Outcome<ComputedValueDependencies>> {
  return decode(() =>
    serverClient().GET(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/dependencies",
      { params: { ...nodePath(structure, nodeId).params, query: { field } } },
    ),
  );
}

/**
 * Read the node a row number names in the numbering of the whole structure, whatever the search and
 * the filters of the grid (`resolveRowNumber`, US-0650): its identifier, its label and its kind —
 * or 404 `NOT_FOUND` for a number no node bears.
 */
export async function resolveRowNumber(
  structure: StructurePath,
  rowNumber: number,
): Promise<Outcome<components["schemas"]["RowNumberResolution"]>> {
  return decode(() =>
    serverClient().GET(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rows/{row_number}",
      { params: { path: { ...structure, row_number: rowNumber } } },
    ),
  );
}

/**
 * Write the fields of the task of a node a cell of a grid entered — those alone —, with the
 * version of the node read (WF-IHM-0040): the API answers the node as it now is, its computed
 * values recalculated, with its ancestors and the totals of the structure — or refuses it, a
 * value it computes or a version it no longer has among its reasons.
 */
export async function updateTaskFacet(
  structure: StructurePath,
  nodeId: string,
  task: components["schemas"]["TaskFacetUpdate"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PATCH(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task",
      { ...nodePath(structure, nodeId), body: task },
    ),
  );
}

/**
 * Write the fields of the line of the estimate of a node a cell of a grid entered — those
 * alone —, with the version of the node read (WF-IHM-0040): the API answers the node as it now
 * is, its amounts recalculated, with its ancestors and the totals of the structure — or refuses
 * it.
 */
export async function updateEstimateLine(
  structure: StructurePath,
  nodeId: string,
  line: components["schemas"]["EstimateLineUpdate"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PATCH(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line",
      { ...nodePath(structure, nodeId), body: line },
    ),
  );
}

/**
 * Re-estimate the line of a node a cell of the grid of the remaining to commit entered — the
 * figure entered alone, from which the server computes the re-estimated amount —, with the version
 * of the node read (WF-RAE-0040): the API answers the node as it now is, with its ancestors and the
 * totals of the structure — or refuses it, on a line of a task completed.
 */
export async function setLineRemaining(
  structure: StructurePath,
  nodeId: string,
  remaining: components["schemas"]["RemainingUpdate"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PUT(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/remaining",
      { ...nodePath(structure, nodeId), body: remaining },
    ),
  );
}

/**
 * Start, complete or reopen the task of a node, the gesture of a card of the Kanban, with the state
 * the card says the gesture sends (`KanbanCommandAvailability.progress`), the date of the event and
 * the version of the node read (WF-RAE-0030): the API answers the node as it now is, with its
 * ancestors and the totals of the structure — or refuses the gesture, naming the first condition
 * that lacks (`STATE_FORBIDS_OPERATION`).
 */
export async function setTaskProgress(
  structure: StructurePath,
  nodeId: string,
  progress: components["schemas"]["ProgressUpdate"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PUT(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/progress",
      { ...nodePath(structure, nodeId), body: progress },
    ),
  );
}

/**
 * Replace the predecessors of the task of a node by those sent, each with the type of its link and
 * its lag in its unit, with the version of the node read (WF-PLA-0030, WF-PLA-0160): the API
 * answers the node as it now is, its ancestors, the tasks the links redate and the totals of the
 * structure — or refuses the links, a loop (`LINK_CYCLE`, its tasks named), a summary linked to one
 * of its subordinates (`LINK_FORBIDDEN`) or a project past its horizon among its reasons; nothing
 * is written then.
 */
export async function setPredecessors(
  structure: StructurePath,
  nodeId: string,
  predecessors: components["schemas"]["PredecessorsReplace"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PUT(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/predecessors",
      { ...nodePath(structure, nodeId), body: predecessors },
    ),
  );
}

/**
 * Replace the inscriptions of the task of a node — the timelines it is inscribed to, and the
 * time/time tracking of a milestone — by those sent, with the version of the node read
 * (WF-PLA-0060): the API answers the node as it now is, with its ancestors and the totals of the
 * structure — or refuses it, a tracking of a task that is no milestone among its reasons
 * (`MILESTONE_REQUIRED`); nothing is written then.
 */
export async function setNodeTracking(
  structure: StructurePath,
  nodeId: string,
  tracking: operations["setNodeTracking"]["requestBody"]["content"]["application/json"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().PUT(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/tracking",
      { ...nodePath(structure, nodeId), body: tracking },
    ),
  );
}

/** The path of the nodes of a structure, where a block is pasted. */
function nodesPath(structure: StructurePath) {
  return { params: { path: structure } };
}

/**
 * Ask what a block pasted from a spreadsheet would write and refuse, from a cell of a grid
 * (WF-IHM-0050): the API answers its plan — the rows accepted, those refused with their reason —
 * and writes nothing; a block wider than the grid is refused (`PASTE_TOO_WIDE`).
 */
export async function previewPaste(
  structure: StructurePath,
  block: components["schemas"]["PastePreview"],
): Promise<Outcome<components["schemas"]["PastePlan"]>> {
  return decode(() =>
    serverClient().POST(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste-preview",
      { ...nodesPath(structure), body: block },
    ),
  );
}

/**
 * Apply a paste once confirmed, with the version of the structure read, in one operation
 * (WF-IHM-0050): the API writes the valid rows of the plan and not the refused ones, and answers
 * the nodes it wrote, as they now are, with their ancestors, the totals and the version the
 * structure moved on to, and the rows it did not write, each with its reason — those of the
 * preview and those it refuses judging the accepted rows again (`PasteApplied`, EP-14/L42q) —; or
 * it refuses the whole of it, a stale version among its reasons (412).
 */
export async function applyPaste(
  structure: StructurePath,
  confirmation: components["schemas"]["PasteApply"],
): Promise<Outcome<components["schemas"]["PasteApplied"]>> {
  return decode(() =>
    serverClient().POST(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste",
      { ...nodesPath(structure), body: confirmation },
    ),
  );
}

/**
 * Create a task or a line of the estimate in the structure of a grid, under the parent and after
 * the node the gesture names (WF-PLA-0130, WF-DEV-0050; #1183): the API answers the node created
 * with its ancestors, the totals of the structure and the version it moved on to — or refuses it,
 * a line under a task completed or a task that takes the project past its horizon among its
 * reasons. The same write from the three grids: which of them may exercise it is the command of
 * the structure read.
 */
export async function createNode(
  structure: StructurePath,
  node: components["schemas"]["NodeCreate"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().POST(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes",
      { ...nodesPath(structure), body: node },
    ),
  );
}

/**
 * Delete a node of the structure of a grid (WF-PLA-0070): a task with its lines and its links, a
 * summary with its subordinates too, sent with the counter of the node the grid read
 * (WF-IHM-0110, #1210). The API answers the ancestors recalculated, the totals and the version the
 * structure moved on to — or refuses it, a task already started or bearing an actual cost, or a
 * node written since it was read, among its reasons.
 */
export async function deleteNode(
  structure: StructurePath,
  nodeId: string,
  lockVersion: number,
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().DELETE(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}",
      { params: { ...nodePath(structure, nodeId).params, query: { lock_version: lockVersion } } },
    ),
  );
}

/**
 * Move nodes of the structure of a grid under a parent, after the node the gesture names
 * (WF-PLA-0080, WF-PLA-0040; #1183): an indentation is a move under the task above, in the last
 * place, and an outdentation a move after the parent, under the parent of it. The API answers the
 * nodes as they now are, their old and new ancestors recalculated, the tasks redated, the totals
 * and the version the structure moved on to — or refuses it, a link a summary would hold to one of
 * its subordinates (`LINK_FORBIDDEN`), a loop (`LINK_CYCLE`), a parent taken among the moved nodes
 * or their subordinates (`NODE_CYCLE`) or a node to follow that is no sibling (`NODE_NOT_SIBLING`)
 * among its reasons; nothing is written then.
 */
export async function moveNodes(
  structure: StructurePath,
  move: components["schemas"]["NodeMove"],
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().POST(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/move",
      { ...nodesPath(structure), body: move },
    ),
  );
}

/**
 * Read anew the totals of a reading of the nodes a search or a filter narrowed, once its writes
 * answered: the same request as the reading, its filters as they were — the totals the writes
 * answer are those of the whole structure, which a filtered reading reads anew (`NodesWritten`)
 * —, each node asked by its identifier alone, the totals being all the grid takes of it.
 */
export async function readNodeTotals(
  structure: StructurePath,
  filters: NodeFilters,
): Promise<Outcome<NodeTotals>> {
  const outcome = await decode(() =>
    serverClient().GET(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes",
      { params: { path: structure, query: { ...filters, fields: ["node_id"] } } },
    ),
  );
  return outcome.kind === "done" ? { kind: "done", data: outcome.data.totals } : outcome;
}

/** What a grid asked of the nodes of its structure besides its fields: its sort, its filters. */
export interface NodesAsked {
  readonly sort: GridSort<NodeSortColumn> | undefined;
  /** The kinds it renders, its search and its filters, as the page sent them. */
  readonly filters: NodeFilters;
  /** The marked revision the grid compares its main structure to; none when it compares nothing. */
  readonly base?: string | undefined;
}

/**
 * Read the nodes of a structure anew as the page of a grid read them — the same request
 * (`askStructureNodes`, or `askComparedNodes` for a grid compared to a base, whose marks and
 * differences come with its nodes), the same projection —, and nothing else: neither the
 * revisions, nor the risks, nor the project.
 */
async function readNodesAnew<
  N extends AnyNodeFields["node"][number],
  T extends AnyNodeFields["task"][number],
  L extends AnyNodeFields["line"][number],
>(
  structure: StructurePath,
  fields: { readonly node: readonly N[]; readonly task: readonly T[]; readonly line: readonly L[] },
  { sort, filters, base }: NodesAsked,
): Promise<Outcome<NodesRead<NodeRow<N, T, L>>>> {
  const outcome = await decode(() =>
    base === undefined
      ? askStructureNodes(serverClient(), structure, fields, sort, filters)
      : askComparedNodes(serverClient(), structure, base, fields, sort, filters),
  );
  return outcome.kind === "done"
    ? {
        kind: "done",
        data: {
          nodes: projectNodes(outcome.data, fields, filters.kinds),
          scheduledAt: outcome.data.meta.scheduled_at,
        },
      }
    : outcome;
}

/** Read the nodes of the grid of the planning anew, alone (US-5740). */
export async function readPlanningNodes(
  structure: StructurePath,
  asked: NodesAsked,
): Promise<Outcome<NodesRead<PlanningNode>>> {
  return readNodesAnew(structure, PLANNING_FIELDS, asked);
}

/** Read the nodes of the grid of the estimate anew, alone (US-5740). */
export async function readEstimateNodes(
  structure: StructurePath,
  asked: NodesAsked,
): Promise<Outcome<NodesRead<EstimateNode>>> {
  return readNodesAnew(structure, ESTIMATE_FIELDS, asked);
}

/** What a node says of itself to whoever writes it: its counter, and the fields it accepts. */
export interface NodeCounter {
  readonly node_id: string;
  readonly lock_version: number;
  readonly editable_fields: readonly components["schemas"]["EditableField"][];
  /** The lineage of the node, which a report of an update names the objects it touches by. */
  readonly lineage_id: string;
}

/**
 * Read anew the counter, the lineage and the editable fields of every node of a structure, and
 * nothing else
 * (`listNodes`, `fields`): what an entry held back while the own estimate of a risk was updated
 * is written again from (US-3140) — the update rewrote the counters of the nodes, and perhaps the
 * nodes themselves.
 */
export async function readNodeCounters(
  structure: StructurePath,
): Promise<Outcome<readonly NodeCounter[]>> {
  const outcome = await decode(() =>
    serverClient().GET(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes",
      {
        params: {
          path: structure,
          query: { fields: ["node_id", "lock_version", "editable_fields", "lineage_id"] },
        },
      },
    ),
  );
  return outcome.kind === "done"
    ? {
        kind: "done",
        data: outcome.data.items.map(({ node_id, lock_version, editable_fields, lineage_id }) => ({
          node_id,
          lock_version,
          editable_fields,
          lineage_id,
        })),
      }
    : outcome;
}

/**
 * Generate the skeleton of the planning of a revision from the work breakdown of its project, on
 * its main structure still without a task (WF-PRJ-0030): the API answers the tasks it created, as
 * any write of a grid, with the totals and the version the structure moved on to — or refuses it,
 * naming the first condition it lacks (409).
 */
export async function generatePlanningSkeleton(
  projectId: string,
  revisionId: string,
): Promise<Outcome<NodesWritten>> {
  return decode(() =>
    serverClient().POST("/projects/{project_id}/revisions/{revision_id}/skeleton", {
      params: { path: { project_id: projectId, revision_id: revisionId } },
    }),
  );
}

/**
 * Write the planning start date of a structure, with the version of the structure read
 * (WF-PLA-0020): the API answers the tasks it redates, their amounts and the totals, with the
 * version the structure moved on to — or refuses a day without a working hour (422
 * `NON_WORKING_DAY`, at `/planning_start_on`) or a version it no longer has. The page is read anew
 * once it is written: the tasks it redates are the server's again, in the grid and in the Gantt.
 */
export async function updateStructure(
  structure: StructurePath,
  update: components["schemas"]["StructureUpdate"],
): Promise<Outcome<NodesWritten>> {
  const outcome = await decode(() =>
    serverClient().PATCH(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}",
      { params: { path: structure }, body: update },
    ),
  );
  if (outcome.kind === "done") {
    refresh();
  }
  return outcome;
}
