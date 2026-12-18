// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task tree of a revision (FBS-4.3.5, WF-PLA-0110): its summary tasks, under a root that stands
 * for the project, down to the depth the user chooses — neither its milestones nor its leaves,
 * which say the work to do, not how the business is broken down. A plan of leaves alone is the
 * root alone.
 *
 * The server selects the nodes of the tree (`listNodes`, #463): the summaries alone
 * (`summaries_only`), down to the depth asked (`max_level`), in the order of the plan. The tree
 * applies no criterion of its own to the answer (#496): it hangs each summary under its parent, as
 * the API names it, and orders and computes nothing. The depth goes by the address (`depth`), so
 * that a link shared shows the same tree.
 *
 * The server says how deep the summaries of the structure go, whatever it renders
 * (`meta.summary_depth`, #494): the tree offers exactly the depths that exist, from the first to
 * that one, and guesses none. Pure, and neither server nor client.
 */
import type { SearchParameters } from "@/navigation/context";

/**
 * What the tree reads of a task: its identity, its lineage, its parent, its number, its level, its
 * label.
 */
export interface TreeTask {
  readonly node_id: string;
  readonly lineage_id: string;
  readonly parent_id: string | null;
  readonly row_number: number;
  readonly level: number;
  readonly task?: { readonly label: string; readonly is_summary: boolean } | null;
}

/**
 * A node of the tree: a summary, by its number and its label, and the summaries under it; its
 * lineage, which the revision after a marking keeps, is the key of its colour (US-4630).
 */
export interface TreeNode {
  readonly id: string;
  readonly lineage: string;
  readonly row: number;
  readonly label: string;
  readonly children: readonly TreeNode[];
}

/** The parameter of the address the depth goes by. */
export const DEPTH = "depth";

/**
 * The depth asked when the address asks none: the first two levels. The journey of the task tree
 * asks the service the same depth (`e2e/task-tree.spec.ts`), so that the request it makes is the
 * screen's.
 */
export const DEFAULT_DEPTH = 2;

/** The depth the address asks — a level, the first being 1 —; the first two when it asks none. */
export function readDepth(search: SearchParameters): number {
  const asked = search.get(DEPTH) ?? "";
  const level = /^\d+$/.test(asked) ? Number.parseInt(asked, 10) : Number.NaN;
  return Number.isSafeInteger(level) && level >= 1 ? level : DEFAULT_DEPTH;
}

/**
 * The depth the tree shows: the one asked, or the deepest that exists when the structure holds no
 * summary that deep — the tree is then whole —; none for a plan without a summary. `deepest` is
 * the level of the deepest summary of the structure, as the server says it
 * (`meta.summary_depth`): the depths offered are those from the first to it.
 */
export function depthShown(deepest: number, depth: number): number {
  return Math.min(depth, deepest);
}

/**
 * The summaries of the answer, each under its parent, in the order of the answer: those of the
 * first level, or whose parent the tree does not hold, under the root.
 */
export function hangTree(kept: readonly TreeTask[]): readonly TreeNode[] {
  const children = new Map<string | null, TreeNode[]>();
  const ids = new Set(kept.map((node) => node.node_id));
  for (const node of kept) {
    const parent = node.parent_id !== null && ids.has(node.parent_id) ? node.parent_id : null;
    children.set(parent, [...(children.get(parent) ?? []), placeholder(node)]);
  }
  const grown = (node: TreeNode): TreeNode => ({
    ...node,
    children: (children.get(node.id) ?? []).map(grown),
  });
  return (children.get(null) ?? []).map(grown);
}

/** A node of the tree before its children are hung under it. */
function placeholder(node: TreeTask): TreeNode {
  return {
    id: node.node_id,
    lineage: node.lineage_id,
    row: node.row_number,
    label: node.task?.label ?? "",
    children: [],
  };
}

/** The address of the tree at a depth, the rest of its query kept: the reading context. */
export function depthHref(pathname: string, query: URLSearchParams, depth: number): string {
  const next = new URLSearchParams(query);
  next.set(DEPTH, depth.toString());
  return `${pathname}?${next.toString()}`;
}
