// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading of what depends on the project in its current revision (US-4230), on the server: the
 * structures of the revision (`listCostStructures`), the risks identified (`listRisks`; the own
 * estimates of the risks dismissed are not listed, and without the permission to read the risks
 * none is), and the report of the update of each own estimate out of date whose update is
 * available (`getStructureRebaseReport`), which says whether it signals something. The lines it
 * gives are drawn by `dependents-panel.tsx`.
 */
import "server-only";

import { readRebaseReport } from "@/api/actions/revisions";
import { readEveryPageUnlessRefused } from "@/api/every-page";
import type { components } from "@/api/generated/schema";
import { OPTIONAL_READ_REFUSALS, readOrFail } from "@/api/problem";
import { serverClient } from "@/api/server";

import { type DependentRow, dependentRows, isDependent, needsReport } from "./dependents";

type Report = components["schemas"]["StructureRebaseReport"];

/** Read what depends on the project in its current revision, and show it. */
export async function readDependents(
  projectId: string,
  revisionId: string,
): Promise<DependentRow[]> {
  const client = serverClient();
  const path = { project_id: projectId, revision_id: revisionId };
  const [structures, risks] = await Promise.all([
    readOrFail("listCostStructures", () =>
      client.GET("/projects/{project_id}/revisions/{revision_id}/structures", {
        params: { path },
      }),
    ),
    readEveryPageUnlessRefused("listRisks", OPTIONAL_READ_REFUSALS, (page) =>
      client.GET("/projects/{project_id}/risks", {
        params: {
          path: { project_id: projectId },
          query: { revision_id: revisionId, states: ["identified"], ...page },
        },
      }),
    ),
  ]);
  // A server free to render more than asked is not followed: only the identified ones count.
  const identified =
    risks === undefined
      ? undefined
      : new Set(risks.filter(({ state }) => state === "identified").map(({ risk_id: id }) => id));
  const reports = new Map<string, Report>();
  await Promise.all(
    structures
      .filter((structure) => isDependent(structure, identified) && needsReport(structure))
      .map(async ({ structure_id: id }) => {
        const report = await readRebaseReport(projectId, revisionId, id);
        if (report.kind === "done") {
          reports.set(id, report.data);
        }
      }),
  );
  return dependentRows(structures, identified, reports);
}
