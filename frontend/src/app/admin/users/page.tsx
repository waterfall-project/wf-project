// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The accounts of the installation (FBS-1.1, US-0250), outside any project: a page of the list the
 * server pages, deactivated accounts included — they stay listed, and may be reactivated
 * (WF-ADM-0060) —, each with its access roles and the node it is attached to, named by the server;
 * a dense grid (#514), sorted, searched — on the names and the address —, filtered by origin, by
 * node, by access role, by state and on its audit columns, and paged by the server, as the address
 * asks under the names of the contract (`sort_by`, `sort_order`, `search`, `origins`,
 * `org_node_id`, `access_role_ids`, `without_access_role`, `is_active`, the
 * periods and the authors of the creation and of the last modification — `created_at_from`,
 * `updated_by_user_id`… —, `offset`), any refusal of the API (422) standing for the list, filters
 * kept, a period said at its field, the authors offered those of the page, an account chosen as an
 * author that the page does not offer read by its names (`readChosenAuthors`); the nodes offered in
 * the order of the tree, the roles as `listAccessRoles` gives them — none to a session that may not
 * read them, to which « Sans rôle » is still offered —; the deactivated accounts listed unless the
 * filter of the state says otherwise, `include_inactive` in the address not read (#3076).
 * Every figure as the API gives it: the front sorts, filters and pages nothing. An address that
 * says nothing of the table — neither sort, nor search, nor filter — leads, before anything is
 * read, to the address of the search and the filters the account keeps for it, if it keeps any
 * (`restoredAddress`, WF-IHM-0060). No screen offers to delete an account (WF-ADM-0060); to a
 * session that may modify the accounts, the table is its own entry, « Créer un compte local » at
 * the right of the title of its card, filled (US-0360, #379, US-2100); to another, none. In a card
 * of its own under the table (`IdentitySync`, US-2100), the report of the last reading of the
 * accounts of the identity provider that ended (`getLatestIdentitySync`, US-0370, WF-ADM-0070) —
 * the screen says none has yet when the API finds none (404) — and, to a session that may modify
 * the accounts, the command that asks a new one; then its periodicity (`getIdentitySyncSchedule`,
 * WF-ADM-0070), which that session sets (`IdentitySync`): an installation always has one, but the
 * service, behind the contract until EP-04, does not serve it yet, and a 404 leaves the section out
 * rather than the page. The active nodes of the organisation are read by any session (C-01, #1746).
 * Any other read that the API refuses, or cannot answer, is thrown for the pages of the shell to
 * say.
 */
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { useTranslations } from "next-intl";

import { OPTIONAL_READ_REFUSALS, readOrRefused, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import { UserList } from "@/components/admin/account-lists";
import { IdentitySync } from "@/components/admin/identity-sync";
import { USER_GRID_KEY, USER_SORTS } from "@/components/admin/admin-grids";
import { authorsOf, readAuditFilters, refusedAudit } from "@/components/admin/audit-address";
import {
  ACCESS_ROLES,
  ORG_NODE,
  ORIGINS,
  readAccountState,
  readWithoutRole,
  USER_KEPT,
  USER_ORIGINS,
  USERS_PATH,
  usersQuery,
} from "@/components/admin/user-address";
import { platformOffer } from "@/components/commands/offer";
import { readValues } from "@/components/grid/filters";
import { restoredAddress } from "@/components/grid/kept-address";
import { PendingAddress } from "@/components/grid/pending-address";
import { CONTRACT_ADDRESS, readGridQuery } from "@/components/grid/query";
import { identifierOf } from "@/components/reference/address";
import { FUNCTION_DENSITY, FUNCTION_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { type PageSearchParams, pageSearch, type SearchParameters } from "@/navigation/context";
import { OFFSET_PARAMETER, offsetOf } from "@/navigation/pages";
import { type Account, requestSession } from "@/session/request";

import { screenMetadata } from "../../title";
import { readChosenAuthors } from "../chosen-authors";

/** Title the tab with the function. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("functions.users");
}

/** The title of the screen. */
function UsersHeader() {
  const t = useTranslations("functions");
  return <PageHeader title={t("users")} icon={FUNCTION_ICONS.users} />;
}

/**
 * The nodes of organisation the accounts may be restricted to, in the order of the tree: the active
 * ones, which any session reads (C-01, #1746).
 */
async function readNodes() {
  // Read under `resource_settings.read` (US-3500): without it, no node is offered, and no error.
  const nodes =
    (await readUnlessRefused("listOrgNodes", OPTIONAL_READ_REFUSALS, () =>
      serverClient().GET("/reference/org-nodes"),
    )) ?? [];
  return nodes.map((node) => ({
    id: node.org_node_id,
    code: node.code,
    label: node.label,
    level: node.level,
  }));
}

/**
 * The access roles the accounts may be restricted to, as the server gives them; none when the API
 * does not find them — a session that may not read the roles (WF-ADM-0110).
 */
async function readRoles() {
  const roles = await readUnlessRefused("listAccessRoles", [{ status: 404 }], () =>
    serverClient().GET("/access-roles"),
  );
  return (roles ?? []).map((role) => ({ id: role.access_role_id, label: role.label }));
}

/**
 * Any refusal of the filters of the list (422): it stands for the list, filters kept; a period the
 * server cannot apply — its end before its start — is said at its field.
 */
const LIST_REFUSED = [{ status: 422, code: "VALIDATION_FAILED" }] as const;

/** Whether the attachment is offered: its nodes need `resource_settings.read` (US-3510). */
function mayAttach(session: Account | undefined): boolean {
  return session?.permissions.includes("resource_settings.read") === true;
}

/**
 * The node the address names, for a session that reads the nodes alone: without
 * `resource_settings.read` the filter is not offered, and an address that names one is ignored.
 */
function readOrgNode(search: SearchParameters, attachable: boolean): string | undefined {
  return attachable ? identifierOf(search, ORG_NODE) : undefined;
}

/** Render the accounts of the page the address asks for. */
export default async function UsersPage({
  searchParams,
}: {
  searchParams: Promise<PageSearchParams>;
}) {
  const [search, session] = await Promise.all([
    searchParams.then((asked) => pageSearch(asked)),
    requestSession(),
  ]);
  const preferences = session?.display_preferences?.grids?.[USER_GRID_KEY] ?? undefined;
  // An address that says nothing of the table: the filters kept, before anything is read.
  const restored = restoredAddress(USERS_PATH, search, USER_KEPT, preferences?.filters);
  if (restored !== undefined) {
    redirect(restored);
  }
  const query = readGridQuery(
    search,
    USER_SORTS,
    preferences?.sort,
    CONTRACT_ADDRESS,
    preferences?.page_size,
  );
  const origins = readValues(search, ORIGINS, USER_ORIGINS);
  const attachable = mayAttach(session);
  const orgNode = readOrgNode(search, attachable);
  const active = readAccountState(search);
  const withoutRole = readWithoutRole(search);
  const audit = readAuditFilters(search);
  const editable = platformOffer(session?.permissions, "users") !== undefined;
  const offset = offsetOf(search.get(OFFSET_PARAMETER));
  // The roles the address names among those the server gives: an identifier of none is not asked.
  const roles = await readRoles();
  const accessRoles = readValues(
    search,
    ACCESS_ROLES,
    roles.map((role) => role.id),
  );
  const [read, nodes, report, schedule] = await Promise.all([
    readOrRefused("listUsers", LIST_REFUSED, () =>
      serverClient().GET("/users", {
        params: {
          query: usersQuery({
            query,
            origins,
            orgNode,
            accessRoles,
            withoutRole,
            active,
            audit,
            offset,
          }),
        },
      }),
    ),
    readNodes(),
    // No reading of the accounts has ended yet: the screen says so.
    readUnlessRefused("getLatestIdentitySync", [{ status: 404 }], () =>
      serverClient().GET("/identity-syncs/latest"),
    ),
    // The periodicity: the contract always serves one, the service not yet (EP-04); its 404 leaves
    // the section out, the accounts still listed.
    readUnlessRefused("getIdentitySyncSchedule", [{ status: 404 }], () =>
      serverClient().GET("/identity-sync-schedule"),
    ),
  ]);
  const users =
    read.kind === "read" ? read.data : { items: [], meta: { limit: 0, offset: 0, total: 0 } };
  // Any refusal stands for the list, a period said at its field: never an empty list.
  const refused =
    read.kind === "read" ? undefined : (refusedAudit(read.problem.fields ?? []) ?? {});
  const authors = authorsOf(users.items);
  const named = await readChosenAuthors(audit, authors);
  return (
    <Screen density={FUNCTION_DENSITY.users}>
      {/* The filters, the grid and the pages compose the changes they make to the address. */}
      <PendingAddress kept={USER_KEPT}>
        <UsersHeader />
        <UserList
          users={users.items}
          page={users.meta}
          query={query}
          preferences={preferences}
          origins={origins}
          nodes={nodes}
          orgNode={orgNode}
          roles={roles}
          accessRoles={accessRoles}
          withoutRole={withoutRole}
          active={active}
          audit={{ ...audit, refused, named }}
          authors={authors}
          editable={editable}
          attachable={attachable}
        />
        <IdentitySync report={report} schedule={schedule} startable={editable} />
      </PendingAddress>
    </Screen>
  );
}
