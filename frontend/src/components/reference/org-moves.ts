// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Where a node of the organisation may be moved (WF-REF-0070-A, US-3710): under an active node that
 * is neither itself nor one of its descendants, or to the root. The whole tree read gives the
 * descendants — each node followed by its own, each with its depth —, never the rows the grid shows,
 * which a filter may narrow. The rank among siblings is not moved here: siblings stay by label
 * (#4945, EP-38). The server judges the same rules and has the last word.
 */
import type { Choice } from "./kinds";
import type { OrgNode } from "./resource-grids";

/** The identifiers of the descendants of a node in the tree read, in its order. */
export function descendantsOf(tree: readonly Choice[], id: string): ReadonlySet<string> {
  const at = tree.findIndex((node) => node.id === id);
  const found = new Set<string>();
  const start = tree[at];
  if (start === undefined) {
    return found;
  }
  const depth = start.level ?? 1;
  for (const node of tree.slice(at + 1)) {
    if ((node.level ?? 1) <= depth) {
      break;
    }
    found.add(node.id);
  }
  return found;
}

/**
 * Whether the nodes may be dropped under a node: it is active, none of them is it nor holds it
 * among its descendants, and at least one is not already under it.
 */
export function mayTake(
  tree: readonly Choice[],
  moved: readonly OrgNode[],
  parent: Pick<Choice, "id" | "active">,
): boolean {
  return (
    moved.length > 0 &&
    parent.active &&
    moved.every(
      (node) =>
        node.org_node_id !== parent.id && !descendantsOf(tree, node.org_node_id).has(parent.id),
    ) &&
    moved.some((node) => node.parent_id !== parent.id)
  );
}

/**
 * The nodes of the tree the nodes may be moved under, in its order: the forbidden ones — the nodes
 * and their descendants — are gathered once, not searched for each node of the tree.
 */
export function parentsFor(tree: readonly Choice[], moved: readonly OrgNode[]): readonly Choice[] {
  if (moved.length === 0) {
    return [];
  }
  const forbidden = new Set<string>();
  for (const node of moved) {
    forbidden.add(node.org_node_id);
    for (const id of descendantsOf(tree, node.org_node_id)) {
      forbidden.add(id);
    }
  }
  return tree.filter(
    (node) =>
      node.active && !forbidden.has(node.id) && moved.some((each) => each.parent_id !== node.id),
  );
}

/** The nodes among those that are not roots already. */
export function notRoots(moved: readonly OrgNode[]): readonly OrgNode[] {
  return moved.filter((node) => node.parent_id !== null);
}
