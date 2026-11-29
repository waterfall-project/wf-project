// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the dialog « Insérer une ligne » proposes (US-3650): the nature of the line it is asked from,
 * else the last one a line was created with in the session; the node of the last role employed;
 * and what the revision already employs, which the list shows first. Pure: what the lines the grid
 * has read carry, and what the session remembers, never a calculation of the business
 * (WF-ARC-0020). The remaining to commit reads no category of its lines — the answer of the volume
 * would weigh more than its projection allows (`projection.test.tsx`) —: there, a line of expense
 * says nothing of its nature or of its category, and the session's nature is proposed.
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

/** The session's memory: the screens come and go, the work goes on. */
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
  const nature = (own === undefined ? undefined : natureOf(entry, own)) ?? remembered.nature;
  const node = remembered.node ?? nodeOfRole(entry, own);
  return {
    nature,
    node: entry.nodes.some((each) => each.org_node_id === node) ? node : undefined,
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
