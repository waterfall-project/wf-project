// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the paths against the service ask of the platform around the front (US-0350): the sign-in
 * page of the realm, where a person gives her identifiers; the administration of the realm, to
 * shorten a lifetime the time of a path or to close the sessions of an account, as an
 * administrator would in its console; the administrator of the installation, whom the bootstrap
 * makes (US-0420, `make e2e-service`), and who creates by the API the local accounts of the paths
 * and gives them their roles (#730); and a role of Waterfall written in its database, for the
 * person of the directory and the one of the external provider, whom the API admits with no role
 * at their first request (WF-ADM-0180), and whom the paths share.
 *
 * The person of the test directory and the one of the test external provider are those of
 * `deploy/keycloak/development/`, with their development passwords.
 */
import { createHash, randomBytes } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { type APIRequestContext, type Browser, expect, type Page, test } from "@playwright/test";

import type { components } from "../../src/api/generated/schema";

type Schemas = components["schemas"];

/** Where the browser reaches Keycloak, as `make e2e-service` says it. */
export const KEYCLOAK = process.env.WATERFALL_KEYCLOAK_ADDRESS ?? "https://localhost:8443/auth";
/** The realm of Waterfall, under it. */
export const REALM = `${KEYCLOAK}/realms/waterfall`;
/**
 * Where the paths reach the administration of Keycloak and its realm `master`: Keycloak itself on
 * the Compose of production (`E2E_RELEASE_KEYCLOAK_ADMIN`, `make e2e-release`), whose door hides
 * them; elsewhere, where the browser reaches it.
 */
const ADMINISTRATION_OF_KEYCLOAK = process.env.E2E_RELEASE_KEYCLOAK_ADMIN ?? KEYCLOAK;
/**
 * The API the paths prepare with and read by, under `/api/v1`: the API itself on the Compose of
 * production (`E2E_RELEASE_API`), Prism standing for the front alone there, whose requests it holds
 * to the contract; elsewhere, through the proxy of the contract the environment names.
 */
export const API = `${process.env.E2E_RELEASE_API ?? process.env.WATERFALL_API_ADDRESS ?? ""}/api/v1`;

/** A person who signs in at the realm: by her address and her password, or by a provider. */
export interface Person {
  /** What she types in the field of her identifier. */
  readonly login: string;
  /** Her username in the realm, when it is not what she types: the `uid` of the directory. */
  readonly username?: string;
  /** Her address, by which Waterfall knows her. */
  readonly email: string;
  readonly password: string;
  /** The name the menu of her account gives her. */
  readonly name: string;
  /** The provider she signs in by, if not the realm itself. */
  readonly provider?: string;
}

/**
 * The password a local account of the paths sets by its link, the administrator of the installation
 * included: twelve characters, neither its address nor its name.
 */
export const LOCAL_PASSWORD = "k7#Qw2ZpX9vR";

/**
 * The administrator the bootstrap made (US-0420), at the address `make e2e-service` gave it
 * (`E2E_ADMIN_EMAIL`), named after its role: its password is the one the path of the installation
 * set by the link of the bootstrap (`installation.setup.ts`). No path signs it out, nor closes its
 * sessions: every path acts through it.
 */
export const ADMINISTRATOR: Person = {
  login: process.env.E2E_ADMIN_EMAIL ?? "",
  email: process.env.E2E_ADMIN_EMAIL ?? "",
  password: LOCAL_PASSWORD,
  name: "Waterfall Administrateur",
};

/** The person of the test directory, admitted at her first request (WF-ADM-0180). */
export const DIRECTORY: Person = {
  login: "dominique.annuaire@waterfall.test",
  username: "dominique.annuaire",
  email: "dominique.annuaire@waterfall.test",
  password: "development-only-directory-password",
  name: "Dominique",
};

/** The person of the test external provider, unknown to Waterfall before she signs in. */
export const EXTERNAL: Person = {
  login: "camille.externe",
  email: "camille.externe@external.test",
  password: "development-only-external-password",
  name: "Camille Externe",
  provider: "External provider",
};

/** An address under a prefix, as `toHaveURL` waits for it across navigations. */
export function under(prefix: string): RegExp {
  return new RegExp(`^${prefix.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&")}`);
}

/**
 * The button that signs in on the sign-in page of the realm, in French or in English, as the
 * browser asks: exactly named, the page that asks for the password again holding « Redémarrer la
 * connexion » beside it.
 */
function signInButton(page: Page) {
  return page.getByRole("button", { name: /^(Connexion|Sign In)$/ });
}

/** The sign-in page of the realm, where a person gives her identifiers. */
export async function expectSignInPage(page: Page): Promise<void> {
  await expect(page).toHaveURL(under(`${REALM}/`));
  await expect(signInButton(page)).toBeVisible();
}

/** Give the identifiers of a person on the sign-in page of the realm, or of her provider. */
export async function giveIdentifiers(page: Page, person: Person): Promise<void> {
  await expectSignInPage(page);
  if (person.provider === undefined) {
    // The label of the identifier carries the mark of a field required (« Courriel * »), that of
    // the password none: the one is found as part of its label, the other whole, apart from the
    // button that shows it (« Afficher le mot de passe »).
    await page.getByLabel("Courriel").or(page.getByLabel("Email")).fill(person.login);
    await page
      .getByLabel("Mot de passe", { exact: true })
      .or(page.getByLabel("Password", { exact: true }))
      .fill(person.password);
    await oneAtATime(person.login, async () => {
      const checked = page.waitForResponse(
        (answer) =>
          answer.request().method() === "POST" &&
          answer.url().startsWith(`${REALM}/login-actions/authenticate`),
        { timeout: CHECKING },
      );
      await signInButton(page).click();
      await checked;
    });
    return;
  }
  await page.getByRole("link", { name: person.provider }).click();
  // The provider of the platform is another realm, in French or in English, as the browser asks.
  await page
    .getByLabel("Nom d'utilisateur ou courriel")
    .or(page.getByLabel("Username or email"))
    .fill(person.login);
  await page
    .getByLabel("Mot de passe", { exact: true })
    .or(page.getByLabel("Password", { exact: true }))
    .fill(person.password);
  await page
    .getByRole("button", { name: "Connexion", exact: true })
    .or(page.getByRole("button", { name: "Sign In", exact: true }))
    .click();
}

/**
 * Give her password again on the sign-in page of the realm, which asks for it though its session
 * lives (`prompt=login`, #855): no field of the identifier, but the username of the person the
 * session holds, read-only, and the password alone to give.
 */
export async function reauthenticate(page: Page, person: Person): Promise<void> {
  await expectSignInPage(page);
  await expect(page.getByLabel("Courriel")).toHaveCount(0);
  await expect(page.locator("#kc-attempted-username")).toHaveValue(person.username ?? person.login);
  await page.getByLabel("Mot de passe", { exact: true }).fill(person.password);
  await signInButton(page).click();
}

/**
 * How long a sign-in waits for the realm to answer the identifiers: well within the wait of the
 * lock (`oneAtATime`), which the other workers of the account spend behind it — a click lost would
 * otherwise hold the lock for the time of the path.
 */
const CHECKING = 15_000;

/**
 * Run a sign-in of an account while no other worker signs it in: the realm refuses the identifiers
 * of an account it is checking already, as if it were locked (`user_temporarily_disabled`, no
 * failure counted) — the administrator of the installation, which every worker signs in. A
 * directory of the system's temporary one, named after the run and the account, is the lock.
 */
async function oneAtATime<T>(login: string, run: () => Promise<T>, wait = 30_000): Promise<T> {
  const name = createHash("sha256")
    .update(`${process.env.E2E_SERVICE_STARTED ?? ""} ${login}`)
    .digest("hex");
  const lock = join(tmpdir(), `waterfall-e2e-${name.slice(0, 32)}`);
  await expect
    .poll(
      () => {
        try {
          mkdirSync(lock);
          return true;
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code === "EEXIST") {
            return false;
          }
          throw error;
        }
      },
      {
        // `test.info()` throws outside a test: the lock is taken by paths and their fixtures only.
        message: `the lock of ${login}, held by another worker for more than ${String(wait / 1000)} s, with up to ${String(test.info().config.workers - 1)} others of the run queued behind it`,
        intervals: [100],
        timeout: wait,
      },
    )
    .toBe(true);
  try {
    return await run();
  } finally {
    rmSync(lock, { recursive: true, force: true });
  }
}

