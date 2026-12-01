// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the paths against the service write or read in the database of the platform (US-0350): the
 * account of a person in Waterfall, her roles, her grid preferences and her sessions, which the
 * service offers no way to change as a path needs. `realm.ts` re-exports them.
 */
import { execFileSync } from "node:child_process";

/**
 * Run SQL on the database of the platform, its values given as variables of psql, which quotes
 * them (`:'name'`); a statement refused fails the path, rather than leave it half done.
 */
export function sql(script: string, values: Readonly<Record<string, string>>): string {
  const container = process.env.E2E_SERVICE_DATABASE;
  if (container === undefined || container === "") {
    throw new Error(
      "E2E_SERVICE_DATABASE must name the database of the platform: run make e2e-service",
    );
  }
  const variables = Object.entries(values).flatMap(([name, value]) => ["-v", `${name}=${value}`]);
  const psql = ["psql", "-U", "waterfall", "-d", "waterfall", "-q", "-At", "-v", "ON_ERROR_STOP=1"];
  return execFileSync("docker", ["exec", "-i", container, ...psql, ...variables], {
    input: script,
    encoding: "utf8",
    stdio: ["pipe", "pipe", "pipe"],
  }).trim();
}

/** The origin of the account of an address in Waterfall, and the roles it holds; none unknown. */
export function waterfallAccount(email: string): { origin: string; roles: number } | undefined {
  const row = sql(
    `select origin, (select count(*) from user_access_role where user_account_id = account.id)
  from user_account account where account.email = :'email';
`,
    { email },
  );
  const [origin, roles] = row.split("|");
  return origin === undefined || origin === "" ? undefined : { origin, roles: Number(roles) };
}

/**
 * The settings an account keeps for a grid (`display_preferences.grids`), none if it keeps none.
 */
export function gridPreferences(email: string, grid: string): unknown {
  const kept = sql(
    `select coalesce(display_preferences -> 'grids' -> :'grid', 'null') from user_account
  where email = :'email';
`,
    { email, grid },
  );
  return JSON.parse(kept === "" ? "null" : kept) as unknown;
}

/**
 * Give the person of the directory, or the one of the external provider, a role of the permissions
 * given — the same role each time, made once —, as the administrator of the installation would by
 * the service (`setUserAccessRoles`): written in the database, these people being shared by the
 * paths of a run and by the runs on a platform kept, where Waterfall knows them only once they have
 * signed in. The account must exist — Waterfall creates it at the first request of the person,
 * which the path has seen answered (`GET /me`, the screen of her account shown) —: a role given to
 * none fails the path, rather than leave it without the role. A local account of the paths is
 * given its role by the administrator (`Administrator.give`); the administrator itself is given
 * back « Administrateur » so, should the server accept the withdrawal it must refuse
 * (`roles.spec.ts`).
 */
export function grantRole(email: string, label: string, permissions: readonly string[]): void {
  const held = sql(
    `insert into access_role (id, label, is_predefined, created_at, updated_at)
  select gen_random_uuid(), :'label', false, now(), now()
  where not exists (select 1 from access_role where label = :'label' and deleted_at is null);
insert into access_role_permission (access_role_id, permission_id)
  select role.id, permission.id from access_role role, permission
  where role.label = :'label' and role.deleted_at is null and permission.code = any(string_to_array(:'permissions', ','))
  on conflict do nothing;
insert into user_access_role (user_account_id, access_role_id)
  select account.id, role.id from user_account account, access_role role
  where account.email = :'email' and role.label = :'label' and role.deleted_at is null
  on conflict do nothing;
select count(*) from user_access_role held
  join user_account account on account.id = held.user_account_id
  join access_role role on role.id = held.access_role_id
  where account.email = :'email' and role.label = :'label' and role.deleted_at is null;
`,
    { label, email, permissions: permissions.join(",") },
  );
  if (held !== "1") {
    throw new Error(
      `${email} holds ${held} roles ${label}, not one: has Waterfall created its account?`,
    );
  }
}

/**
 * Remove the account of an address from Waterfall, if any, with the roles it holds: what a path
 * made, and that the service offers no way to delete. An account another references — one it
 * created, a task it asked — is refused, and the path fails rather than leave it half done: both
 * deletions are one transaction, the roles kept when the account is.
 */
export function removeFromWaterfall(email: string): void {
  sql(
    `begin;
delete from user_access_role
  where user_account_id in (select id from user_account where email = :'email');
delete from user_account where email = :'email';
commit;
`,
    { email },
  );
}

/**
 * Close the sessions of an account in Waterfall, as a sign-out or a deactivation notes it, while
 * the realm misses it — its sessions left alive, as when Keycloak fails to close them (#855): the
 * moment noted, in milliseconds since the epoch. The account must exist: Waterfall creates it at
 * its first request.
 */
export function closeSessionsMissedByTheRealm(email: string): number {
  const moment = sql(
    `update user_account set sessions_closed_at = now() where email = :'email'
  returning (extract(epoch from sessions_closed_at) * 1000)::bigint;
`,
    { email },
  );
  if (moment === "") {
    throw new Error(`${email} has no account in Waterfall: has it made its first request?`);
  }
  return Number(moment);
}

/** Withdraw the roles of an account, as an administrator would. */
export function withdrawRoles(email: string): void {
  sql(
    `delete from user_access_role
  where user_account_id in (select id from user_account where email = :'email');
`,
    { email },
  );
}
