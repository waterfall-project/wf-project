// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The accounts and the access roles (FBS-1.1, FBS-1.2, US-0250), each a dense grid under its title
 * (#514, #515), in the order the server gave them: each account with its origin, its access roles
 * and the node it is attached to — named as the server resolves them — and whether it is active, a
 * deactivated one staying listed unless a state is chosen (WF-ADM-0050, WF-ADM-0060), filtered by
 * origin, by node, by access role, by state and on its audit columns, a page of the list the server
 * pages, and, for a session that may modify them, the table its own entry (`user-commands.tsx`);
 * each access role, predefined or composed, with how many accounts hold it (WF-ADM-0010,
 * WF-ADM-0090), filtered by kind, between bounds of their holders and on their audit columns, and
 * the commands of the roles for a session that may modify them (`role-commands.tsx`); and the
 * matrix of the permissions, a row for each permission of the catalogue as `listPermissions` gives
 * it, gathered under the name of the function of the second level it covers — or the kind of the
 * action it guards —, a column for each role the table retains, named as the screen holds the role
 * (`RoleLabel`), which holds it or not (WF-ADM-0100), where a role is modified
 * (`permission-matrix.tsx`). No screen creates a permission.
 *
 * A list says it is empty only when nothing narrows it: a search or a filter that retains nothing
 * keeps its grid, the search shown to be changed.
 */
import { Check, KeyRound, ShieldCheck, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { components } from "@/api/generated/schema";
import { ChoiceFilter } from "@/components/grid/choice-filter";
import { type Bounds, type RefusedBounds, refusedSides } from "@/components/grid/filters";
import { ListPages } from "@/components/grid/list-pages";
import { OFFSET, type GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { FilterFields } from "@/components/grid/filter-fields";
import { RangeFilter } from "@/components/grid/range-filter";
import { type FilterValue, ValuesFilter } from "@/components/grid/values-filter";
import { CELL, ICON } from "@/components/projects/project-tables";
import { type NodeChoice, OrgNodeFilter } from "@/components/reference/reference-filters";
import { BoundsRefused } from "@/components/reference/section";
import { SectionCard } from "@/components/shell/section-card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/components/ui/utils";
import { functionAt } from "@/navigation/functions";

import { AccessRoleGrid, UserGrid } from "./admin-grid";
import type { AccessRoleSort, RoleChoice, User, UserPage, UserSort } from "./admin-grids";
import { type AuditFilters, auditNarrowed, type AuthorChoice } from "./audit-address";
import { AuditFilterBar } from "./audit-filters";
import { PermissionCell, RoleLabel } from "./permission-matrix";
import { HOLDER_COUNT, PREDEFINED, rolesNarrowed } from "./role-address";
import { CreateRole, RoleCommands } from "./role-commands";
import {
  ACCESS_ROLES,
  IS_ACTIVE,
  ORG_NODE,
  ORIGINS,
  USER_ORIGINS,
  type UserOrigin,
  USERS_LIST,
  WITHOUT_ACCESS_ROLE,
} from "./user-address";
import { CreateUser, UserCommands } from "./user-commands";

/** The value of the box « Sans rôle »: no identifier of a role is written so. */
const WITHOUT = "without";

type AccessRole = components["schemas"]["AccessRole"];
type Permission = components["schemas"]["Permission"];

/**
 * The filters of the accounts, in the panel of the bar of their grid (#2916): the origin, the roles
 * with « Sans rôle », the state, each a menu of boxes to check, the node of organisation, and the
 * audit columns in their folded section.
 */
function UserFilterPanel({
  origins,
  nodes,
  orgNode,
  roles,
  accessRoles,
  withoutRole,
  active,
  audit,
  authors,
  attachable,
}: {
  readonly origins: readonly UserOrigin[];
  readonly nodes: readonly NodeChoice[];
  readonly orgNode: string | undefined;
  readonly roles: readonly RoleChoice[];
  readonly accessRoles: readonly string[];
  readonly withoutRole: boolean;
  readonly active: boolean | undefined;
  readonly audit: AuditFilters;
  readonly authors: readonly AuthorChoice[];
  /** Whether the session consults the resources: the node filter is offered with them alone. */
  readonly attachable: boolean;
}) {
  const t = useTranslations("admin.users");
  const named = useTranslations("enums.UserOrigin");
  const choices: FilterValue<UserOrigin>[] = USER_ORIGINS.map((origin) => ({
    value: origin,
    text: named(origin),
  }));
  return (
    <FilterFields>
      <ValuesFilter
        name={ORIGINS}
        label={t("originFilter")}
        every={t("everyOrigin")}
        values={choices}
        chosen={origins}
        page={OFFSET}
      />
      {/* « Sans rôle » is offered whatever roles the session reads. */}
      <ValuesFilter
        name={ACCESS_ROLES}
        label={t("roleFilter")}
        every={t("everyRole")}
        values={[
          { value: WITHOUT, text: t("withoutRole") },
          ...roles.map((role) => ({ value: role.id, text: role.label })),
        ]}
        chosen={withoutRole ? [WITHOUT, ...accessRoles] : accessRoles}
        page={OFFSET}
        exhaustive={false}
        flag={{ value: WITHOUT, name: WITHOUT_ACCESS_ROLE }}
      />
      <ValuesFilter
        name={IS_ACTIVE}
        label={t("stateFilter")}
        every={t("everyState")}
        values={[
          { value: "true", text: t("activeState") },
          { value: "false", text: t("inactiveState") },
        ]}
        chosen={active === undefined ? [] : [active ? "true" : "false"]}
        page={OFFSET}
      />
      {attachable ? (
        <OrgNodeFilter name={ORG_NODE} nodes={nodes} chosen={orgNode} page={OFFSET} />
      ) : null}
      <AuditFilterBar filters={audit} authors={authors} searchable page={OFFSET} />
    </FilterFields>
  );
}

/**
 * The accounts of a page of the list, filtered by origin, by node, by access role — the accounts
 * that hold one of those chosen, or none at all when « Sans rôle » is checked —, by state — the
 * active or the deactivated ones alone; none, every account — and by the period and the author of
 * their creation and of their last modification (`AuditFilterBar`), a period the API refused said
 * at its field, the list unread; or that the installation has none — only when the list holds none
 * at all and nothing narrows it: a page asked beyond its end is no empty list; its pages say where
 * it stands (`ListPages`). In its card (`SectionCard`), « Créer un compte local » at the right of
 * the title, filled, the one filled command of the card, for a session that may modify the accounts
 * (`UserCommands`) — offered on an empty list too; for that session too, the region that says what
 * a write did, the refusals told above the card, and the grid its own entry.
 */
export function UserList({
  users,
  page,
  query,
  preferences,
  origins,
  nodes,
  orgNode,
  roles,
  accessRoles,
  withoutRole,
  active,
  audit,
  authors,
  editable,
  attachable,
}: {
  readonly users: readonly User[];
  readonly page: UserPage;
  readonly query: GridQuery<UserSort>;
  readonly preferences: GridPreferences | undefined;
  /** The origins the address restricts the accounts to; none, every one. */
  readonly origins: readonly UserOrigin[];
  /** The nodes of organisation the accounts may be restricted to, in the order of the tree. */
  readonly nodes: readonly NodeChoice[];
  /** The node the address restricts the accounts to, if any. */
  readonly orgNode: string | undefined;
  /** The access roles the accounts may be restricted to; none when the session reads none. */
  readonly roles: readonly RoleChoice[];
  /** The access roles the address restricts the accounts to; none, every account. */
  readonly accessRoles: readonly string[];
  /** Whether the address retains the accounts without any role (« Sans rôle »). */
  readonly withoutRole: boolean;
  /**
   * The state the address restricts the accounts to: the active ones alone, the deactivated ones
   * alone; none, every account — what the grid shows, the choice says.
   */
  readonly active: boolean | undefined;
  /**
   * The periods and the authors of the audit columns, and the sides of a period the API refused.
   */
  readonly audit: AuditFilters;
  /** The accounts offered as authors: those of the page shown. */
  readonly authors: readonly AuthorChoice[];
  /** Whether the session may modify the accounts (`platformOffer`). */
  readonly editable: boolean;
  /** Whether the session may offer the attachment: it consults the resources (US-3510). */
  readonly attachable: boolean;
}) {
  const t = useTranslations("admin.users");
  const narrowed =
    query.search !== undefined ||
    origins.length > 0 ||
    orgNode !== undefined ||
    accessRoles.length > 0 ||
    withoutRole ||
    active !== undefined ||
    auditNarrowed(audit);
  const filters = (
    <UserFilterPanel
      origins={origins}
      nodes={nodes}
      orgNode={orgNode}
      roles={roles}
      accessRoles={accessRoles}
      withoutRole={withoutRole}
      active={active}
      audit={audit}
      authors={authors}
      attachable={attachable}
    />
  );
  const empty = page.total === 0 && !narrowed;
  const asked = { origins, orgNode, accessRoles, withoutRole, active, audit, authors };
  let list: ReactNode;
  if (audit.refused !== undefined) {
    list = (
      <>
        {filters}
        <BoundsRefused />
      </>
    );
  } else if (empty) {
    list = <p className="text-sm text-muted-foreground">{t("none")}</p>;
  } else {
    list = (
      <>
        <UserGrid
          users={users}
          page={page}
          query={query}
          preferences={preferences}
          roles={roles}
          nodes={nodes}
          editable={editable}
          attachable={attachable}
          filters={asked}
          panel={filters}
        />
        <ListPages list={USERS_LIST} texts="admin.users.pages" page={page} shown={users.length} />
      </>
    );
  }
  const section = (
    <SectionCard
      title={t("title")}
      icon={Users}
      principal={
        editable
          ? { does: "create", command: (variant) => <CreateUser variant={variant} /> }
          : undefined
      }
    >
      <div className="flex min-w-0 flex-col gap-2">{list}</div>
    </SectionCard>
  );
  return editable ? <UserCommands>{section}</UserCommands> : section;
}

/** The filters of the access roles, as the address asks them, and what the API refused of them. */
export interface RoleFilters {
  /** The kind the address restricts the roles to: predefined, composed; none, both. */
  readonly predefined: boolean | undefined;
  /** The bounds of the number of holders the address sets. */
  readonly holders: Bounds;
  /** The bounds the API refused (422), the list then unread; none when it was read. */
  readonly refused?: RefusedBounds | undefined;
  /**
   * The periods and the authors of the audit columns, and the sides of a period the API refused.
   */
  readonly audit: AuditFilters;
  /** The accounts offered as authors: those of the roles unfiltered. */
  readonly authors: readonly AuthorChoice[];
}

/**
 * The filters of the access roles, in the panel of the bar of their grid (#2916): their kind, a
 * choice, the bounds of their holders, and their audit columns.
 */
function RoleFilterPanel({ filters }: { readonly filters: RoleFilters }) {
  const t = useTranslations();
  return (
    <FilterFields>
      <ChoiceFilter
        name={PREDEFINED}
        label={t("admin.accessRoles.kindFilter")}
        every={t("admin.accessRoles.everyKind")}
        choices={[
          { value: "true", text: t("admin.accessRoles.predefinedRoles") },
          { value: "false", text: t("admin.accessRoles.composedRoles") },
        ]}
        chosen={filters.predefined === undefined ? undefined : String(filters.predefined)}
      />
      <RangeFilter
        label={t("admin.accessRoles.bounds")}
        kind="count"
        columns={[
          {
            column: HOLDER_COUNT,
            label: t("grid.columns.holders"),
            bounds: filters.holders,
            refused: refusedSides(filters.refused, HOLDER_COUNT),
          },
        ]}
      />
      <AuditFilterBar filters={filters.audit} authors={filters.authors} searchable={false} />
    </FilterFields>
  );
}

/**
 * The access roles, each predefined or composed, with how many accounts hold it, filtered by kind,
 * between bounds of their holders and on their audit columns, in a card; for a session that may
 * modify them, « Nouveau rôle » at the right of its title, which opens the dialog of the creation,
 * its label entered in its cell and its deletion. Bounds or a period the API refuses (422) leave
 * the list unread, the side said at its field, a sentence standing for the grid.
 */
export function AccessRoleList({
  roles,
  query,
  preferences,
  filters,
  editable,
}: {
  readonly roles: readonly AccessRole[];
  readonly query: GridQuery<AccessRoleSort>;
  readonly preferences: GridPreferences | undefined;
  readonly filters: RoleFilters;
  /** Whether the session may modify the access roles (`platformOffer`). */
  readonly editable: boolean;
}) {
  const t = useTranslations("admin.accessRoles");
  const narrowed = rolesNarrowed({ ...filters, query });
  const panel = <RoleFilterPanel filters={filters} />;
  let shown: ReactNode;
  if (filters.refused !== undefined || filters.audit.refused !== undefined) {
    // The list unread: the filters stand above the sentence that stands for the grid.
    shown = (
      <>
        {panel}
        <BoundsRefused />
      </>
    );
  } else if (roles.length === 0 && !narrowed) {
    // Empty only when nothing narrows it; the command that creates a role is offered all the same.
    shown = <p className="text-sm text-muted-foreground">{t("none")}</p>;
  } else {
    shown = (
      <AccessRoleGrid
        roles={roles}
        query={query}
        preferences={preferences}
        editable={editable}
        filters={filters}
        panel={panel}
      />
    );
  }
  const section = (
    <SectionCard
      title={t("title")}
      icon={ShieldCheck}
      principal={
        editable
          ? { does: "create", command: (variant) => <CreateRole variant={variant} /> }
          : undefined
      }
    >
      <div className="flex min-w-0 flex-col gap-2">{shown}</div>
    </SectionCard>
  );
  return editable ? <RoleCommands>{section}</RoleCommands> : section;
}

/**
 * The frame of the matrix: the box that scrolls, bounded to the window so that its header — and, at
 * the side, the column of the functions — stay in view as the matrix scrolls (#3088, the author's
 * decision of 2026-11-13); it takes the width of its card, the roles beyond it scrolling sideways.
 * What the focus brings into view comes out from under the header and the column of the functions,
 * which keep the width the scroll padding leaves them (12rem).
 */
const MATRIX_FRAME = "max-h-[min(70svh,48rem)] scroll-pt-10 scroll-pl-48 rounded-md border";

/** The header row sticks to the top of the frame, over the rows that scroll under it. */
const HEAD = "sticky top-0 z-20";

/** The column of the functions sticks to the start of the frame, a line at its end. */
const FUNCTION_COLUMN = "sticky left-0 w-48 max-w-48 min-w-48 border-r whitespace-normal";

/**
 * The permissions of the catalogue, in its order, gathered into runs of those that cover the same
 * function of the second level — or, outside any function, that are of the same kind. A run follows
 * the order of the catalogue: nothing is moved.
 */
function runsOf(permissions: readonly Permission[]): Permission[][] {
  const runs: Permission[][] = [];
  for (const permission of permissions) {
    const last = runs.at(-1);
    const head = last?.[0];
    if (last !== undefined && head !== undefined && sameRun(head, permission)) {
      last.push(permission);
    } else {
      runs.push([permission]);
    }
  }
  return runs;
}

/** Whether two permissions cover the same function, or are of the same kind outside any. */
function sameRun(one: Permission, other: Permission): boolean {
  const fbs = one.fbs_code ?? null;
  return fbs === (other.fbs_code ?? null) && (fbs !== null || one.kind === other.kind);
}

/**
 * What heads a run: the name of its function — never its code of the FBS, an internal key the user
 * has no use for (decision of the author on #515, 2026-10-08) —, or the kind of its actions, for a
 * function the navigation does not know.
 */
function RunHeading({ head }: { readonly head: Permission }) {
  const t = useTranslations();
  const fbs = head.fbs_code ?? null;
  const fn = fbs === null ? undefined : functionAt(fbs);
  return fn === undefined ? t(`enums.Permission.kind.${head.kind}`) : t(fn.label);
}

/** Whether a role holds a permission — said by a mark and a word, not by colour. */
function Held({ held }: { readonly held: boolean }) {
  const t = useTranslations("admin.permissions");
  return held ? (
    <span className="inline-flex items-center gap-1.5">
      <Check aria-hidden="true" className={ICON} />
      <span className="sr-only">{t("held")}</span>
    </span>
  ) : (
    <span className="sr-only">{t("notHeld")}</span>
  );
}

/**
 * The matrix of the permissions: a row for each permission of the catalogue, under the function it
 * covers, a column for each access role the table retains; for a session that may modify the roles,
 * each cell a checkbox that writes its role, within the writes of the matrix (`MatrixWrites`).
 */
export function PermissionMatrix({
  permissions,
  roles,
  editable,
}: {
  readonly permissions: readonly Permission[];
  readonly roles: readonly AccessRole[];
  /** Whether the session may modify the access roles (`platformOffer`). */
  readonly editable: boolean;
}) {
  const t = useTranslations();
  const title = t("admin.permissions.title");
  // What each role holds, as the server lists it.
  const holds = roles.map((role) => ({ role, codes: new Set<string>(role.permissions) }));
  return (
    <SectionCard title={title} icon={KeyRound}>
      <Table
        aria-label={title}
        list={title}
        className="w-full"
        container={{ className: MATRIX_FRAME }}
      >
        <TableHeader>
          <TableRow>
            <TableHead className={cn(CELL, HEAD, FUNCTION_COLUMN, "z-30")}>
              {t("admin.permissions.function")}
            </TableHead>
            <TableHead className={cn(CELL, HEAD)}>{t("admin.permissions.permission")}</TableHead>
            {roles.map((role) => (
              <TableHead key={role.access_role_id} className={cn(CELL, HEAD, "text-center")}>
                <RoleLabel role={role} />
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        {runsOf(permissions).map((run) => (
          <TableBody key={run[0]?.code} className="border-t">
            {run.map((permission, at) => (
              <TableRow key={permission.code}>
                {at === 0 ? (
                  <TableHead
                    scope="rowgroup"
                    rowSpan={run.length}
                    className={cn(CELL, FUNCTION_COLUMN, "z-10 bg-card align-top")}
                  >
                    <RunHeading head={permission} />
                  </TableHead>
                ) : null}
                <TableHead scope="row" className={`${CELL} font-normal`}>
                  {t(`permissions.${permission.code}`)}
                </TableHead>
                {holds.map(({ role, codes }) => (
                  <TableCell key={role.access_role_id} className={`${CELL} text-center`}>
                    {editable ? (
                      <PermissionCell
                        role={role.access_role_id}
                        code={permission.code}
                        permission={t(`permissions.${permission.code}`)}
                      />
                    ) : (
                      <Held held={codes.has(permission.code)} />
                    )}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        ))}
      </Table>
    </SectionCard>
  );
}
