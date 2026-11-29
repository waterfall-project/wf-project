// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the screens of a project itself share — the project, its settings, its lifecycle: the
 * parameters of their route, the context their address holds, and the reading of it, not found
 * alike for an address that names no project and for a project the API does not find — or does
 * not let the user read, which it answers alike (WF-ADM-0110).
 */
import "server-only";

import { notFound, redirect } from "next/navigation";

import { refusalOf } from "@/api/problem";
import type { Revision } from "@/components/context/read-only";
import {
  type Project,
  type ProjectReading,
  readProjectContext,
  readRevision,
  readRevisions,
} from "@/components/context/reading";
import {
  type PageSearchParams,
  pageSearch,
  contextAddress,
  type ProjectContext,
  readContext,
  searchQuery,
} from "@/navigation/context";

/** The route parameters of a project. */
export interface ProjectParams {
  readonly projectId: string;
}

/** What Next hands a page of a project. */
export interface ProjectPageProps {
  readonly params: Promise<ProjectParams>;
  readonly searchParams: Promise<PageSearchParams>;
}

/** The path of a screen of a project, and the context its address holds. */
export interface ProjectAddress {
  readonly projectId: string;
  readonly pathname: string;
  readonly context: ProjectContext;
  /** The parameters of the address, which a redirection keeps beyond the context (`import`…). */
  readonly search?: PageSearchParams;
}

/**
 * The address of the screen of a project — the project itself, or one of its functions —, or
 * not found before the API is asked anything when it names no project.
 */
export async function projectAddress(
  { params, searchParams }: ProjectPageProps,
  screen?: string,
): Promise<ProjectAddress> {
  const [{ projectId }, search] = await Promise.all([params, searchParams]);
  const pathname = `/projects/${projectId}${screen === undefined ? "" : `/${screen}`}`;
  const context = readContext(pathname, pageSearch(search));
  if (context === undefined) {
    notFound();
  }
  return { projectId, pathname, context, search };
}

/**
 * An address with the parameters of the first one that are not those of the context — the
 * `import` of the screen of the revisions, say — kept, the revision alone being the one lost.
 */
function withOthers(target: string, search: PageSearchParams | undefined): string {
  const [pathname = "", text = ""] = target.split("?", 2);
  const query = new URLSearchParams(text);
  for (const [name, value] of searchQuery(search ?? {})) {
    if (name !== "revision_id" && !query.has(name)) {
      query.set(name, value);
    }
  }
  const kept = query.toString();
  return kept === "" ? pathname : `${pathname}?${kept}`;
}

/**
 * The reading of a screen of a project, which its banner shows; not found as the others. The
 * screens of the project itself read neither a sub-project nor a date: their banner shows no
 * filter, though the address carries them on (#302).
 *
 * A revision the address names as a parameter that the API does not find — an abandoned one — is
 * no reason to say the project not found (FPL-07, #4458): when the project itself is read, the
 * screen of the project, which reads in no revision, leads to its own address without the
 * parameter. The screen of a revision, whose path names it, stays not found.
 */
export async function readProjectScreen(address: ProjectAddress): Promise<ProjectReading> {
  const read = await readProjectContext(address.pathname, address.context, []);
  if (read !== "not_found") {
    return read;
  }
  const { context, pathname } = address;
  if (context.revisionId !== undefined && !context.revisionInPath) {
    const lost = { ...context, revisionId: undefined };
    if ((await readProjectContext(pathname, lost, [])) !== "not_found") {
      redirect(withOthers(contextAddress(pathname, lost), address.search));
    }
  }
  notFound();
}

/**
 * The revision in progress of a project, which « Engendrer le planning » reads; none for a project
 * without one, for one the API does not find, and for an API out of reach. A 503 that names a
 * component of the platform throws `ComponentUnavailable`, and any other refusal throws
 * `UnexpectedAnswer`, as the reading of the context does: a 5xx never hides the offer in silence.
 */
export async function readCurrentRevision(project: Project): Promise<Revision | undefined> {
  if (project.current_revision_id == null) {
    return undefined;
  }
  const answer = await readRevision(project.project_id, project.current_revision_id);
  if (answer === undefined || answer.response.status === 404) {
    return undefined;
  }
  if (!answer.response.ok) {
    throw refusalOf("getRevision", answer.response.status, answer.error);
  }
  return answer.data;
}

/**
 * Every revision of a project, for a screen that lists them — the page of the project, the
 * revisions —: the same read as the banner's, once per request (`readRevisions`), not found when the
 * API does not find them.
 */
export async function listProjectRevisions(projectId: string): Promise<readonly Revision[]> {
  return (await readRevisions(projectId)) ?? notFound();
}