/** Sign a person in from `/login`, aiming at a screen, and land on it, whole. */
export async function signIn(page: Page, person: Person, screen: string): Promise<void> {
  await page.goto(`/login?next=${encodeURIComponent(screen)}`);
  await giveIdentifiers(page, person);
  await expect(page).toHaveURL(screen);
  await expect(accountButton(page, person)).toBeVisible();
}

/** The button of the menu of the account of a person, in the bar of the shell. */
export function accountButton(page: Page, person: Person) {
  return page.getByRole("button", { name: new RegExp(`^Compte de ${person.name}`) });
}

/** The headers that carry a token of the administrator of Keycloak, from the realm `master`. */
async function administrator(request: APIRequestContext): Promise<Record<string, string>> {
  const password = process.env.WATERFALL_KEYCLOAK_ADMIN_PASSWORD;
  expect(password, "WATERFALL_KEYCLOAK_ADMIN_PASSWORD, a secret of the platform").toBeTruthy();
  const answer = await request.post(
    `${ADMINISTRATION_OF_KEYCLOAK}/realms/master/protocol/openid-connect/token`,
    {
      form: {
        grant_type: "password",
        client_id: "admin-cli",
        username: "admin",
        password: password ?? "",
      },
    },
  );
  expect(answer.ok()).toBe(true);
  const { access_token: token } = (await answer.json()) as TokenAnswer;
  return { Authorization: `Bearer ${token}` };
}

