// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading context of a project, which the address carries (WF-IHM-0010): the project in
 * the path; the revision in the path too for the functions that read in it, and as the
 * parameter `revision_id` for the functions of the project itself, which a project without a
 * revision keeps; the filtered sub-project and the calculation date as parameters — all named
 * as the contract names them. The links between functions carry it on; a cookie of the front
 * keeps the last one, so that a function outside any project leads back to it.
 *
 * Pure: the navigation reads the address, the root layout the cookie; neither keeps a copy
 * of the context elsewhere.
 */
import { isApplicationPath } from "./application-path";
import table from "./functions.json";

/** The parameters of the address that filter what a screen reads, as the contract names them. */
export const CONTEXT_PARAMETERS = ["subproject_id", "as_of"] as const;

/** The value of `subproject_id` that restricts to what belongs to no sub-project (WF-IND-0020). */
export const UNASSIGNED = "unassigned";

/** The parameter that carries the revision on a screen of the project itself. */
export const REVISION_PARAMETER = "revision_id";

/** The parameter that carries the structure a grid reads (`components/context/structure.ts`). */
const STRUCTURE = "structure";

/**
 * The screens that can read the same structure, and so carry it from one to the other (decision of
 * the author of 2026-10-21, #1220): the planning and the estimate. Any other screen reads the main
 * structure, and the link that leads to it does not carry the parameter.
 */
const STRUCTURE_SCREENS: ReadonlySet<string> = new Set(["planning", "estimate"]);

/**
 * Whether the screen a route leads to reads a structure the address names: planning or estimate.
 */
export function readsStructure(route: string): boolean {
  return STRUCTURE_SCREENS.has(route.slice(route.lastIndexOf("/") + 1));
}

/** The parameter that carries the base of a comparison, a marked revision of the project. */
export const BASE_PARAMETER = "base_revision_id";

/**
 * The screens that compare the revision read to a base, and so carry it from one to the other
 * (US-2330, WF-IHM-0010): the planning, the estimate, the remaining to commit.
 */
const BASE_SCREENS: ReadonlySet<string> = new Set(["planning", "estimate", "remaining"]);

/** Whether the screen a route leads to compares to the base the address names. */
export function readsBase(route: string): boolean {
  return BASE_SCREENS.has(route.slice(route.lastIndexOf("/") + 1));
}

/** The cookie of the front that keeps the address of the last project context. */
export const LAST_CONTEXT_COOKIE = "wf_last_project";

// A year: the context of a project outlives a session, as a bookmark would.
const COOKIE_AGE = 60 * 60 * 24 * 365;

// An identifier as the contract writes it (`Uuid`): the API refuses any other, and never `.`, `..`,
// an empty value nor an encoded one is one.
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Whether a value of the address can stand for an identifier the API takes (`Uuid`). */
export function isUuid(value: string): boolean {
  return UUID.test(value);
}

/** A function of the table, as this module reads it: its scope, its route, its leaves. */
interface Routed {
  readonly scope: string;
  readonly route: string;
  readonly leaves?: readonly Routed[];
}

/**
 * The last segment of the routes of the functions of a scope, and of their leaves with a screen
 * of their own: `lifecycle`, `planning`, `workload`…
 */
function screens(scope: string): ReadonlySet<string> {
  const functions = table.groups.flatMap((group): readonly Routed[] => group.functions);
  const routes = functions
    .flatMap((fn) => [fn, ...(fn.leaves ?? [])])
    .filter((fn) => fn.scope === scope)
    .map((fn) => fn.route);
  return new Set(routes.map((route) => route.slice(route.lastIndexOf("/") + 1)));
}

const PROJECT_SCREENS = screens("project");
const REVISION_SCREENS = screens("revision");

/** What a screen of a project reads in: its project and revision, and its filters. */
export interface ProjectContext {
  readonly projectId: string;
  readonly revisionId: string | undefined;
  /** Whether the path names the revision, or the parameter `revision_id` carries it. */
  readonly revisionInPath: boolean;
  /** The filters the address gives, in the order of CONTEXT_PARAMETERS. */
  readonly parameters: URLSearchParams;
  /**
   * The structure the address names, on a screen that reads one (the planning, the estimate): the
   * links to the other of the two carry it, those to any other screen do not (#1220).
   */
  readonly structure?: string | undefined;
  /**
   * The base of a comparison the address names, on a screen that compares (`readsBase`): the links
   * to the two others carry it, those to any other screen do not, and the cookie does not keep it.
   * Any value, as the address gives it: the API says whether it is a marked revision of the
   * project.
   */
  readonly base?: string | undefined;
}

/** What the navigation reads of the address: its search parameters. */
export interface SearchParameters {
  get(name: string): string | null;
}

/**
 * Search parameters that also name themselves, as `URLSearchParams` does: a filter whose parameters
 * are not known beforehand — one text for each column kept from a file (`passthrough[<column>]`) —
 * is found by their names.
 */
export interface NamedSearchParameters extends SearchParameters {
  keys(): Iterable<string>;
}

/**
 * The revision the rest of a path names after its project — `undefined` for none —, or
 * nothing when the path is no screen of a project: the project alone, a function of the
 * project, a revision, a function of a revision.
 */
function followProject(
  tail: readonly string[],
): { revisionId: string | undefined; screen: string | undefined } | undefined {
  const [first, second, third, ...more] = tail;
  if (first === undefined) {
    return { revisionId: undefined, screen: undefined };
  }
  if (second === undefined) {
    return PROJECT_SCREENS.has(first) ? { revisionId: undefined, screen: undefined } : undefined;
  }
  if (first !== "revisions" || !isUuid(second) || more.length > 0) {
    return undefined;
  }
  return third === undefined || REVISION_SCREENS.has(third)
    ? { revisionId: second, screen: third }
    : undefined;
}

