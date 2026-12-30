// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the own estimate of a risk or of an amendment, in the page of the planning or of the
 * estimate (US-3140, US-4240): mounted anew for the structure it reads, under what recomposes and
 * updates it (`own-estimate-entry.tsx`) — an own estimate before its entries, an amendment at its
 * opening and before its contractualisation, when it is in arrears and lists `rebase` available
 * (`isStructureLate`) —; any other structure — the main one, an own estimate consumed by its risk —
 * leaves its grid as it is. An amendment merged is wrapped all the same, updated never: the grid is
 * not mounted anew when the merge is read. The structure says what is to do, by the commands it
 * lists (`recompose`, `rebase`) and by those it lists unavailable for the sole reason that it is
 * out of date (`GridScreen.gated`): the front deduces nothing. The commands of the structure
 * (`structure-commands.tsx`), passed as `head`, go above, under the same update, which the
 * contractualisation asks of it.
 *
 * A server component: it reads nothing, and hands the client component its data.
 */
import type { ReactNode } from "react";

import type { ListedStructure } from "@/components/context/structure";
import type { UpdatedFirstReading } from "@/components/grid/whole-readings";

import { OwnEstimateEntry } from "./own-estimate-entry";
import { isStructureLate } from "./structure-late-note";

/** The commands of entry of a structure, as the grid screen lists them. */
type Commands = ReadonlySet<string>;

/** Where the own estimate is. */
export interface OwnEstimateAddress {
  readonly projectId: string;
  readonly revisionId: string;
}

/**
 * Whether an amendment in arrears is updated at its opening, and before its contractualisation: it
 * lists its update available.
 */
function isAmendmentUpdated(structure: ListedStructure, commands: Commands): boolean {
  return structure.kind === "amendment" && isStructureLate(structure) && commands.has("rebase");
}

/**
 * Why a gesture of the grid reads the page anew, if the structure read is updated before it is
 * written — an own estimate in arrears, before its first entry, an amendment in arrears, at its
 * opening —: the update changes what the screen says of the structure (US-5740). An amendment is
 * told apart from an own estimate (`whole-readings.ts`).
 */
export function updatedFirstReading(
  structure: ListedStructure,
  commands: Commands,
  gated: Commands,
): UpdatedFirstReading | undefined {
  if (gated.size === 0 && !isAmendmentUpdated(structure, commands)) {
    return undefined;
  }
  return structure.kind === "amendment" ? "amendmentInArrears" : "updatedFirst";
}

/**
 * Wrap a grid in what the own estimate of a risk or the amendment it reads asks; the grid alone
 * otherwise.
 */
export function OwnEstimateScope({
  structure,
  commands,
  gated,
  revision,
  version,
  head,
  children,
}: {
  /** The structure read. */
  readonly structure: ListedStructure;
  /** The commands the structure lists available. */
  readonly commands: Commands;
  /** The entry commands it lists unavailable for the sole reason that it is out of date. */
  readonly gated: Commands;
  readonly revision: OwnEstimateAddress;
  /** The counter of the structure read (`lock_version`). */
  readonly version: number;
  /** What goes above the grid, under the same update: the commands of the structure. */
  readonly head?: ReactNode;
  readonly children: ReactNode;
}) {
  const amendment = structure.kind === "amendment";
  if (!amendment && (structure.kind !== "risk" || structure.is_merged)) {
    return (
      <>
        {head}
        {children}
      </>
    );
  }
  return (
    <OwnEstimateEntry
      key={structure.structure_id}
      estimate={{
        ...revision,
        structureId: structure.structure_id,
        label: structure.label,
        nature: amendment ? "amendment" : "risk",
      }}
      late={gated.size > 0}
      recompose={commands.has("recompose")}
      update={isAmendmentUpdated(structure, commands)}
      version={version}
      head={head}
    >
      {children}
    </OwnEstimateEntry>
  );
}
