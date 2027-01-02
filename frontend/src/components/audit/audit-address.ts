// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The filters of the journal of audit (FBS-1.5, WF-SEC-0030), as the address carries them, under
 * the names of the contract (`listAuditEvents`): the period — `from` included, `to` excluded, two
 * instants —, the author (`user_id`), whether an account or the platform acted (`actor_kind`), the
 * client of the contract through which the author acted (`client`), the actions (`actions`, a
 * list), the project (`project_id`), the nature and the identifier of the
 * object (`object_kind`, `object_id`) — the history of one object —, and the correlation of the
 * request that produced the inscriptions (`correlation_id`, WF-OBS-0020); with the search of the
 * grid on the label of the object (`search`) and its sort (`sort_by`, `sort_order`). The page reads
 * them and asks the API with them; a filter chosen only changes the address, back to the first
 * page. The server filters and sorts, never the front (WF-ARC-0020).
 *
 * Pure, and neither server nor client: the page reads, the filters write.
 */
import type { components, operations } from "@/api/generated/schema";
import { readValues } from "@/components/grid/filters";
import { isInstant } from "@/components/grid/period";
import {
  CONTRACT_ADDRESS,
  type GridQuery,
  limited,
  OFFSET,
  pagedList,
  SEARCH,
} from "@/components/grid/query";
import { isUuid, type SearchParameters } from "@/navigation/context";
import type { PagedList } from "@/navigation/pages";

/** An action the journal records, as the contract names it. */
export type AuditAction = components["schemas"]["AuditAction"];

/** Who acted: an account, or the platform. */
export type AuditActorKind = components["schemas"]["AuditActorKind"];

/** The nature of the object of an inscription. */
export type AuditObjectKind = components["schemas"]["AuditObjectKind"];

/** What the page asks `listAuditEvents`, besides nothing: the query of the contract. */
export type AuditQuery = NonNullable<operations["listAuditEvents"]["parameters"]["query"]>;

/** A column of the contract the server sorts the journal by. */
export type AuditSort = NonNullable<AuditQuery["sort_by"]>;

/** The parameters of the address, as the contract names them. */
export const FROM = "from";
export const TO = "to";
export const USER = "user_id";
export const ACTOR_KIND = "actor_kind";
export const CLIENT = "client";
export const ACTIONS = "actions";
export const PROJECT = "project_id";
export const OBJECT_KIND = "object_kind";
export const OBJECT = "object_id";
export const CORRELATION = "correlation_id";

/** The parameter of the page of the journal, which every filter takes back to its first. */
export const AUDIT_PAGE = OFFSET;

/** The journal, its sort and every filter of it. */
export const AUDIT_LIST: PagedList = pagedList(
  CONTRACT_ADDRESS,
  FROM,
  TO,
  USER,
  ACTOR_KIND,
  CLIENT,
  ACTIONS,
  PROJECT,
  OBJECT_KIND,
  OBJECT,
  CORRELATION,
);

/**
 * Each value of an enumeration of the contract, in its order: a record typed on the enumeration, so
 * that a value the contract adds is a fault of typing until it is listed here.
 */
const EVERY_ACTION: Readonly<Record<AuditAction, null>> = {
  project_create: null,
  revision_mark: null,
  revision_abandon: null,
  reference_designate: null,
  structure_merge: null,
  structure_abandon: null,
  risk_occurrence: null,
  project_exit: null,
  project_manager_add: null,
  project_manager_remove: null,
  project_manager_change: null,
  cost_line_exclude: null,
  cost_line_reinstate: null,
  import_apply: null,
  user_create: null,
  user_update: null,
  user_deactivate: null,
  user_reactivate: null,
  user_anonymize: null,
  password_link_create: null,
  access_role_create: null,
  access_role_update: null,
  access_role_delete: null,
  user_access_roles_set: null,
  backup: null,
  restore: null,
};
const EVERY_ACTOR_KIND: Readonly<Record<AuditActorKind, null>> = { user: null, platform: null };
const EVERY_OBJECT_KIND: Readonly<Record<AuditObjectKind, null>> = {
  project: null,
  revision: null,
  cost_structure: null,
  risk: null,
  contributor: null,
  cost_line: null,
  import: null,
  user: null,
  access_role: null,
  backup: null,
  external_backup_upload: null,
};

