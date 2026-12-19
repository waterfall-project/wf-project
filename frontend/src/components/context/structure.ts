// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The structure a grid of a revision reads (US-0500), as the address names it: `structure`, the
 * identifier of one of the structures the revision lists (`listCostStructures`) — the main one, a
 * differential that prepares an amendment, the own estimate of a risk —, the main one when the
 * address names none. The planning and the estimate read the structure named (`grid-screen.ts`);
 * the remaining to commit, the main one alone (WF-RAE-0040). The banner of the reading context
 * offers them by kind, in tabs, and names the differential or the own estimate read beside them,
 * among those of its kind in the order the server lists them (US-4200, WF-IHM-0020, WF-REV-0100).
 *
 * Pure, and neither server nor client: the page reads the address, the choice writes it.
 */
import type { components } from "@/api/generated/schema";
import { filterHref } from "@/components/grid/filters";
import { BASE_PARAMETER } from "@/navigation/context";

/** The parameter of the address that names the structure a grid reads. */
export const STRUCTURE_PARAMETER = "structure";

/**
 * What a structure is: the main one, a differential of an amendment, the own estimate of a risk.
 */
export type StructureKind = components["schemas"]["StructureKind"];

/** The amount of an amendment: signed, in total and by cost type. */
export type AmendmentAmount = components["schemas"]["AmendmentAmount"];

/** A structure of the revision, as the banner names it and offers it. */
export interface ListedStructure {
  readonly structure_id: string;
  readonly label: string;
  readonly kind: StructureKind;
  readonly is_merged: boolean;
  /**
   * Whether a differential not merged is up to date (`CostStructure.is_up_to_date`, #4034): false,
   * it is late, the main structure having received writes it does not carry; null for any other
   * structure, which has no base.
   */
  readonly is_up_to_date: boolean | null;
  /**
   * For the own estimate of a risk, whether it is pruned to what it designates
   * (`CostStructure.is_pruned`, US-3070); null for any other structure, which is never pruned.
   */
  readonly is_pruned: boolean | null;
  /**
   * For a structure out of date, the instant since which it is so
   * (`CostStructure.out_of_date_since`, US-4230), which the note of the grid says; null for any
   * other, and for one out of date before the instant was kept.
   */
  readonly out_of_date_since: components["schemas"]["Timestamp"] | null;
  /**
   * For an amendment not merged, what it adds, modifies and removes, in total and by cost type
   * (`CostStructure.amount`, US-4940), as the service computed it; null for any other structure.
   */
  readonly amount: AmendmentAmount | null;
}

/** The structure a grid reads, and every structure of its revision, as the server lists them. */
export interface StructureChoices {
  readonly read: ListedStructure;
  readonly listed: readonly ListedStructure[];
}

/** What the banner names of a structure, and what crosses to the browser of it: nothing more. */
export function listedStructure({
  structure_id,
  label,
  kind,
  is_merged,
  is_up_to_date,
  is_pruned,
  out_of_date_since,
  amount,
}: Omit<ListedStructure, "is_up_to_date" | "is_pruned" | "out_of_date_since" | "amount"> & {
  readonly is_up_to_date?: boolean | null | undefined;
  readonly is_pruned?: boolean | null | undefined;
  readonly out_of_date_since?: components["schemas"]["Timestamp"] | null | undefined;
  readonly amount?: AmendmentAmount | null | undefined;
}): ListedStructure {
  return {
    structure_id,
    label,
    kind,
    is_merged,
    is_up_to_date: is_up_to_date ?? null,
    is_pruned: is_pruned ?? null,
    out_of_date_since: out_of_date_since ?? null,
    amount: amount ?? null,
  };
}

/**
 * The address of the same screen on a structure, the rest of its query kept — the search, the
 * sort, the filters —: the main structure lifts the parameter, the address naming none reading it.
 * Another structure lifts the base of a comparison besides, which the main one alone is compared to
 * (US-2330).
 */
export function structureHref(
  pathname: string,
  query: URLSearchParams,
  structure: Pick<ListedStructure, "structure_id" | "kind">,
): string {
  if (structure.kind === "main") {
    return filterHref(pathname, query, STRUCTURE_PARAMETER, undefined);
  }
  const uncompared = new URLSearchParams(query);
  uncompared.delete(BASE_PARAMETER);
  return filterHref(pathname, uncompared, STRUCTURE_PARAMETER, structure.structure_id);
}
