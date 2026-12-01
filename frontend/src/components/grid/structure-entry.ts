// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the dialog « Insérer une ligne » proposes (US-3650): the nature of the line it is asked
 * from, else the last one a line was created with in the session; the node of the last role
 * employed; and what the revision already employs, which the list shows first. Pure: what the lines
 * the grid has read carry, and what the session remembers, never a calculation of the business
 * (WF-ARC-0020). Every grid that offers a line reads, for each of its lines, its role or its
 * category (`REMAINING_FIELDS` included): the nature of the row the dialog is asked from, and what
 * the revision employs, are never a session's guess.
 */
import type { EntryReference, LineEntry } from "./structure-rules";

/** The identifiers a line the grid read may carry of what it is made of. */
interface LineIds {
  readonly resource_role_id?: string | null | undefined;
  readonly cost_category_id?: string | undefined;
}

/** A row the grid read, as far as its line is concerned. */
export interface LineRow {
  readonly estimate_line?: LineIds | null | undefined;
}

/** What the last line created chose, kept for the next dialog of the session. */
interface Remembered {
  readonly nature: string | undefined;
  readonly node: string | undefined;
}

/**
 * The memory of the session — the life of the page in the browser, across the projects and the
 * revisions it shows, forgotten by a reload: the screens come and go, the work goes on. What it
 * holds comes from the reference data of another structure, perhaps another referential: it is
 * proposed only where the reference data read now still knows it (`proposalFor`).
 */
let remembered: Remembered = { nature: undefined, node: undefined };

/** Forget the nature and the node of the session: the tests', between two of them. */
export function forgetEntry(): void {
  remembered = { nature: undefined, node: undefined };
}

/** The identifiers of the roles and of the categories the lines read carry. */
export function employedBy(rows: readonly LineRow[]): readonly string[] {
  const employed = new Set<string>();
  for (const row of rows) {
    const { resource_role_id: role, cost_category_id: category } = row.estimate_line ?? {};
    if (role !== undefined && role !== null) {
      employed.add(role);
    }
    if (category !== undefined) {
      employed.add(category);
    }
  }
  return [...employed];
}

/** The nature — the cost type — of a role or of a category, from the reference data. */
export function natureOf(entry: EntryReference, picked: LineEntry): string | undefined {
  if (picked.kind === "category") {
    return entry.categories.find((each) => each.cost_category_id === picked.id)?.cost_type_id;
  }
  const role = entry.roles.find((each) => each.resource_role_id === picked.id);
  return entry.categories.find((each) => each.cost_category_id === role?.cost_category_id)
    ?.cost_type_id;
}

/** What a line is made of, as the row read says it: its role, else its category. */
function entryOfRow(row: LineRow): LineEntry | undefined {
  const { resource_role_id: role, cost_category_id: category } = row.estimate_line ?? {};
  if (role !== undefined && role !== null) {
    return { kind: "role", id: role };
  }
  return category === undefined ? undefined : { kind: "category", id: category };
}

/** The node of a role. */
function nodeOfRole(entry: EntryReference, picked: LineEntry | undefined): string | undefined {
  return picked?.kind === "role"
    ? entry.roles.find((each) => each.resource_role_id === picked.id)?.org_node_id
    : undefined;
}

/** What the dialog starts from: a nature and a node of the reference data, or none. */
export interface Proposal {
  readonly nature: string | undefined;
  readonly node: string | undefined;
}

/**
 * The nature proposed for a line asked from a row: the row's own if it is a line, else the last the
 * session employed; the node, that of the last role employed — of the row's, before any was.
 */
export function proposalFor(row: LineRow | undefined, entry: EntryReference): Proposal {
  const own = row === undefined ? undefined : entryOfRow(row);
  // What the session remembers is proposed only if the reference data read now still has it: the
  // nature among the active ones, the node among the nodes of the tree.
  const kept = entry.costTypes.some(
    (each) => each.cost_type_id === remembered.nature && each.is_active,
  )
    ? remembered.nature
    : undefined;
  const known = (node: string | undefined) =>
    entry.nodes.some((each) => each.org_node_id === node) ? node : undefined;
  return {
    nature: (own === undefined ? undefined : natureOf(entry, own)) ?? kept,
    node: known(remembered.node) ?? known(nodeOfRole(entry, own)),
  };
}

/** Remember what a line created was made of: its nature, and the node of its role. */
export function rememberEntry(entry: EntryReference, picked: LineEntry): void {
  const node = nodeOfRole(entry, picked);
  remembered = {
    nature: natureOf(entry, picked) ?? remembered.nature,
    node: node ?? remembered.node,
  };
}
