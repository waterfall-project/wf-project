// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Where a node of the organisation may be moved (WF-REF-0070-A, US-3710, US-4590): under an active
 * node that is neither itself nor one of its descendants, to the root, or beside a sibling — before
 * or after a node, under the parent of that node, which the node then takes. The whole
 * tree read gives the descendants and the siblings — each node followed by its own, each with its
 * depth, the siblings in their rank (#4945, EP-38) —, never the rows the grid shows, which a
 * filter may narrow. The place is told as the contract takes it: the sibling after which the node
 * goes, none for the head of the siblings (`after_org_node_id`). The server judges the same rules
 * and has the last word.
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
 * The nodes a move of nodes may not go under nor beside: the nodes themselves and their
 * descendants, gathered once for the whole tree.
 */
function forbiddenTo(tree: readonly Choice[], moved: readonly OrgNode[]): ReadonlySet<string> {
  const forbidden = new Set<string>();
  for (const node of moved) {
    forbidden.add(node.org_node_id);
    for (const id of descendantsOf(tree, node.org_node_id)) {
      forbidden.add(id);
    }
  }
  return forbidden;
}

/**
 * Whether the nodes may be dropped under a node: it is active, none of them is it nor holds it
 * among its descendants, and at least one is not already under it. `forbidden`, the nodes and
 * their descendants, is gathered once by the caller that asks it of every node of the tree.
 */
export function mayTake(
  tree: readonly Choice[],
  moved: readonly OrgNode[],
  parent: Pick<Choice, "id" | "active">,
  forbidden: ReadonlySet<string> = forbiddenTo(tree, moved),
): boolean {
  return (
    moved.length > 0 &&
    parent.active &&
    !forbidden.has(parent.id) &&
    moved.some((node) => node.parent_id !== parent.id)
  );
}

/**
 * The nodes of the tree the nodes may be moved under, in its order: the forbidden ones — the nodes
 * and their descendants — are gathered once, not searched for each node of the tree, and each node
 * is judged by `mayTake`, the one rule.
 */
export function parentsFor(tree: readonly Choice[], moved: readonly OrgNode[]): readonly Choice[] {
  if (moved.length === 0) {
    return [];
  }
  const forbidden = forbiddenTo(tree, moved);
  return tree.filter((node) => mayTake(tree, moved, node, forbidden));
}

/** Before a sibling or after it. */
export type Beside = "before" | "after";

/**
 * Where nodes are put beside a node, as the contract says it: the parent they take — none for the
 * root — and the sibling they go after, none for the head of the siblings (`after_org_node_id`).
 * The first of the nodes goes after that sibling, each next after the one before it.
 */
export interface Placed {
  readonly parent: string | null;
  readonly after: string | null;
}

/**
 * The parent of each node of the tree read — none for a root —, the children of each parent and
 * the nodes that are active.
 */
export interface Family {
  readonly active: ReadonlySet<string>;
  readonly parents: ReadonlyMap<string, string | null>;
  readonly children: ReadonlyMap<string | null, readonly string[]>;
}

/** Read the parents and the siblings off the depths of the tree read, in its order. */
export function familyOf(tree: readonly Choice[]): Family {
  const parents = new Map<string, string | null>();
  const children = new Map<string | null, string[]>();
  const active = new Set<string>();
  // The open branch: the node of each depth above the one being read.
  const branch: string[] = [];
  for (const node of tree) {
    const depth = Math.max((node.level ?? 1) - 1, 0);
    branch.length = Math.min(branch.length, depth);
    const parent = branch.at(-1) ?? null;
    parents.set(node.id, parent);
    if (node.active) {
      active.add(node.id);
    }
    children.set(parent, [...(children.get(parent) ?? []), node.id]);
    branch.push(node.id);
  }
  return { active, parents, children };
}

/**
 * Where the nodes go dropped before or after a node, if they may: under the parent of that node,
 * which is the root or an active node — the state of the parent counting only for a node that
 * changes parent —, the node and its descendants being none of them, and the order of the siblings
 * changing — a move that leaves the siblings as they are is not offered.
 * Judged on the siblings the whole tree holds, the nodes moved leaving their place.
 */
function placeBeside(
  family: Family,
  forbidden: ReadonlySet<string>,
  moved: readonly OrgNode[],
  target: Pick<Choice, "id">,
  place: Beside,
): Placed | undefined {
  const parent = family.parents.get(target.id);
  if (moved.length === 0 || parent === undefined || forbidden.has(target.id)) {
    return undefined;
  }
  const ids = moved.map((node) => node.org_node_id);
  // The service judges the state of the parent only when the parent changes (`org_nodes.py`): a
  // node that stays under a deactivated parent may still be placed among its siblings.
  const changes = ids.some((id) => family.parents.get(id) !== parent);
  if (changes && parent !== null && !family.active.has(parent)) {
    return undefined;
  }
  const siblings = family.children.get(parent) ?? [];
  const staying = siblings.filter((id) => !ids.includes(id));
  const at = staying.indexOf(target.id) + (place === "after" ? 1 : 0);
  const result = [...staying.slice(0, at), ...ids, ...staying.slice(at)];
  if (result.length === siblings.length && result.every((id, index) => id === siblings[index])) {
    return undefined;
  }
  return { parent, after: staying[at - 1] ?? null };
}

/** Where the nodes go put before or after a node of the tree, if they may. */
export function mayPlace(
  tree: readonly Choice[],
  moved: readonly OrgNode[],
  target: Pick<Choice, "id">,
  place: Beside,
  family: Family = familyOf(tree),
): Placed | undefined {
  return placeBeside(family, forbiddenTo(tree, moved), moved, target, place);
}

/**
 * The nodes of the tree the nodes may be put before or after, in its order: the family and the
 * forbidden nodes are gathered once, and each node is judged by the one rule of `mayPlace`.
 */
export function besideFor(
  tree: readonly Choice[],
  moved: readonly OrgNode[],
  place: Beside,
): readonly Choice[] {
  if (moved.length === 0) {
    return [];
  }
  const family = familyOf(tree);
  const forbidden = forbiddenTo(tree, moved);
  return tree.filter((node) => placeBeside(family, forbidden, moved, node, place) !== undefined);
}

/** The nodes among those that are not roots already. */
export function notRoots(moved: readonly OrgNode[]): readonly OrgNode[] {
  return moved.filter((node) => node.parent_id !== null);
}