/** The actions of the contract, in its order: that of WF-SEC-0030. */
export const AUDIT_ACTIONS = Object.keys(EVERY_ACTION) as readonly AuditAction[];

/** The authors of the contract, in its order. */
export const ACTOR_KINDS = Object.keys(EVERY_ACTOR_KIND) as readonly AuditActorKind[];

/** The natures of the objects of the contract, in its order. */
export const OBJECT_KINDS = Object.keys(EVERY_OBJECT_KIND) as readonly AuditObjectKind[];

/** The filters of the journal the address asks, each as the contract takes it, or none. */
export interface AuditFilters {
  readonly from: string | undefined;
  readonly to: string | undefined;
  readonly user: string | undefined;
  /** The authors the address names: none, or both, is every author. */
  readonly actorKinds: readonly AuditActorKind[];
  /** The client of the contract the address names, by its identifier. */
  readonly client: string | undefined;
  /** The actions the address names, in the order of the contract: none is every action. */
  readonly actions: readonly AuditAction[];
  readonly project: string | undefined;
  readonly objectKind: AuditObjectKind | undefined;
  readonly object: string | undefined;
  /** The correlation of the request whose inscriptions the address asks. */
  readonly correlation: string | undefined;
}

/** A correlation as the contract writes it: the API refuses any other. */
const CORRELATION_FORM = "[A-Za-z0-9._\\-]{1,64}";

/** A correlation as the contract writes it, checked in the address. */
const CORRELATION_ID = new RegExp(`^${CORRELATION_FORM}$`);

/**
 * A correlation as a field takes it (`pattern`, anchored by the browser, written for its flag `v`):
 * that of the contract, blanks around it tolerated — a correlation pasted —, the field trimming it
 * before it is sent.
 */
export const CORRELATION_PATTERN = `\\s*${CORRELATION_FORM}\\s*`;

/** An identifier the address names under a parameter, if the API may take it. */
function uuidOf(search: SearchParameters, name: string): string | undefined {
  const value = search.get(name);
  return value !== null && isUuid(value) ? value : undefined;
}

/** The longest identifier of a client the contract takes. */
const CLIENT_LENGTH = 255;

/**
 * Whether the query of the contract may name a client: its values being written apart by commas
 * (`explode: false`), an identifier that contains one would be read as two others.
 */
export function namesClient(identifier: string): boolean {
  return identifier !== "" && identifier.length <= CLIENT_LENGTH && !identifier.includes(",");
}

/** An instant the address names under a parameter, if the API may take it. */
function instantOf(search: SearchParameters, name: string): string | undefined {
  const value = search.get(name);
  return value !== null && isInstant(value) ? value : undefined;
}

/**
 * Read the filters the address asks of the journal: what the contract would refuse — an instant
 * that is none, an identifier no server knows, a value of no enumeration — is not asked.
 */
export function readAuditFilters(search: SearchParameters): AuditFilters {
  const kind = search.get(OBJECT_KIND);
  const correlation = search.get(CORRELATION);
  const client = search.get(CLIENT);
  return {
    from: instantOf(search, FROM),
    to: instantOf(search, TO),
    user: uuidOf(search, USER),
    actorKinds: readValues(search, ACTOR_KIND, ACTOR_KINDS),
    client: client !== null && namesClient(client) ? client : undefined,
    actions: readValues(search, ACTIONS, AUDIT_ACTIONS),
    project: uuidOf(search, PROJECT),
    objectKind: OBJECT_KINDS.find((each) => each === kind),
    object: uuidOf(search, OBJECT),
    correlation: correlation !== null && CORRELATION_ID.test(correlation) ? correlation : undefined,
  };
}

/**
 * Whether the filters or the search narrow the journal: an empty journal so narrowed is no empty
 * journal.
 */
export function narrows(filters: AuditFilters, search: string | undefined): boolean {
  return (
    search !== undefined ||
    filters.from !== undefined ||
    filters.to !== undefined ||
    filters.user !== undefined ||
    filters.actorKinds.length === 1 ||
    filters.client !== undefined ||
    filters.actions.length > 0 ||
    filters.project !== undefined ||
    filters.objectKind !== undefined ||
    filters.object !== undefined ||
    filters.correlation !== undefined
  );
}

