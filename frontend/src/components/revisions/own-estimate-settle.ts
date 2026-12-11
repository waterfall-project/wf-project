// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What settles the update of a structure in arrears that lists `rebase` available — the own
 * estimate of a risk (US-3140, WF-RIS-0070), an amendment (US-4240, WF-REV-0110): the report of the
 * update is read (`getStructureRebaseReport`); it signals nothing, the update is applied
 * (`rebaseCostStructure`) without a question; it keeps a value against the project, or is refused,
 * it is handed back to be presented — to confirm, or to correct. The one reading of the report,
 * shared by the entries of the grids and the opening of an amendment (`own-estimate-entry.tsx`), by
 * the commands of a risk, « Réexaminer » and « Déclarer survenu » (`risks/own-estimate-first.tsx`),
 * and by the contractualisation of an amendment (`merge-amendment-command.tsx`): the front decides
 * none of it but by the word of the report (`signals`).
 *
 * The update applied without a question is the very request the user confirms otherwise — the
 * same operation, the same two counters read, under the same session. The service records no
 * update in the audit log, whether applied here or confirmed (#6206). It is not undoable
 * (WF-IHM-0110).
 */
"use client";

import { readRebaseReport, rebaseStructure } from "@/api/actions/revisions";
import type { Outcome } from "@/api/problem";

import { type Report, signals } from "./rebase-report";

/** What an action that gives nothing back answered, when it did not give it. */
export type Refused = Exclude<Outcome<never>, { readonly kind: "done" }>;

/** The update applied without a question, and the counter the structure moved on to. */
export interface Updated {
  readonly kind: "updated";
  readonly structureLockVersion: number;
}

/** What settling the update came to: applied, to present with the report it read, or refused. */
export type Settled =
  | Updated
  | { readonly kind: "presented"; readonly report: Report }
  | { readonly kind: "failed"; readonly outcome: Refused };

/** Read the report of the update of a structure, and apply it when it signals nothing. */
export async function settleStructure(
  projectId: string,
  revisionId: string,
  structureId: string,
): Promise<Settled> {
  const report = await readRebaseReport(projectId, revisionId, structureId);
  if (report.kind !== "done") {
    return { kind: "failed", outcome: report };
  }
  if (signals(report.data)) {
    return { kind: "presented", report: report.data };
  }
  const rebased = await rebaseStructure(projectId, revisionId, structureId, {
    mainStructureLockVersion: report.data.main_structure_lock_version,
    structureLockVersion: report.data.structure_lock_version,
  });
  if (rebased.kind !== "done") {
    return { kind: "failed", outcome: rebased };
  }
  return { kind: "updated", structureLockVersion: rebased.data.lock_version };
}

/**
 * Whether the update was refused for the structure being up to date already
 * (`structure_out_of_date`): another update — the user's elsewhere, another session's — came first,
 * and there is nothing left to update.
 */
export function upToDateAlready(outcome: Refused): boolean {
  return (
    outcome.kind !== "unreachable" &&
    outcome.problem.code === "STATE_FORBIDS_OPERATION" &&
    outcome.problem.params?.missing_condition === "structure_out_of_date"
  );
}