/** What the token endpoint of the realm answers, of which the paths read the access token alone. */
interface TokenAnswer {
  readonly access_token: string;
}

/** The administration API of a realm — that of Waterfall by default —, as its administrator. */
async function administering(request: APIRequestContext, realm = "waterfall") {
  const headers = await administrator(request);
  const admin = `${ADMINISTRATION_OF_KEYCLOAK}/admin/realms/${realm}`;
  return {
    get: (path: string, params?: Record<string, string>) =>
      request.get(`${admin}${path}`, { headers, ...(params === undefined ? {} : { params }) }),
    put: (path: string, data: unknown) => request.put(`${admin}${path}`, { headers, data }),
    post: (path: string, data?: unknown) =>
      request.post(`${admin}${path}`, { headers, ...(data === undefined ? {} : { data }) }),
    delete: (path: string) => request.delete(`${admin}${path}`, { headers }),
  };
}

/** The identifier of an account in a realm — that of Waterfall by default —, if it holds one. */
async function realmUserIfAny(
  request: APIRequestContext,
  email: string,
  name = "waterfall",
): Promise<string | undefined> {
  const realm = await administering(request, name);
  const users = await realm.get("/users", { email, exact: "true" });
  expect(users.ok()).toBe(true);
  const [user] = (await users.json()) as { id: string }[];
  return user?.id;
}

/** The identifier of an account in a realm — that of Waterfall by default —, by its address. */
async function realmUser(
  request: APIRequestContext,
  email: string,
  name = "waterfall",
): Promise<string> {
  const id = await realmUserIfAny(request, email, name);
  expect(id, `the account ${email} in the realm`).toBeDefined();
  return id ?? "";
}

/**
 * Give an account of the realm a password that holds, as the administration of Keycloak does: the
 * account of an installation whose link of the bootstrap served elsewhere — the administrator of a
 * restored set, whose password the paths never set — signs in with it (US-2950/L3).
 */
export async function givePassword(
  request: APIRequestContext,
  email: string,
  password: string,
): Promise<void> {
  const id = await realmUser(request, email);
  const answer = await (
    await administering(request)
  ).put(`/users/${id}/reset-password`, { type: "password", value: password, temporary: false });
  expect(answer.status()).toBe(204);
}

/**
 * A local account of the realm that Waterfall did not create — made in the console of Keycloak —,
 * with a password: the person Waterfall does not admit (#664). Its identifier in the realm.
 */
export async function accountOfTheRealmAlone(
  request: APIRequestContext,
): Promise<{ person: Person; id: string }> {
  const email = `paul.${randomBytes(6).toString("hex")}@waterfall.test`;
  const made = await (
    await administering(request)
  ).post("/users", {
    username: email,
    email,
    firstName: "Paul",
    lastName: "Durand",
    enabled: true,
    emailVerified: true,
    credentials: [{ type: "password", value: LOCAL_PASSWORD, temporary: false }],
  });
  expect(made.status()).toBe(201);
  const person = { login: email, email, password: LOCAL_PASSWORD, name: "Paul Durand" };
  return { person, id: await realmUser(request, email) };
}

