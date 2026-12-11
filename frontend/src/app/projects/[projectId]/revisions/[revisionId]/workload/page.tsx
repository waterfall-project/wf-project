// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The workload of a project (FBS-4.4.4, WF-DEV-0070, US-0240), at the route of its leaf of the
 * estimate (`functions.json`), which the screen of the estimate leads to: the banner of the reading
 * context (WF-IHM-0020); the workload by role and by month as the API computes it
 * (`getProjectWorkload`) on the basis, the marked revision and the node of organisation the
 * address asks — the server filters, the front computes nothing —, the capacity of each role
 * against it in the table of its values, never a ratio of the load to it (#375), and its export as
 * a PNG image (WF-IHM-0130); under it, the detail of the same plan by role and by task, each task
 * leading, for a session that reads the planning, to its row in the planning grid of the revision
 * the basis reads (WF-DEV-0090, `WorkloadDetailSection`). The choice offers the bases the project
 * admits, the marked revisions of the project — every one of them, whatever the server pages
 * (`listRevisions`, `status=marked`, `readEveryPage`, #303) — and the nodes of organisation
 * (`listOrgNodes`).
 *
 * A basis the API refuses — a project without a reference revision (409), a marked revision
 * missing or not marked (422) — is said unavailable, and why, the rest of the screen shown, the
 * detail with the chart. Any other answer follows the rule of the reads (`readOrFail`).
 */
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { readEveryPage } from "@/api/every-page";
import { OPTIONAL_READ_REFUSALS, readOrRefused, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import { ContextBanner } from "@/components/context/context-banner";
import { type ProjectReading, readProjectContext } from "@/components/context/reading";
import { projectBreakdownExportView } from "@/components/exchanges/breakdown-export";
import { LEAF_DENSITY, LEAF_ICONS } from "@/components/shell/function-display";
import { DETAIL_GRID_KEY } from "@/components/workload/detail-rows";
import { planningOf, WorkloadDetailSection } from "@/components/workload/detail-section";
import { PageHeader, Screen } from "@/components/shell/page-header";
import {
  BASIS_REFUSED,
  type WorkloadAsked,
  type WorkloadBasis,
  type WorkloadRead,
  WorkloadSection,
} from "@/components/workload/workload-section";
import type { PageSearchParams, ProjectContext, SearchParameters } from "@/navigation/context";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../../../../title";
import { type GridAddress, gridAddress } from "../grid-screen";
import type { RevisionParams } from "../page";

/** Title the tab with the function, and with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.workload", projectId);
}

/** A revision of the project, as the API reads it. */
type Revision = components["schemas"]["Revision"];

/** The bases of a workload, as the contract names them. */
const BASES: readonly WorkloadBasis[] = [
  "reference_budget",
  "marked_remaining",
  "current_remaining",
];

/** A parameter of the address, `undefined` when it is absent or empty. */
function given(address: SearchParameters, name: string): string | undefined {
  const value = address.get(name);
  return value === null || value === "" ? undefined : value;
}

/**
 * What the address asks of the workload: its basis — the remaining of the revision under way
 * unless it names another —, the marked revision of that basis, the node of organisation.
 */
function workloadAsked(address: SearchParameters): WorkloadAsked {
  const named = address.get("basis");
  return {
    basis: BASES.find((basis) => basis === named) ?? "current_remaining",
    revision: given(address, "workload_revision"),
    orgNode: given(address, "org_node_id"),
  };
}

/**
 * The workload on what the address asks — the marked revision sent only with the basis that takes
 * it, the first marked one when the address names none, the node of organisation the server filters
 * on —; the nodes of organisation and the marked revisions of the project, which the choice offers.
 */
async function readWorkload({ revision }: GridAddress, asked: WorkloadAsked) {
  const client = serverClient();
  const path = { project_id: revision.projectId };
  /** The workload on the marked revision given, which only the basis of a marked revision takes. */
  const readPlan = (chosen: string | undefined) =>
    readOrRefused("getProjectWorkload", BASIS_REFUSED, () =>
      client.GET("/projects/{project_id}/workload", {
        params: {
          path,
          query: {
            basis: asked.basis,
            ...(chosen === undefined ? {} : { revision_id: chosen }),
            ...(asked.orgNode === undefined ? {} : { org_node_id: asked.orgNode }),
          },
        },
      }),
    );
  const readOthers = () =>
    [
      // Read under `resource_settings.read` (US-3500): refused, the filter by node is not offered.
      readUnlessRefused("listOrgNodes", OPTIONAL_READ_REFUSALS, () =>
        client.GET("/reference/org-nodes"),
      ),
      readEveryPage("listRevisions", (page) =>
        client.GET("/projects/{project_id}/revisions", {
          params: { path, query: { status: ["marked"], ...page } },
        }),
      ),
      requestSession(),
    ] as const;
  // The remaining of a marked revision takes one (422 without). Only when the address names none
  // is the first marked revision of the project read — the one the old form sent, and the choice
  // says so — and the plan waits for the list; every other read leaves with the rest.
  const chosenByAddress = asked.basis === "marked_remaining" ? asked.revision : undefined;
  const waitsForMarked = asked.basis === "marked_remaining" && asked.revision === undefined;
  let chosen = chosenByAddress;
  let workload;
  let orgNodes;
  let marked;
  let session;
  if (waitsForMarked) {
    [orgNodes, marked, session] = await Promise.all(readOthers());
    chosen = marked[0]?.revision_id;
    workload = await readPlan(chosen);
  } else {
    [orgNodes, marked, session, workload] = await Promise.all([
      ...readOthers(),
      readPlan(chosenByAddress),
    ]);
  }
  return {
    workload: workload satisfies WorkloadRead,
    orgNodes,
    marked,
    /** The marked revision the plan is read on, which the choice shows. */
    revision: chosen,
    // Whether its tasks lead to the planning, and the settings of the grid of the detail.
    permissions: session?.permissions,
    preferences: session?.display_preferences?.grids?.[DETAIL_GRID_KEY] ?? undefined,
  };
}

/**
 * The bases the project admits (WF-DEV-0070): the budget of the reference, only with a reference
 * revision; the remaining of a marked revision, only when the project has one; the revision under
 * way, always — alone on a project with neither.
 */
function offeredBases(reading: ProjectReading, marked: readonly Revision[]): WorkloadBasis[] {
  return [
    ...(reading.project.reference_revision_id === null ? [] : (["reference_budget"] as const)),
    ...(marked.length === 0 ? [] : (["marked_remaining"] as const)),
    "current_remaining",
  ];
}

/** The head of the screen, its workload, and the detail of the workload the API computed. */
function WorkloadScreen({
  reading,
  read,
  asked,
  context,
}: {
  readonly reading: ProjectReading;
  readonly read: Awaited<ReturnType<typeof readWorkload>>;
  readonly asked: WorkloadAsked;
  readonly context: ProjectContext;
}) {
  const t = useTranslations();
  const { project } = reading;
  return (
    <Screen density={LEAF_DENSITY["FBS-4.4.4"]}>
      <PageHeader
        title={t("functions.workload")}
        icon={LEAF_ICONS["FBS-4.4.4"]}
        views={{
          // A basis the API refuses has no table to export (US-4270).
          exportMenu:
            read.workload.kind === "refused"
              ? undefined
              : projectBreakdownExportView(reading.revision, "workload_detail", {
                  basis: asked.basis,
                  markedRevision: asked.revision,
                  orgNode: asked.orgNode,
                }),
        }}
      />
      <WorkloadSection
        workload={read.workload}
        asked={asked}
        bases={offeredBases(reading, read.marked)}
        marked={read.marked}
        orgNodes={read.orgNodes}
        project={{ label: project.label, code: project.code ?? project.project_id }}
        shown={reading.revision}
      />
      {read.workload.kind === "refused" ? null : (
        <WorkloadDetailSection
          workload={read.workload.data}
          planning={planningOf(read.workload.data, context, read.permissions)}
          preferences={read.preferences}
        />
      )}
    </Screen>
  );
}

/** Render the workload of a project. */
export default async function WorkloadPage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "workload");
  const asked = workloadAsked(at.address);
  const [reading, read] = await Promise.all([
    // The workload takes neither a sub-project nor a date (`getProjectWorkload`): the banner shows
    // no filter, and the figure is dated by its own calculation (#302).
    readProjectContext(at.pathname, at.context, []),
    readWorkload(at, asked),
  ]);
  const shown = { ...asked, revision: read.revision ?? asked.revision };
  if (reading === "not_found") {
    notFound();
  }
  return (
    <>
      <ContextBanner reading={reading} />
      <WorkloadScreen reading={reading} read={read} asked={shown} context={at.context} />
    </>
  );
}
