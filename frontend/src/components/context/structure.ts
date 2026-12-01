// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The structure a grid of a revision reads (US-0500), as the address names it: `structure`, the
 * identifier of one of the structures the revision lists (`listCostStructures`) — the main one, a
 * differential that prepares an amendment, the own estimate of a risk —, the main one when the
 * address names none. The planning and the estimate read the structure named (`grid-screen.ts`);
 * the remaining to commit, the main one alone (WF-RAE-0040). The banner of the reading context
 * names the structure read and offers the others of the revision, in the order the server lists
 * them (WF-IHM-0020, WF-REV-0100).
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
}: Omit<ListedStructure, "is_up_to_date" | "is_pruned"> & {
  readonly is_up_to_date?: boolean | null | undefined;
  readonly is_pruned?: boolean | null | undefined;
}): ListedStructure {
  return {
    structure_id,
    label,
    kind,
    is_merged,
    is_up_to_date: is_up_to_date ?? null,
    is_pruned: is_pruned ?? null,
  };
}

/**
 * The structures of a kind that follow one another, in the order the server lists them — the main
 * one, the differentials, the own estimates of the risks —, never reordered: a kind that comes back
 * later starts a run of its own.
 */
export function runsOfKind(
  listed: readonly ListedStructure[],
): { readonly kind: StructureKind; readonly structures: readonly ListedStructure[] }[] {
  const runs: { kind: StructureKind; structures: ListedStructure[] }[] = [];
  for (const structure of listed) {
    const last = runs.at(-1);
    if (last?.kind === structure.kind) {
      last.structures.push(structure);
    } else {
      runs.push({ kind: structure.kind, structures: [structure] });
    }
  }
  return runs;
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
