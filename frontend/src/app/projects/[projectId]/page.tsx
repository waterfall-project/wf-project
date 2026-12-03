// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A project (US-0210, US-0720), second step of the witness path (US-0080). Once the project has a
 * revision, its screen is a way: the server leads to the revision the user works on — the one in
 * progress, else the reference, else the last one marked —, the reading context of the address and
 * its filters carried on (WF-IHM-0010); to the revisions, when that revision cannot be read by the
 * session, or when the project has revisions but none of those (the import the address names, if
 * any, carried on). A report of an import the address names (`import`) follows to the screen of
 * the exchanges of that revision, which shows it — unless it is the import that creates the first
 * revision, which stays here.
 *
 * A session that may not list the revisions — it reads none of the revisions, the planning, the
 * estimate nor the remaining — is led to the first function of the project it reads, in the order
 * of the table (US-3520): the settings, a function of the revision in progress or of reference, the
 * lifecycle.
 *
 * A project without a revision keeps its screen: the banner of its reading context (WF-IHM-0020),
 * its label, what it is — its code, its state, and its order and its description when the service
 * serves them, which it does to a session that reads the settings of the project —, the start of
 * its planning and the imports the project offers: an import creates the revision it applies to
 * (WF-INTF-0090, #332), its report shown above them, applied or abandoned there. A project the API
 * does not find is not found, as at the other screens of a project. Nothing is offered to modify
 * it: its form belongs to the epic of its domain.
 */
import { FolderOpen } from "lucide-react";
import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";

import type { components } from "@/api/generated/schema";
import { ContextBanner } from "@/components/context/context-banner";
import type { Revision } from "@/components/context/read-only";
import {
  type Project,
  type ProjectReading,
  readRevision,
  readRevisions,
} from "@/components/context/reading";
import { PurgedImport } from "@/components/exchanges/import-list";
import { ImportPart } from "@/components/exchanges/import-part";
import { readMappingGap } from "@/components/exchanges/mapping-gap";
import { ImportReport } from "@/components/exchanges/import-report";
import { IMPORT_PARAMETER, importOffers } from "@/components/exchanges/offers";
import {
  endedImport,
  namedImport,
  readEntry,
  readShownImport,
  type ShownImport,
} from "@/components/exchanges/shown-import";
import { createsFirstRevision, openedRevision } from "@/components/projects/opened-revision";
import { ProjectFacts } from "@/components/projects/project-facts";
import { ProjectStart } from "@/components/projects/project-start";
import { startOffers } from "@/components/projects/start-offers";
import { PageHeader, Screen } from "@/components/shell/page-header";
import {
  contextAddress,
  contextQuery,
  pageSearch,
  type ProjectContext,
} from "@/navigation/context";
import { functionHref, functionOf, projectFunctionsRead } from "@/navigation/functions";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../title";
import {
  type ProjectAddress,
  type ProjectPageProps,
  type ProjectParams,
  projectAddress,
  readProjectScreen,
} from "./screen";

type PermissionCode = components["schemas"]["PermissionCode"];

/** Title the tab with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<ProjectParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("app.projectScreen", projectId);
}

/**
 * Lead from the screen of a project to its revision, or to the revisions when the session may not
 * read it, the filters of the address kept; the report of an import the address names goes to the
 * exchanges of the revision, unless the import is the one that creates the first. Returns only
 * for that import: the screen stays.
 */
async function leadTo(
  revisionId: string,
  context: ProjectContext,
  shown: ShownImport,
): Promise<void> {
  const projectPath = `/projects/${context.projectId}`;
  const answer = await readRevision(context.projectId, revisionId);
  // A read the session may not make answers 404 (WF-ADM-0110): the contract lists no 403.
  if (answer?.response.status === 404) {
    redirect(withImport(`${projectPath}/revisions${contextQuery(context, false)}`, shown));
  }
  const inRevision = { ...context, revisionId, revisionInPath: true };
  const entry = readEntry(shown);
  if (shown.kind === "none") {
    redirect(contextAddress(`${projectPath}/revisions/${revisionId}`, inRevision));
  }
  // An import gone is told by the list of the imports, which the exchanges of the revision hold.
  if (entry === undefined || !createsFirstRevision(entry)) {
    const exchanges = contextAddress(
      `${projectPath}/revisions/${revisionId}/exchanges`,
      inRevision,
    );
    redirect(withImport(exchanges, shown));
  }
}

/** The address, the report of the import the address names carried on, if it names one. */
function withImport(address: string, shown: ShownImport): string {
  const named = namedImport(shown);
  if (named === undefined) {
    return address;
  }
  const separator = address.includes("?") ? "&" : "?";
  return `${address}${separator}${IMPORT_PARAMETER}=${encodeURIComponent(named)}`;
}

/**
 * Lead a session that may not list the revisions to the first function of the project it reads, in
 * the order of the table (US-3520): a function of the project itself by its address, a function of
 * a revision in the one the project works on — the one in progress, else the reference — when it
 * has one, the next function else. A session that reads none that leads anywhere finds the project
 * not found, as an object it may not read (WF-ADM-0110).
 */
function leadToFirstFunction(
  project: Project,
  context: ProjectContext,
  permissions: readonly PermissionCode[],
): never {
  const revisionId = project.current_revision_id ?? project.reference_revision_id ?? undefined;
  for (const fn of projectFunctionsRead(permissions)) {
    const href = functionHref(
      fn,
      fn.scope === "revision" ? { ...context, revisionId, revisionInPath: true } : context,
    );
    if (href !== undefined) {
      redirect(href);
    }
  }
  notFound();
}

/**
 * The revisions the screen of a project goes on with — none for a project that has none —, or the
 * way out of it: to the first function the session reads when it may not list the revisions (the
 * service refuses them, 404, to a session that reads none of the revisions, the planning, the
 * estimate nor the remaining, US-3520) or when it lists them without reading any function of a
 * revision (the revision would lead to a planning it may not read), to the revision the project
 * opens on, or to the revisions.
 */
async function leadAway(
  address: ProjectAddress,
  read: ProjectReading,
  listed: readonly Revision[] | undefined,
  permissions: readonly PermissionCode[],
  shown: ShownImport,
): Promise<readonly Revision[]> {
  // A session that reads no function of a revision has no revision to be led to — the revision
  // would lead to a planning it may not read: the first function of the table it reads, whether
  // or not the revisions are listed to it.
  const readsARevision = projectFunctionsRead(permissions).some((fn) => fn.scope === "revision");
  const revisions =
    listed === undefined || !readsARevision
      ? leadToFirstFunction(read.project, read.context, permissions)
      : listed;
  const opened = openedRevision(read.project, revisions);
  if (opened !== undefined) {
    await leadTo(opened, read.context, shown);
  } else if (revisions.length > 0) {
    // Revisions, but none in progress, of reference or marked: the way is their list.
    redirect(
      withImport(contextAddress(`/projects/${address.projectId}/revisions`, read.context), shown),
    );
  }
  return revisions;
}

/** Render a project without a revision, what it is and what starts it; lead to a revision else. */
export default async function ProjectPage(props: ProjectPageProps) {
  const [address, search] = await Promise.all([projectAddress(props), props.searchParams]);
  const [listed, read, session, shown] = await Promise.all([
    // The same read as the banner's, once per request.
    readRevisions(address.projectId),
    readProjectScreen(address),
    requestSession(),
    readShownImport(address.projectId, pageSearch(search)),
  ]);
  const permissions = session?.permissions ?? [];
  const revisions = await leadAway(address, read, listed, permissions, shown);
  const entry = readEntry(shown);
  const offers = importOffers(read.project);
  // Only a project without a revision shows its imports here.
  const gap = revisions.length === 0 ? await readMappingGap(offers, permissions) : undefined;
  // The address of the screen without a report, its context kept.
  const start = contextAddress(address.pathname, read.context);
  // The start of the planning: read at the server, from the revision in progress, which the list
  // of the revisions carries whole (WF-PRJ-0030).
  const current = read.project.current_revision_id ?? undefined;
  const startable = startOffers(
    read.project,
    revisions.find((listed) => listed.revision_id === read.project.current_revision_id),
  );
  // The settings are led to only for a session that reads them, as the navigation offers them.
  const breakdown = permissions.includes("project_settings.read")
    ? functionHref(functionOf("project_settings"), read.context)
    : undefined;
  const planning =
    current === undefined
      ? undefined
      : functionHref(functionOf("planning"), {
          ...read.context,
          revisionId: current,
          revisionInPath: true,
        });
  return (
    <>
      <ContextBanner reading={read} />
      <Screen density="dense">
        <PageHeader title={read.project.label} icon={FolderOpen} />
        <ProjectFacts project={read.project} />
        {startable === undefined || breakdown === undefined ? null : (
          <ProjectStart
            projectId={address.projectId}
            offers={startable}
            breakdownHref={`${breakdown}${breakdown.includes("?") ? "&" : "?"}start=skeleton`}
            start={start}
            ended={endedImport(shown)}
          />
        )}
        {entry === undefined ? null : (
          <ImportReport
            key={entry.import_id}
            projectId={address.projectId}
            entry={entry}
            start={start}
            then={entry.kind === "ms_project_schedule" ? planning : undefined}
          />
        )}
        {shown.kind === "purged" ? <PurgedImport /> : null}
        {revisions.length === 0 ? (
          <ImportPart projectId={address.projectId} offers={offers} start={start} gap={gap} />
        ) : null}
      </Screen>
    </>
  );
}