/** A parameter of the address, when it has a value. */
function parameter(search: SearchParameters, name: string): string | undefined {
  const value = search.get(name);
  return value === null || value === "" ? undefined : value;
}

/**
 * What the address names of what a screen reads besides its context: the structure on a screen that
 * reads one, the base of a comparison on a screen that compares; nothing on any other screen.
 */
function screenParameters(
  screen: string | undefined,
  search: SearchParameters,
): Pick<ProjectContext, "structure" | "base"> {
  const structure = parameter(search, STRUCTURE);
  const base = parameter(search, BASE_PARAMETER);
  return {
    ...(screen !== undefined &&
    STRUCTURE_SCREENS.has(screen) &&
    structure !== undefined &&
    isUuid(structure)
      ? { structure }
      : {}),
    ...(screen !== undefined && BASE_SCREENS.has(screen) && base !== undefined ? { base } : {}),
  };
}

/**
 * The context of the project an address reads in, or `undefined` outside any project — the
 * list of projects included — or on an address that is no screen of a project.
 */
export function readContext(
  pathname: string,
  search: SearchParameters,
): ProjectContext | undefined {
  const [root, projectId = "", ...tail] = pathname.split("/").slice(1);
  const followed = root === "projects" && isUuid(projectId) ? followProject(tail) : undefined;
  if (followed === undefined) {
    return undefined;
  }
  const parameters = new URLSearchParams();
  for (const name of CONTEXT_PARAMETERS) {
    const value = parameter(search, name);
    if (value !== undefined) {
      parameters.set(name, value);
    }
  }
  const carried = parameter(search, REVISION_PARAMETER);
  return {
    projectId,
    revisionId:
      followed.revisionId ?? (carried !== undefined && isUuid(carried) ? carried : undefined),
    revisionInPath: followed.revisionId !== undefined,
    parameters,
    ...screenParameters(followed.screen, search),
  };
}

/**
 * The search part of an address that carries a context, or nothing: the revision first when
 * the path does not name it, then the filters, then the structure and the base when asked.
 */
export function contextQuery(
  context: ProjectContext,
  carryRevision: boolean,
  carryStructure = false,
  carryBase = false,
): string {
  const query = new URLSearchParams();
  if (carryRevision && context.revisionId !== undefined) {
    query.set(REVISION_PARAMETER, context.revisionId);
  }
  for (const [name, value] of context.parameters) {
    query.set(name, value);
  }
  if (carryStructure && context.structure !== undefined) {
    query.set(STRUCTURE, context.structure);
  }
  if (carryBase && context.base !== undefined) {
    query.set(BASE_PARAMETER, context.base);
  }
  const text = query.toString();
  return text === "" ? "" : `?${text}`;
}

/**
 * The address of the screen a context was read on: its path, and the context it carries — but the
 * base of a comparison, which neither the cookie of the last context nor a screen of the project
 * that leads into a revision keeps (US-2330).
 */
export function contextAddress(pathname: string, context: ProjectContext): string {
  return pathname + contextQuery(context, !context.revisionInPath, true);
}

/** A filter the address of a context may carry: `subproject_id` or `as_of`. */
export type ContextParameter = (typeof CONTEXT_PARAMETERS)[number];

/** The search parameters of a page, as Next hands them to it: a repeated one counts once. */
export type PageSearchParams = Readonly<Record<string, string | readonly string[] | undefined>>;

/** Read the search parameters of a page as the navigation reads those of the browser. */
export function pageSearch(search: PageSearchParams): NamedSearchParameters {
  return {
    get(name) {
      const value = Object.hasOwn(search, name) ? search[name] : undefined;
      const first = typeof value === "string" ? value : value?.[0];
      return first ?? null;
    },
    keys: () => Object.keys(search),
  };
}

/**
 * The search parameters of a page as a query, the first value of each: what a link keeps of them.
 */
export function searchQuery(search: PageSearchParams): URLSearchParams {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(search)) {
    const first = typeof value === "string" ? value : value?.[0];
    if (first !== undefined) {
      query.set(name, first);
    }
  }
  return query;
}

/**
 * The address of the last project context, read from the cookie: `undefined` when there is
 * none, or when the value is not the address of a screen of a project — a cookie is the
 * browser's to change, and the shell only ever leads back into a project. Its path is one of this
 * front as it is written (`isApplicationPath`): the segments alone would let `http:elsewhere/…`
 * through, which a browser resolves to another site (US-5040).
 */
export function rememberedAddress(value: string | undefined): string | undefined {
  if (value === undefined) {
    return undefined;
  }
  const [pathname = "", query = ""] = value.split("?", 2);
  if (!isApplicationPath(pathname)) {
    return undefined;
  }
  const context = readContext(pathname, new URLSearchParams(query));
  return context === undefined ? undefined : contextAddress(pathname, context);
}

/** The cookie that keeps the address of a project context, for `document.cookie`. */
export function contextCookie(address: string): string {
  const value = encodeURIComponent(address);
  return `${LAST_CONTEXT_COOKIE}=${value}; path=/; max-age=${String(COOKIE_AGE)}; samesite=lax`;
}

/**
 * The cookie that forgets the last project context, for `document.cookie`: it is no account's,
 * and signing out leaves nothing of it to the next user of the workstation.
 */
export function forgottenContextCookie(): string {
  return `${LAST_CONTEXT_COOKIE}=; path=/; max-age=0; samesite=lax`;
}
