// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The moves of an element of the work breakdown (US-3700, WF-PLA-0170-A), each made on its reading
 * whole and sent whole (`setWorkBreakdown`) with the identifiers it carries: a move is a new place in
 * what is sent, never a deletion and a creation, which would lose the attachment of the tasks. An
 * element goes up or down by a rank among its siblings, before or after a sibling of its own parent,
 * or under an element of the level just above — a work package a place for an order item, an order
 * item for a deliverable —, last among what it holds. None changes the level of an element: nothing
 * is indented, outdented, nor put beside an element of another level.
 *
 * Neither server nor client: the gestures of the grid read it in the browser.
 */
import type { BreakdownKind, BreakdownRow, WorkBreakdown } from "./settings-grids";
import { type BreakdownWrite, slots, written } from "./breakdown-edits";

/** A new place for an element: by a rank, beside a sibling, or under an element of the level above. */
export type Placement =
  | { readonly kind: "rank"; readonly by: -1 | 1 }
  | { readonly kind: "beside"; readonly target: BreakdownRow; readonly place: "before" | "after" }
  | { readonly kind: "under"; readonly target: BreakdownRow };

/** The kind of the level just above an element, none for a work package. */
const ABOVE: Readonly<Record<BreakdownKind, BreakdownKind | undefined>> = {
  work_package: undefined,
  order_item: "work_package",
  deliverable: "order_item",
};

/**
 * Whether an element has a sibling before it and one after it, in a reading whole; none when the
 * element is not in it.
 */
export function rankOf(
  from: WorkBreakdown,
  row: BreakdownRow,
): { readonly first: boolean; readonly last: boolean } | undefined {
  const slot = slots(written(from)).find((each) => each.id === row.id);
  if (slot === undefined) {
    return undefined;
  }
  const at = slot.list.indexOf(slot.element);
  return { first: at === 0, last: at === slot.list.length - 1 };
}

/**
 * The work breakdown to send for an element put in a new place, made on a reading whole, from its
 * counter; none when the element, or the one it goes beside or under, is not in that reading, when
 * the place is not one it may take — another level, itself —, or when it leaves the order as it is.
 */
export function placed(
  from: WorkBreakdown,
  counter: number,
  row: BreakdownRow,
  placement: Placement,
): BreakdownWrite | undefined {
  const packs = written(from);
  const all = slots(packs);
  const slot = all.find((each) => each.id === row.id);
  if (slot === undefined) {
    return undefined;
  }
  const at = slot.list.indexOf(slot.element);
  const sent = { work_packages: packs, lock_version: counter };
  if (placement.kind === "rank") {
    const other = slot.list[at + placement.by];
    if (other === undefined) {
      return undefined;
    }
    slot.list[at + placement.by] = slot.element;
    slot.list[at] = other;
    return sent;
  }
  const target = all.find((each) => each.id === placement.target.id);
  if (target === undefined || target.id === slot.id) {
    return undefined;
  }
  const before = [...slot.list];
  if (placement.kind === "beside") {
    if (target.list !== slot.list) {
      return undefined;
    }
    slot.list.splice(at, 1);
    const index = slot.list.indexOf(target.element) + (placement.place === "after" ? 1 : 0);
    slot.list.splice(index, 0, slot.element);
    return before.every((each, i) => each === slot.list[i]) ? undefined : sent;
  }
  if (target.children === undefined || target.kind !== ABOVE[slot.kind]) {
    return undefined;
  }
  slot.list.splice(at, 1);
  target.children.push(slot.element);
  // Under its own parent, an element goes last among its siblings: nothing, if it already is.
  return target.children === slot.list && before.every((each, i) => each === slot.list[i])
    ? undefined
    : sent;
}
