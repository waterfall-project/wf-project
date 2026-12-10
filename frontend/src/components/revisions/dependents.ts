// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What depends on the project in its current revision (US-4230, WF-REV-0110, WF-REV-0050,
 * WF-RIS-0070): the amendments not merged, and the own estimate of each risk identified, each with
 * the state the server says (`is_up_to_date`, `is_pruned`), the instant since which it is out of
 * date (`out_of_date_since`) — null for a structure out of date before the date was kept, for an
 * own estimate that an update of the rate of a category put out of date alone, and for one
 * re-established after its deletion, which the screen says out of date without a date (#6097) —,
 * what that state prevents, and the commands the structure lists. The front deduces none of it but
 * by the word of the structure and, for an own estimate out of date, of the report of its update
 * (`signals`).
 *
 * Pure: the screen reads, this decides what it shows.
 */
import type { components } from "@/api/generated/schema";
import { type CommandOffer, findOffer } from "@/components/commands/offer";

import { signals } from "./rebase-signals";

type CostStructure = components["schemas"]["CostStructure"];
type Report = components["schemas"]["StructureRebaseReport"];

/**
 * How a structure stands: up to date, out of date, reduced to what it designates, or unstated when
 * the service does not say whether it is up to date (the front deduces no state).
 */
export type DependentState = "upToDate" | "outOfDate" | "pruned" | "unstated";

/**
 * What an out of date structure prevents: the contract of an amendment, the marking; or `unknown`
 * for an own estimate whose report of update could not be read, so that what it prevents could not
 * be determined.
 */
export type Prevents = "contract" | "marking" | "unknown";

/** A line of the panel. */
export interface DependentRow {
  readonly structureId: string;
  readonly label: string;
  readonly nature: "amendment" | "risk";
  readonly state: DependentState;
  /** The instant since which the structure is out of date; null when none is kept. */
  readonly since: string | null;
  readonly prevents: Prevents | undefined;
  /** The update, as the structure lists it; only on a structure out of date. */
  readonly rebase: CommandOffer | undefined;
  /** The recomposition, as the structure lists it; only on a structure pruned. */
  readonly recompose: CommandOffer | undefined;
}

/**
 * Whether a structure is a line of the panel: an amendment not merged, or the own estimate, not
 * consumed, of a risk identified — `identified` holds their identifiers, and the own estimates of
 * the risks dismissed are not listed (WF-RIS-0070); none when the risks are not readable.
 */
export function isDependent(
  structure: CostStructure,
  identified: ReadonlySet<string> | undefined,
): boolean {
  if (structure.is_merged) {
    return false;
  }
  if (structure.kind === "amendment") {
    return true;
  }
  return (
    structure.kind === "risk" &&
    structure.risk_id != null &&
    identified?.has(structure.risk_id) === true
  );
}

/** How a structure of the panel stands. */
export function stateOf(structure: CostStructure): DependentState {
  if (structure.is_pruned === true) {
    return "pruned";
  }
  if (structure.is_up_to_date === true) {
    return "upToDate";
  }
  return structure.is_up_to_date === false ? "outOfDate" : "unstated";
}

/**
 * Whether the report of the update of a structure is to be read: an own estimate out of date whose
 * update is listed available, which is where a report is served.
 */
export function needsReport(structure: CostStructure): boolean {
  return (
    structure.kind === "risk" &&
    stateOf(structure) === "outOfDate" &&
    findOffer(structure.available_commands, "rebase") !== undefined
  );
}

/** The lines of the panel, in the order the server lists the structures. */
export function dependentRows(
  structures: readonly CostStructure[],
  identified: ReadonlySet<string> | undefined,
  reports: ReadonlyMap<string, Report>,
): DependentRow[] {
  return structures
    .filter((structure) => isDependent(structure, identified))
    .map((structure) => {
      const state = stateOf(structure);
      const nature = structure.kind === "amendment" ? "amendment" : "risk";
      const report = reports.get(structure.structure_id);
      let prevents: Prevents | undefined;
      if (state === "outOfDate" && nature === "amendment") {
        prevents = "contract";
      } else if (state === "outOfDate" && report === undefined) {
        // The report could not be had (no update listed, or unreadable): not said, not hidden.
        prevents = "unknown";
      } else if (state === "outOfDate" && report !== undefined && signals(report)) {
        prevents = "marking";
      }
      return {
        structureId: structure.structure_id,
        label: structure.label,
        nature,
        state,
        since: state === "outOfDate" ? (structure.out_of_date_since ?? null) : null,
        prevents,
        rebase:
          state === "outOfDate" ? findOffer(structure.available_commands, "rebase") : undefined,
        recompose:
          state === "pruned" ? findOffer(structure.available_commands, "recompose") : undefined,
      };
    });
}
