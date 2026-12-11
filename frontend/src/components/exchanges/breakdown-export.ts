// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the button « Exporter » of a monthly breakdown table holds (US-4270, WF-IHM-0130): the
 * detail of the spending projection and the workload of a project, the aggregated workload of the
 * portfolio. The button is the one of the grids (`ExportMenu`, US-4260), at the same place of the
 * header, with the one format of its table and the parameters of the reading the screen holds —
 * the basis, the date of payment, the sub-project, the node of organisation, the horizon, the
 * filter —, so that the file presents what the screen presents; the worker recomputes it from
 * them, the front computes nothing (WF-ARC-0020).
 *
 * A project's table is offered as the server lists it: the command `export_estimate` of the
 * revision judges both its readings, and a caller who lacks it, who cannot read the table, has no
 * button. The portfolio's has no revision to list it: the screen is read, and the button offered,
 * under the permission of its reading.
 *
 * Pure, and neither server nor client.
 */
import type { components } from "@/api/generated/schema";
import type { CommandOffer } from "@/components/commands/offer";
import type { Revision } from "@/components/context/read-only";
import type { ExportMenuView } from "@/components/shell/header-views";

import { exportOffers } from "./offers";

type ExportReading = components["schemas"]["ExportReading"];
type PortfolioExportRequest = components["schemas"]["PortfolioExportRequest"];

/** What the screen of a project's table holds of the reading it presents. */
export interface BreakdownReading {
  readonly basis: ExportReading["basis"];
  /** The marked revision of the basis `marked_remaining`; the revision read otherwise. */
  readonly markedRevision?: string | undefined;
  /** The date of payment, which only the spending projection takes. */
  readonly paymentDelays?: boolean | undefined;
  /** The sub-project the lines are restricted to, which only the spending projection takes. */
  readonly subproject?: string | undefined;
  /** The node of organisation the roles are restricted to, which only the workload takes. */
  readonly orgNode?: string | undefined;
}

/**
 * The button of the spending projection (`spending_detail`) or of the workload
 * (`workload_detail`) of a project, on the reading the screen holds; `undefined` when the revision
 * does not list the export, the caller being unable to read the table, or when there is no
 * revision.
 */
export function projectBreakdownExportView(
  revision: Revision | undefined,
  kind: "spending_detail" | "workload_detail",
  held: BreakdownReading,
): ExportMenuView | undefined {
  // The offer is the one of the revision read, also on `marked_remaining`: `export_estimate` is
  // the caller's permission on the project, the same for each of its revisions, so the marked one
  // would be judged alike.
  const offer = exportOffers(revision).estimate;
  if (revision === undefined || offer === undefined) {
    return undefined;
  }
  const reading: ExportReading = {
    basis: held.basis,
    ...(held.paymentDelays === true ? { payment_delays: true } : {}),
    ...(held.subproject === undefined ? {} : { subproject_id: held.subproject }),
    ...(held.orgNode === undefined ? {} : { org_node_id: held.orgNode }),
  };
  return {
    menu: {
      projectId: revision.project_id,
      // The marked revision names the re-estimated amounts of its basis (`ExportRequest`).
      revisionId:
        held.basis === "marked_remaining" && held.markedRevision !== undefined
          ? held.markedRevision
          : revision.revision_id,
      reading,
      formats: [{ kind, offer }],
    },
  };
}

/** The offer of the aggregated workload: available to whoever reads it. */
const READABLE: CommandOffer = { is_available: true, missing_conditions: [] };

/**
 * The button of the aggregated workload of the portfolio, on the parameters of the view as the
 * screen read it.
 */
export function portfolioExportView(view: Omit<PortfolioExportRequest, "kind">): ExportMenuView {
  return {
    menu: {
      portfolio: view,
      formats: [{ kind: "portfolio_workload_detail", offer: READABLE }],
    },
  };
}