/** What the query asks of who acted: an account, its kind — one, not both —, and its client. */
function authorQuery({ user, actorKinds, client }: AuditFilters): AuditQuery {
  const [actorKind, other] = actorKinds;
  return {
    ...(user === undefined ? {} : { user_id: user }),
    ...(actorKind === undefined || other !== undefined ? {} : { actor_kind: actorKind }),
    ...(client === undefined ? {} : { client: [client] }),
  };
}

/**
 * The query of the contract for the filters, the search and the sort of the grid, and the page:
 * only what narrows is sent — one author kind, not both —, the server's defaults standing for the
 * rest: the first page, and, the sort lifted, the most recent first.
 */
export function auditQuery(
  filters: AuditFilters,
  grid: GridQuery<AuditSort>,
  offset: number | undefined,
): AuditQuery {
  return {
    ...(offset === undefined ? {} : { offset }),
    ...(grid.search === undefined ? {} : { search: grid.search }),
    ...limited(grid),
    ...(filters.from === undefined ? {} : { from: filters.from }),
    ...(filters.to === undefined ? {} : { to: filters.to }),
    ...authorQuery(filters),
    ...(filters.actions.length === 0 ? {} : { actions: [...filters.actions] }),
    ...(filters.project === undefined ? {} : { project_id: filters.project }),
    ...(filters.objectKind === undefined ? {} : { object_kind: filters.objectKind }),
    ...(filters.object === undefined ? {} : { object_id: filters.object }),
    ...(filters.correlation === undefined ? {} : { correlation_id: filters.correlation }),
    ...(grid.sort === undefined ? {} : { sort_by: grid.sort.column, sort_order: grid.sort.order }),
  };
}

/**
 * The address of the same screen with some filters set — or lifted, for none —, the rest of its
 * query kept, back to the first page of the journal.
 */
export function auditHref(
  pathname: string,
  query: URLSearchParams,
  changes: Readonly<Record<string, string | undefined>>,
): string {
  const next = new URLSearchParams(query);
  next.delete(AUDIT_PAGE);
  for (const [name, value] of Object.entries(changes)) {
    if (value === undefined || value === "") {
      next.delete(name);
    } else {
      next.set(name, value);
    }
  }
  const text = next.toString();
  return text === "" ? pathname : `${pathname}?${text}`;
}

/**
 * Every filter of the journal, and its search: what the history of an object or a request lifts.
 */
const EVERY_FILTER = [
  FROM,
  TO,
  USER,
  ACTOR_KIND,
  CLIENT,
  ACTIONS,
  PROJECT,
  OBJECT_KIND,
  OBJECT,
  CORRELATION,
  SEARCH,
] as const;

/**
 * The address of the journal filtered on some filters alone, every other filter and the search
 * lifted, its sort kept, back to its first page.
 */
function aloneHref(
  pathname: string,
  query: URLSearchParams,
  alone: Readonly<Record<string, string>>,
): string {
  const lifted = Object.fromEntries(EVERY_FILTER.map((name) => [name, undefined]));
  return auditHref(pathname, query, { ...lifted, ...alone });
}

/**
 * The address of the history of an object: the journal filtered on its nature and its identifier
 * alone — its whole history, whoever acted, whatever the action, the project, the period, the
 * correlation or the label it bore (decision of the review of EP-02/L41e) —, its sort kept, back to
 * its first page.
 */
export function historyHref(
  pathname: string,
  query: URLSearchParams,
  object: { readonly kind: AuditObjectKind; readonly object_id: string },
): string {
  return aloneHref(pathname, query, { [OBJECT_KIND]: object.kind, [OBJECT]: object.object_id });
}

/**
 * The address of the inscriptions of one request — and of the background task it set off, under
 * the same correlation (WF-OBS-0020) —: the journal filtered on their correlation alone, as the
 * history of an object is, its sort kept, back to its first page.
 */
export function correlationHref(
  pathname: string,
  query: URLSearchParams,
  correlation: string,
): string {
  return aloneHref(pathname, query, { [CORRELATION]: correlation });
}
