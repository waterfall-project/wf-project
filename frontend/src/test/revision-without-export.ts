// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The revision of a caller who lacks `export_estimate`, for the pages of the monthly breakdown
 * tables: the contract has no example of one — every example of `getRevision` lists the command —,
 * so the answer of the fake back is the example served, the command left out of the offers of the
 * revision. It stays an answer of the contract: a revision whose `available_commands` do not list
 * the command, as for a caller who cannot read the table.
 */
import type { components } from "@/api/generated/schema";

import { type FakeClient, reshaped } from "./fixtures";

type Revision = components["schemas"]["Revision"];

/** Serve the revision the fake back already serves, without the command `export_estimate`. */
export function withoutExportEstimate(client: FakeClient): void {
  reshaped(client, "GET /projects/{project_id}/revisions/{revision_id}", (body) => {
    const revision = body as Revision;
    return {
      ...revision,
      available_commands: revision.available_commands.filter(
        (offer) => offer.command !== "export_estimate",
      ),
    };
  });
}