/**
 * A person new to the external provider, and so to Waterfall, whatever the platform saw before:
 * made in the realm of the provider, as its administration would.
 */
export async function newToTheProvider(request: APIRequestContext): Promise<Person> {
  const login = `camille.${randomBytes(6).toString("hex")}`;
  const email = `${login}@external.test`;
  const made = await (
    await administering(request, "external")
  ).post("/users", {
    username: login,
    email,
    firstName: "Camille",
    lastName: "Nouvelle",
    enabled: true,
    emailVerified: true,
    credentials: [{ type: "password", value: EXTERNAL.password, temporary: false }],
  });
  expect(made.status()).toBe(201);
  return { ...EXTERNAL, login, email, name: "Camille Nouvelle" };
}

/**
 * Remove a person new to the provider from its realm, the account it brought to Waterfall's, and
 * the account of Waterfall her first request created — on a platform used again, her name would
 * otherwise stay in its lists. Each only if it is there: a path that failed before her first
 * sign-in leaves none of them, and its own failure is the one to tell.
 */
export async function removeFromTheProvider(
  request: APIRequestContext,
  person: Person,
): Promise<void> {
  const provided = await realmUserIfAny(request, person.email, "external");
  if (provided !== undefined) {
    const removed = await (await administering(request, "external")).delete(`/users/${provided}`);
    expect(removed.ok()).toBe(true);
  }
  const brought = await realmUserIfAny(request, person.email);
  if (brought !== undefined) {
    await removeFromRealm(request, brought);
  }
  removeFromWaterfall(person.email);
}

/** Remove an account from the realm, as its administration does. */
export async function removeFromRealm(request: APIRequestContext, id: string): Promise<void> {
  expect((await (await administering(request)).delete(`/users/${id}`)).ok()).toBe(true);
}

/** Close every session of an account in the realm, as its administration does. */
export async function closeInTheRealm(request: APIRequestContext, email: string): Promise<void> {
  const id = await realmUser(request, email);
  const closed = await (await administering(request)).post(`/users/${id}/logout`);
  expect(closed.ok()).toBe(true);
}

/** Lift the lock of an account the realm locked after its failures, as its administration does. */
export async function unlock(request: APIRequestContext, email: string): Promise<void> {
  const id = await realmUser(request, email);
  const lifted = await (
    await administering(request)
  ).delete(`/attack-detection/brute-force/users/${id}`);
  expect(lifted.ok()).toBe(true);
}

/** The settings of the realm a path reads or changes: its lifetimes and its lock. */
export type RealmSettings = Readonly<Record<string, number | boolean | string>>;

/** Read settings of the realm. */
export async function realmSettings(
  request: APIRequestContext,
  names: readonly string[],
): Promise<RealmSettings> {
  const realm = (await (await (await administering(request)).get("")).json()) as RealmSettings;
  return Object.fromEntries(names.map((name) => [name, realm[name] ?? Number.NaN]));
}

/** Give the realm settings while `run` runs, then the values it had. */
export async function withRealm<T>(
  request: APIRequestContext,
  settings: RealmSettings,
  run: () => Promise<T>,
): Promise<T> {
  const kept = await realmSettings(request, Object.keys(settings));
  const changed = await (await administering(request)).put("", settings);
  expect(changed.status()).toBe(204);
  try {
    return await run();
  } finally {
    // A token of the administrator lives a minute: a path may have outlived the first one.
    const restored = await (await administering(request)).put("", kept);
    expect(restored.status()).toBe(204);
  }
}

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

/** The settings an account keeps for a grid (`display_preferences.grids`), none if it keeps none. */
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
function removeFromWaterfall(email: string): void {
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
 * Close the sessions of an account in Waterfall, as a sign-out or a deactivation notes it, while the
 * realm misses it — its sessions left alive, as when Keycloak fails to close them (#855): the moment
 * noted, in milliseconds since the epoch. The account must exist: Waterfall creates it at its first
 * request.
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

/** A PKCE verifier, and its challenge. */
function pkce(): { verifier: string; challenge: string } {
  const verifier = randomBytes(32).toString("base64url");
  return { verifier, challenge: createHash("sha256").update(verifier).digest("base64url") };
}

/**
 * The access token the front would obtain for a person: the code flow of the client of the front,
 * with its secret, played in a browser of its own — the client of test of the platform gives
 * tokens that are not for the API. For the path to call the API itself, as the screens of US-0360
 * will once they are wired (#449).
 */
export async function frontToken(browser: Browser, person: Person): Promise<string> {
  return (await frontTokens(browser, person)).access_token;
}

/** The tokens the front obtains for a person, as the identity provider answers them. */
export interface FrontTokens {
  readonly access_token: string;
  /** What renews the access token, once, at the identity provider (`revokeRefreshToken`). */
  readonly refresh_token: string;
  /** How long the access token lives, in seconds. */
  readonly expires_in: number;
}

/**
 * The tokens of `frontToken`, its refresh token too: for a measure that renews them away from the
 * front, as the load of the report of a version does (US-2300, `bench/load.ts`).
 */
export async function frontTokens(browser: Browser, person: Person): Promise<FrontTokens> {
  const callback = `${process.env.WATERFALL_FRONT_ADDRESS ?? ""}/auth/callback`;
  const { verifier, challenge } = pkce();
  const context = await browser.newContext({ locale: "fr-FR", ignoreHTTPSErrors: true });
  try {
    const page = await context.newPage();
    // A redirect the realm answers is not routed: its request is watched for, the front left to
    // answer it — without the cookie of a sign-in of its own, it exchanges nothing.
    const returned = page.waitForRequest((asked) => asked.url().startsWith(`${callback}?`));
    const query = new URLSearchParams({
      client_id: "waterfall-front",
      response_type: "code",
      scope: "openid",
      redirect_uri: callback,
      state: randomBytes(16).toString("base64url"),
      code_challenge: challenge,
      code_challenge_method: "S256",
    });
    await page.goto(`${REALM}/protocol/openid-connect/auth?${query.toString()}`);
    await giveIdentifiers(page, person);
    const code = new URL((await returned).url()).searchParams.get("code") ?? "";
    const answer = await context.request.post(`${REALM}/protocol/openid-connect/token`, {
      form: {
        grant_type: "authorization_code",
        code,
        redirect_uri: callback,
        code_verifier: verifier,
        client_id: "waterfall-front",
        client_secret: process.env.WATERFALL_FRONT_CLIENT_SECRET ?? "",
      },
    });
    expect(answer.ok()).toBe(true);
    return (await answer.json()) as FrontTokens;
  } finally {
    await context.close();
  }
}

/** The API, as the front calls it with a token: a write, and the object it answers. */
async function posted<T>(
  request: APIRequestContext,
  token: string,
  path: string,
  data?: unknown,
): Promise<T> {
  const answer = await request.post(`${API}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    ...(data === undefined ? {} : { data }),
  });
  expect(answer.status(), `POST ${path}`).toBe(201);
  return (await answer.json()) as T;
}

/** The answer of a read of the API, as the front calls it with a token. */
async function read<T>(request: APIRequestContext, token: string, path: string): Promise<T> {
  const answer = await request.get(`${API}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(answer.status(), `GET ${path}: ${await answer.text()}`).toBe(200);
  return (await answer.json()) as T;
}

/**
 * The two permissions of the administration (WF-ADM-0120): a path that gave both to an account
 * other than the administrator of the installation would lift the refusal `LAST_ADMINISTRATOR` the
 * screen of the roles proves beside it (`roles.spec.ts`).
 */
const ADMINISTRATION: readonly Schemas["PermissionCode"][] = ["users.write", "access_roles.write"];

/**
 * The role of test of the paths of the administration and of the state (US-1330): the reads of the
 * administration and none of its writes, so that `give` need not lift the refusal of the two
 * permissions of the administration, nor the paths of the roles lose their `LAST_ADMINISTRATOR`.
 * `installation.setup.ts` makes it, first and alone; `e2e/mode.ts` gives it.
 */
export const ADMINISTRATION_READER = "Administrateur (parcours)";

/** The permissions of `ADMINISTRATION_READER`. */
export const ADMINISTRATION_READS: readonly Schemas["PermissionCode"][] = [
  "users.read",
  "access_roles.read",
  "system_status.read",
  "audit_log.read",
  "backups.read",
];

/** The lock (`oneAtATime`) of the search and the creation of the roles the paths compose. */
const ROLES_MADE = "the roles composed by the paths";

/**
 * How long a path waits for the lock of the roles: under the 30 s of a test, so that its message,
 * not "Test timeout", is what fails the path (#2214). The lock is held by one worker at a time for
 * a series of requests each, and every other worker of the run queues behind it.
 */
const ROLES_WAIT = 25_000;

/**
 * How old a token of the administrator may grow before it is asked again: the realm gives it five
 * minutes, and a file of paths lasts longer.
 */
const TOKEN_RENEWED_AFTER = 4 * 60_000;

/** The tokens asked for an account, by login: the realm gives five minutes. */
const ACCOUNT_TOKENS = new Map<string, { token: string; obtained: number }>();

/**
 * The token of the front for an account, kept by its login and asked again once it nears its end:
 * the reset of its grids asks it before each path, and a path that prepares its data by the API
 * under the same account finds it there, without signing in again (#5334).
 */
export async function accountToken(browser: Browser, person: Person): Promise<string> {
  let kept = ACCOUNT_TOKENS.get(person.login);
  if (kept === undefined || Date.now() - kept.obtained > TOKEN_RENEWED_AFTER) {
    kept = { token: await frontToken(browser, person), obtained: Date.now() };
    ACCOUNT_TOKENS.set(person.login, kept);
  }
  return kept.token;
}

/**
 * Give the grids of an account back their default settings (`updateMyPreferences`, a grid at `null`
 * finds its defaults again): a sort or a filter a path set is kept in the preferences of the
 * account, and the next path of the run finds it (#2282). Read (`getMe`) first, so that nothing is
 * written when no grid keeps settings; the language, the theme and the rest stay as they are.
 */
export async function resetGridPreferences(
  browser: Browser,
  request: APIRequestContext,
  person: Person,
): Promise<void> {
  const token = await accountToken(browser, person);
  const { display_preferences: preferences } = await read<Schemas["UserSelf"]>(
    request,
    token,
    "/me",
  );
  const grids = Object.keys(preferences?.grids ?? {});
  if (grids.length === 0) {
    return;
  }
  const reset: Schemas["DisplayPreferences"] = {
    grids: Object.fromEntries(grids.map((grid) => [grid, null])),
  };
  const answer = await request.patch(`${API}/me/preferences`, {
    headers: { Authorization: `Bearer ${token}` },
    data: reset,
  });
  expect(answer.status(), "PATCH /me/preferences").toBe(200);
}

/**
 * The administrator of the installation at the API (#730): it creates the local accounts of the
 * paths, each its own, gives their links (`createUser`, `createPasswordSetupLink`) and their roles
 * (`createAccessRole`, `setUserAccessRoles`), by the token the front would obtain for it — asked
 * again once it nears its end. Its identifier in Waterfall, by which the journal of audit names
 * its author (`self`).
 */
export async function accountAdministrator(browser: Browser, request: APIRequestContext) {
  let token = await frontToken(browser, ADMINISTRATOR);
  let obtained = Date.now();
  const { user_id: self } = await read<Schemas["UserSelf"]>(request, token, "/me");
  const current = async (): Promise<string> => {
    if (Date.now() - obtained > TOKEN_RENEWED_AFTER) {
      token = await frontToken(browser, ADMINISTRATOR);
      obtained = Date.now();
    }
    return token;
  };
  const giveRoles = async (
    id: string | undefined,
    wanted: readonly (readonly [string, readonly Schemas["PermissionCode"][]])[],
  ): Promise<void> => {
    // The search of a role by its label, then its creation, are one step: the label is not unique
    // at the back, and workers on a fresh installation would each make theirs.
    const ids = await oneAtATime(
      ROLES_MADE,
      async () => {
        const found: (Schemas["AccessRole"] | undefined)[] = [];
        const granted = new Set<Schemas["PermissionCode"]>();
        for (const [label, permissions] of wanted) {
          const search = new URLSearchParams({ search: label }).toString();
          const role = (
            await read<Schemas["AccessRole"][]>(request, await current(), `/access-roles?${search}`)
          ).find((one) => one.label === label);
          // A role of this label that the installation changed would fail the path further on,
          // without a word: it is told here.
          expect(
            permissions.filter(
              (permission) => !(role?.permissions ?? permissions).includes(permission),
            ),
            `the role ${label} of the installation lacks permissions the path asks of it`,
          ).toEqual([]);
          found.push(role);
          for (const permission of role?.permissions ?? permissions) {
            granted.add(permission);
          }
        }
        // The permissions of an account are the union of its roles (WF-ADM-0020): checked once,
        // before anything is written.
        expect(
          ADMINISTRATION.every((permission) => granted.has(permission)),
          `${wanted.length === 1 ? "the role" : "the roles"} ${wanted.map(([label]) => label).join(", ")} ${wanted.length === 1 ? "gives" : "give"} both permissions of the administration`,
        ).toBe(false);
        const made: string[] = [];
        for (const [index, [label, permissions]] of wanted.entries()) {
          const role = found[index];
          if (role !== undefined) {
            made.push(role.access_role_id);
            continue;
          }
          const written: Schemas["AccessRoleWrite"] = { label, permissions: [...permissions] };
          made.push(
            (
              await posted<Schemas["AccessRole"]>(
                request,
                await current(),
                "/access-roles",
                written,
              )
            ).access_role_id,
          );
        }
        return made;
      },
      ROLES_WAIT,
    );
    if (id === undefined) {
      return;
    }
    const { lock_version: version } = await read<Schemas["User"]>(
      request,
      await current(),
      `/users/${id}`,
    );
    const roles: Schemas["UserRolesWrite"] = { access_role_ids: ids, lock_version: version };
    const given = await request.put(`${API}/users/${id}/access-roles`, {
      headers: { Authorization: `Bearer ${await current()}` },
      data: roles,
    });
    expect(given.status(), `PUT /users/${id}/access-roles`).toBe(200);
  };
  return {
    self,
    /**
     * Make the roles of the labels given, each as `give` makes it — found by its label and its
     * permissions checked, or created by `createAccessRole` — and give them to none (`giveRoles`
     * without an account).
     */
    compose: async (
      wanted: readonly (readonly [string, readonly Schemas["PermissionCode"][]])[],
    ): Promise<void> => {
      await giveRoles(undefined, wanted);
    },
    /** Create a local account, Jeanne Montgolfier's, at an address of its own. */
    create: async (): Promise<{ id: string; email: string }> => {
      const email = `jeanne.${randomBytes(6).toString("hex")}@waterfall.test`;
      const body: Schemas["UserCreate"] = { last_name: "Montgolfier", first_name: "Jeanne", email };
      const { user_id: id } = await posted<Schemas["UserCreated"]>(
        request,
        await current(),
        "/users",
        body,
      );
      return { id, email };
    },
    /** The link that sets the password of a local account, each new one replacing the one before. */
    link: async (id: string): Promise<string> =>
      (
        await posted<Schemas["PasswordSetupLink"]>(
          request,
          await current(),
          `/users/${id}/password-link`,
        )
      ).url,
    /**
     * Give a local account the role of a label — made of the permissions given unless the
     * installation holds it already, so that the runs on a platform kept make it once —, in place
     * of those it holds. Never both permissions of the administration, those of the role held
     * included: the guard fails before anything is written.
     */
    give: async (
      id: string,
      label: string,
      permissions: readonly Schemas["PermissionCode"][],
    ): Promise<void> => {
      await giveRoles(id, [[label, permissions]]);
    },
    /**
     * Give a local account several roles at once, each as `give` makes it, in place of those it
     * holds: the predefined roles the installation delivers, « Manager » and « Chef de projet ».
     */
    giveAlso: async (
      id: string,
      roles: readonly (readonly [string, readonly Schemas["PermissionCode"][]])[],
    ): Promise<void> => {
      await giveRoles(id, roles);
    },
    /**
     * Leave nothing of an account a path made at the screen: found by its address, deactivated
     * (`setUserActivation`), then anonymised (`anonymizeUser`), as `accounts.spec.ts` does at the
     * screen; none when the account is not found (the path failed before creating it).
     */
    retire: async (email: string): Promise<void> => {
      const search = new URLSearchParams({ search: email, include_inactive: "true" }).toString();
      const { items } = await read<{ items: Schemas["User"][] }>(
        request,
        await current(),
        `/users?${search}`,
      );
      const found = items.find((one) => one.email === email);
      if (found === undefined) {
        return;
      }
      const url = `${API}/users/${found.user_id}`;
      const off: Schemas["UserActivationWrite"] = {
        is_active: false,
        lock_version: found.lock_version,
      };
      const deactivated = await request.put(`${url}/activation`, {
        headers: { Authorization: `Bearer ${await current()}` },
        data: off,
      });
      expect(deactivated.status(), `PUT /users/${found.user_id}/activation`).toBe(200);
      const { lock_version: version } = (await deactivated.json()) as Schemas["User"];
      const anonymised = await request.post(`${url}/anonymization`, {
        headers: { Authorization: `Bearer ${await current()}` },
        data: { lock_version: version } satisfies Schemas["UserAnonymizationWrite"],
      });
      expect(anonymised.status(), `POST /users/${found.user_id}/anonymization`).toBe(200);
    },
    /**
     * Delete the role of a label once no account holds it (`deleteAccessRole`), so that a path that
     * made it leaves nothing; none when the installation holds none of that label.
     */
    remove: async (label: string): Promise<void> => {
      const search = new URLSearchParams({ search: label }).toString();
      const found = (
        await read<Schemas["AccessRole"][]>(request, await current(), `/access-roles?${search}`)
      ).find((one) => one.label === label);
      if (found === undefined) {
        return;
      }
      const query = new URLSearchParams({ lock_version: String(found.lock_version) }).toString();
      const removed = await request.delete(`${API}/access-roles/${found.access_role_id}?${query}`, {
        headers: { Authorization: `Bearer ${await current()}` },
      });
      expect(removed.status(), `DELETE /access-roles/${found.access_role_id}`).toBe(204);
    },
  };
}

/** An administrator of the accounts, for the time of a file. */
export type Administrator = Awaited<ReturnType<typeof accountAdministrator>>;

/**
 * The wait of the steps of a page of the realm: the default of Playwright when `timeout` is not
 * given, which is what the paths of the service keep; the measure of a version gives its own
 * (`MEASURE_REALM_PAGE`), because on a realm restored and busy a page takes a few seconds more.
 */
function waiting(timeout: number | undefined): { timeout?: number } {
  return timeout === undefined ? {} : { timeout };
}

/** Set a password on the page of a link, opened: whether the realm took it is for the path to see. */
export async function setPassword(page: Page, password: string, timeout?: number): Promise<void> {
  const wait = waiting(timeout);
  await page.getByLabel("Nouveau mot de passe").fill(password, wait);
  await page.getByLabel("Confirmation du mot de passe").fill(password, wait);
  await page.getByRole("button", { name: "Soumettre" }).click(wait);
}

/**
 * The page of the realm once a password is set: Keycloak 26.8 titles it « Compte mis à jour » and
 * says the update below, where 26.5 made the message its title. `timeout` is the wait of each
 * check, the default of `expect` without it.
 */
export async function expectPasswordSet(page: Page, timeout?: number): Promise<void> {
  const wait = waiting(timeout);
  await expect(page.getByRole("heading", { name: "Compte mis à jour" })).toBeVisible(wait);
  await expect(page.getByText("Votre compte a été mis à jour.")).toBeVisible(wait);
}

/**
 * Open the link of a local account, as its holder does, up to the form of its password. `timeout`
 * is the wait of each step, the default of Playwright without it: the measure of a version gives
 * one (2026-11-28, twice on the first accounts the title of the page was not shown in the default
 * 5 s of `expect`, the realm being restored and the workstation loaded).
 */
export async function openLink(page: Page, link: string, timeout?: number): Promise<void> {
  const wait = waiting(timeout);
  await page.goto(link, wait);
  await page.getByRole("link", { name: "» Cliquez ici pour continuer" }).click(wait);
  await expect(page.getByRole("heading", { name: "Mise à jour du mot de passe" })).toBeVisible(
    wait,
  );
}

/** A local account of the paths, by its identifier in Waterfall too. */
export interface LocalPerson extends Person {
  readonly id: string;
}

/**
 * A local account created by the administrator, whose holder has set her password by her link:
 * the person who signs in with it, and its identifier in Waterfall. `timeout` is the wait of the pages
 * of the realm, the default without it.
 */
export async function localAccount(
  browser: Browser,
  administrator: Administrator,
  timeout?: number,
): Promise<LocalPerson> {
  const { id, email } = await administrator.create();
  const page = await browser.newPage({ locale: "fr-FR", ignoreHTTPSErrors: true });
  await openLink(page, await administrator.link(id), timeout);
  await setPassword(page, LOCAL_PASSWORD, timeout);
  await expectPasswordSet(page, timeout);
  await page.close();
  return { id, login: email, email, password: LOCAL_PASSWORD, name: "Jeanne Montgolfier" };
}
