// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The screen of the backups against the service (US-2910): its schedule, the marking of a backup,
 * its list filtered and sorted, and the locations of the external copy, played with the service
 * that keeps them — no mock-up notice stands on the screen any more.
 *
 * The schedule: a local account of the path, that reads and modifies the backups, finds the
 * schedule the platform ships — on, daily, at 01:00 UTC, seven backups kept, no external copy —
 * without anyone having entered it (WF-ADM-0170-A); sets it weekly, on a Wednesday, at 03:15 UTC,
 * ten kept, and finds it so once the page is read anew; a write made from a version another write
 * has outdated is refused (412). The refusal of a retention out of its bounds is not played: the
 * proxy of the contract refuses that request itself (422 of Prism, 1 to 365), before the service.
 * The refusal of the service the contract lets through, a copy to an unknown location, is played
 * by the second path. The path puts back the schedule it found, whatever happened: the
 * platform backs up by it, and no other path must meet a backup at a strange hour.
 *
 * The backups: one is taken by the worker, as a manual one is, known by the task that took it, and
 * the screen read lists it, verified. The marking « Conserver » is kept by the service and read
 * anew, « Ne plus conserver » lifts it; the list is filtered by the origin and the marking, sorted
 * by size, under the names of the contract — the order of the screen is checked row by row, on the
 * size the service gives each backup shown, two rows at least when the page shows two. A filtered
 * grid is judged against the answer of the service read at the same turn, the page read anew only
 * when they disagree and that answer has changed (#7003). The platform is shared: other paths take
 * backups beside this one (`administrator-path.spec.ts`), so the path asserts nothing of the list
 * as a whole that a backup of theirs would change.
 *
 * The external copy: the installation declares its locations in a file its deployment mounts
 * (`external_backup_locations_file`), and the platform of the paths declares one, `mounted_share`,
 * a folder (`/srv/external-share`, a volume) the API and the worker see alike (#4655, #4667). The
 * second path plays what the service serves: that location listed, the form of the schedule
 * offering it, the test of a location the installation does not declare refused (404), a copy set
 * to such a location refused at its field (422, `UNKNOWN_EXTERNAL_BACKUP_LOCATION`). The third
 * plays the copy up to the location (WF-ADM-0170-A): the location chosen in the form and tested
 * (the sentence « fichier témoin écrit puis effacé »), the copy kept and read anew from the
 * service, then a scheduled backup — due at the minute the path sets, deposited by the command of
 * the planners (`waterfall-worker schedule`, which the platform runs every five minutes) — copied
 * by the worker: the copy is found in the folder of the location, read from the container of the
 * worker, the volume having no path on the host. The folder the path wrote on the location, and it
 * alone, is removed at its end, whatever happened: the location is a small volume that outlives the
 * run on the platform of a slot, and a copy left there fills it until it refuses the next one
 * (`storage_full`, #7006).
 */
import { execFileSync, spawnSync } from "node:child_process";

import { expect, type Locator, type Page, test } from "@playwright/test";

import catalogue from "../../messages/fr.json" with { type: "json" };
import type { components } from "../../src/api/generated/schema";
import { BACKUP_DONE, SCHEDULED_BACKUP_COPIED, WORKING } from "../bounds";
import { menuButton, openFilters, pick } from "../check-menu";
import { compileAnswered } from "../compile";
import { untilHydrated } from "../hydration";
import { container } from "./components";
import { heldToTheContract } from "./contract";
import {
  accountAdministrator,
  API,
  frontToken,
  localAccount,
  signIn,
  withdrawRoles,
} from "./realm";

type Schemas = components["schemas"];

heldToTheContract();

const BACKUPS = "/admin/backups";
const KEEPER = "Sauvegardes (parcours)";
const SCHEDULE = `${API}/backup-schedule`;
const LOCATIONS = `${API}/external-backup-locations`;
const LOCATION = "mounted_share";
// Where the API and the worker see that location (`service-external-locations.json`).
const FOLDER = "/srv/external-share";
const PERMISSIONS: Schemas["PermissionCode"][] = ["backups.read", "backups.write"];

interface Schedule {
  is_enabled: boolean;
  frequency: "daily" | "weekly";
  at_time: string;
  weekday: number | null;
  retained_count: number;
  external_copy?: unknown;
  lock_version: number;
}

interface Backup {
  backup_id: string;
  origin: "manual" | "scheduled";
  verification: "pending" | "passed" | "failed";
  is_retained: boolean;
  size_bytes: number;
}

const withoutVersion = (schedule: Schedule): Omit<Schedule, "lock_version"> => ({
  is_enabled: schedule.is_enabled,
  frequency: schedule.frequency,
  at_time: schedule.at_time,
  weekday: schedule.weekday,
  retained_count: schedule.retained_count,
  ...(schedule.external_copy === undefined ? {} : { external_copy: schedule.external_copy }),
});

test.beforeEach(async ({ request }) => {
  await compileAnswered(request, "/auth/callback", BACKUPS);
});

test("the schedule shipped is read without having been entered, set weekly from the screen, kept, refused from a version outdated [WF-ADM-0170-A] [US-2910]", async ({
  browser,
  page,
  playwright,
}) => {
  test.setTimeout(180_000);
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  const administrator = await accountAdministrator(browser, calls);
  const holder = await localAccount(browser, administrator);
  const headers = { Authorization: `Bearer ${await frontToken(browser, holder)}` };
  const current = async (): Promise<Schedule> => {
    const answer = await calls.get(SCHEDULE, { headers });
    expect(answer.status(), "GET backup-schedule").toBe(200);
    return (await answer.json()) as Schedule;
  };
  let shipped: Schedule | undefined;
  try {
    await administrator.give(holder.id, KEEPER, PERMISSIONS);
    shipped = await current();
    // What the platform ships, read before anything was entered: every path puts it back at its
    // end.
    expect(shipped).toMatchObject({
      is_enabled: true,
      frequency: "daily",
      at_time: "01:00",
      weekday: null,
      retained_count: 7,
    });
    expect(shipped.external_copy).toBeUndefined();

    await signIn(page, holder, GRID_ADDRESS);
    const section = page.getByRole("region", { name: "Planification", exact: true });
    await expect(section).toBeVisible();
    await untilHydrated(page);
    await expect(section).toContainText("Active");
    await expect(section).toContainText("Quotidienne");
    await expect(section).toContainText("01:00 UTC");
    await expect(section).toContainText("7 sauvegardes conservées");
    await expect(section).toContainText("Aucune");
    await expect(page.getByText("Maquette")).toHaveCount(0);

    // Set weekly, on a Wednesday, at 03:15 UTC, ten kept, from the version the form opened on.
    await section.getByRole("button", { name: "Modifier la planification" }).click();
    const form = page.getByRole("dialog", { name: "Modifier la planification" });
    await form.getByRole("combobox", { name: "Fréquence" }).selectOption("weekly");
    await form.getByRole("combobox", { name: "Jour" }).selectOption("3");
    await form.getByLabel("Heure (UTC)").fill("03:15");

    await form.getByLabel("Sauvegardes conservées").fill("10");
    await form.getByRole("button", { name: "Enregistrer" }).click();
    await expect(form).toBeHidden({ timeout: WORKING });
    await expect(section.getByRole("status")).toHaveText("Planification enregistrée.");
    await expect(section).toContainText("Hebdomadaire");
    await expect(section).toContainText("Mercredi");
    await expect(section).toContainText("03:15 UTC");
    await expect(section).toContainText("10 sauvegardes conservées");
    const written = await current();
    expect(written).toMatchObject({
      frequency: "weekly",
      weekday: 3,
      at_time: "03:15",
      retained_count: 10,
    });
    expect(written.lock_version).toBe(shipped.lock_version + 1);

    // Kept by the service: the page read anew shows it.
    await page.reload();
    const reread = page.getByRole("region", { name: "Planification", exact: true });
    await expect(reread).toContainText("Mercredi");
    await expect(reread).toContainText("03:15 UTC");
    await expect(reread).toContainText("10 sauvegardes conservées");

    // A form opened, then the schedule written elsewhere: the version it holds is outdated (412).
    await untilHydrated(page);
    await reread.getByRole("button", { name: "Modifier la planification" }).click();
    const stale = page.getByRole("dialog", { name: "Modifier la planification" });
    await expect(stale.getByLabel("Heure (UTC)")).toHaveValue("03:15");
    const elsewhere = await calls.put(SCHEDULE, {
      headers,
      data: { ...written, at_time: "04:45" },
    });
    expect(elsewhere.status()).toBe(200);
    await stale.getByLabel("Heure (UTC)").fill("05:00");
    await stale.getByRole("button", { name: "Enregistrer" }).click();
    await expect(stale.getByRole("alert")).toContainText(catalogue.errors.STALE_LOCK_VERSION, {
      timeout: WORKING,
    });
    await expect(stale).toBeVisible();
    expect((await current()).at_time).toBe("04:45");
  } finally {
    try {
      if (shipped !== undefined) {
        // Put back whole as it was shipped, from the version the service holds now.
        const now = await current();
        const whole = withoutVersion(shipped);
        const back = await calls.put(SCHEDULE, {
          headers,
          data: { ...whole, lock_version: now.lock_version },
        });
        expect(back.status(), "PUT backup-schedule, shipped value put back").toBe(200);
        expect(withoutVersion(await current())).toEqual(whole);
      }
    } finally {
      withdrawRoles(holder.email);
      await calls.dispose();
    }
  }
});

/**
 * The identifiers of the backups a grid lists, by the download each row offers, in the order
 * shown.
 */
async function listed(grid: Locator): Promise<string[]> {
  const links = grid.getByRole("link", { name: /^Télécharger la sauvegarde du / });
  return Promise.all(
    (await links.all()).map(
      async (link) =>
        new RegExp(`^${BACKUPS}/([^/?]+)/content`).exec(
          (await link.getAttribute("href")) ?? "",
        )?.[1] ?? "",
    ),
  );
}

/**
 * The backups a grid lists once it holds rows: a page opened on a sort shows its header before
 * its rows, so a read taken on the header alone finds none (#5005). Read once, then checked row
 * by row on the size of each.
 */
async function listedOnceFilled(grid: Locator): Promise<string[]> {
  await expect(
    grid.getByRole("link", { name: /^Télécharger la sauvegarde du / }).first(),
  ).toBeVisible({ timeout: WORKING });
  return listed(grid);
}

/**
 * The grid of backups the path opens, at the page size it imposes (`limit=10`): the size does not
 * depend on a `page_size` preference another path left on the shared platform.
 */
const GRID_PAGE = 10;
const GRID_ADDRESS = `${BACKUPS}?limit=${String(GRID_PAGE)}`;

/**
 * The time `listedAs` has: a page read anew is a navigation, then its hydration, its filters and
 * its rows. Six times `WORKING` keeps a margin for the navigation.
 */
const LISTED = 6 * WORKING;

/**
 * Wait until a grid shows the list the service answers for the filter its address carries, read by
 * the identifiers. The platform is shared: another path may take a backup between the answer and
 * the grid, so the grid is not required to equal the answer. It is required to be a state that only
 * the filtered list satisfies (#5043): every row it shows is one the answer holds, or one that did
 * not exist when the path began (`known` holds those that did, the backup of the path among them,
 * which the caller's filter excludes or keeps). The list before the filter shows the backup of the
 * path, the newest it knows: under a filter that excludes it, that grid does not satisfy the state.
 * A grid of no row satisfies it only when the answer holds none and the grid says so — the empty
 * row it shows under a filter —, never as it loads. It shows at least the rows of the answer the
 * page holds.
 *
 * The answer is read at each turn (`read`), and judged with the rows of that turn (#7003). Another
 * path may mark a backup, or the rotation remove one, once the grid is rendered: the grid does not
 * read again by itself. The page is read anew only when the rows fail the answer and that answer
 * is no longer the one last read before the grid was rendered — before the filter is chosen
 * (`choose`), then before each reload. An answer unchanged leaves the grid to follow in place:
 * while the answer has not changed, the reload never stands for a grid that does not update. An
 * answer gone and back again (another at the rendering, then the former one) is not seen, and the
 * wait ends at its timeout: an accepted case.
 */
async function listedAs(
  grid: Locator,
  filter: RegExp,
  read: () => Promise<string[]>,
  known: ReadonlySet<string>,
  choose: () => Promise<unknown>,
): Promise<void> {
  const page = grid.page();
  const empty = grid.getByText(catalogue.grid.empty);
  const first = grid.getByRole("link", { name: /^Télécharger la sauvegarde du / }).first();
  let rendered = String(await read());
  await choose();
  await expect(page).toHaveURL(filter, { timeout: WORKING });
  let reloads = 0;
  await expect
    .poll(
      async () => {
        const rows = await listed(grid);
        const answered = await read();
        const agreed =
          rows.length >= Math.min(answered.length, GRID_PAGE) &&
          (rows.length === 0
            ? await empty.isVisible()
            : rows.every((one) => answered.includes(one) || !known.has(one)));
        if (agreed) {
          return "as the service answers";
        }
        const seen = `rows ${String(rows)}; answer ${String(answered)}; reloads ${String(reloads)}`;
        if (String(answered) !== rendered) {
          rendered = String(answered);
          reloads += 1;
          await page.reload();
          await untilHydrated(page);
          await openFilters(page);
          await expect(first.or(empty)).toBeVisible({ timeout: WORKING });
        }
        return seen;
      },
      { timeout: LISTED, intervals: [2_000], message: `the rows of the list ${String(filter)}` },
    )
    .toBe("as the service answers");
}

/**
 * Whether the backups shown are in the order of their size, read at the service for each row: the
 * order of the screen is the order of the service, checked row by row, whatever backup another path
 * took beside the list. A backup the rotation removed since the grid was read (`undefined`) has no
 * size left to compare, and is passed over; two rows at least are compared when two are shown, so
 * that an order is never judged on one row of several (#7009).
 */
async function bySize(
  sizeOf: (id: string) => Promise<number | undefined>,
  shown: string[],
  order: "asc" | "desc",
): Promise<void> {
  const sizes = (await Promise.all(shown.map(sizeOf))).filter((size) => size !== undefined);
  expect(sizes.length, "the rows of the sorted page, read at the service").toBeGreaterThanOrEqual(
    Math.min(2, shown.length),
  );
  for (const [index, size] of sizes.entries()) {
    const previous = sizes[index - 1];
    if (previous !== undefined) {
      expect(
        order === "asc" ? previous <= size : previous >= size,
        `row ${String(index + 1)}: ${String(size)} bytes after ${String(previous)}, sorted ${order}`,
      ).toBe(true);
    }
  }
}

/** Whether a refusal of the start of a backup says one is running already, not a restoration. */
function aBackupRuns(problem: Schemas["Problem"]): boolean {
  return (
    problem.code === "STATE_FORBIDS_OPERATION" &&
    problem.params?.missing_condition === "no_backup_running"
  );
}

/** The row of a backup in the grid, known by its download. */
function rowOf(page: Page, id: string): Locator {
  return page
    .getByRole("grid", { name: "Sauvegardes" })
    .getByRole("row")
    .filter({ has: page.locator(`a[href^="${BACKUPS}/${id}/content"]`) });
}

test("a backup taken is listed, marked to keep and released, filtered and sorted by the service, and the locations of the copy are those the installation declares [WF-ADM-0170-A] [US-2910]", async ({
  browser,
  page,
  playwright,
}) => {
  // A backup by the worker, its verification: a minute or more, after one another path started.
  test.setTimeout(2 * BACKUP_DONE + 240_000 + 2 * LISTED);
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  const administrator = await accountAdministrator(browser, calls);
  const holder = await localAccount(browser, administrator);
  const headers = { Authorization: `Bearer ${await frontToken(browser, holder)}` };
  const backups = async (query = ""): Promise<Backup[]> => {
    const answer = await calls.get(`${API}/backups${query}`, { headers });
    expect(answer.status(), `GET backups${query}`).toBe(200);
    return ((await answer.json()) as { items: Backup[] }).items;
  };
  const backup = async (id: string): Promise<Backup> => {
    const answer = await calls.get(`${API}/backups/${id}`, { headers });
    expect(answer.status(), `GET backups/${id}`).toBe(200);
    return (await answer.json()) as Backup;
  };
  try {
    await administrator.give(holder.id, KEEPER, PERMISSIONS);
    const before = new Set((await backups("?limit=100")).map((one) => one.backup_id));

    // The backup of the path, taken by the worker, as « Sauvegarder maintenant » asks it. Another
    // path may have one running (`administrator-path.spec.ts`), which refuses the start (409,
    // `no_backup_running` lacking, nothing queued): started again until queued. Any other answer
    // fails the path at once (#7008): an error thrown by the callback of a poll is not retried.
    let task: string | undefined;
    await expect
      .poll(
        async () => {
          const started = await calls.post(`${API}/backups`, { headers });
          const status = started.status();
          if (status === 202) {
            task = ((await started.json()) as Schemas["BackgroundTaskRef"]).task_id;
            return status;
          }
          const body = await started.text();
          if (status !== 409 || !aBackupRuns(JSON.parse(body) as Schemas["Problem"])) {
            throw new Error(`POST backups answered ${String(status)}: ${body}`);
          }
          return status;
        },
        { timeout: BACKUP_DONE, intervals: [5_000], message: "POST backups, queued" },
      )
      .toBe(202);
    // The task names the backup it took where it gives its result (`result_url`,
    // `/api/v1/backups/{backup_id}`): the backup of the path, whatever others take beside it.
    let result: string | null | undefined;
    await expect
      .poll(
        async () => {
          const read = await calls.get(`${API}/tasks/${task ?? ""}`, { headers });
          const ref = (await read.json()) as Schemas["BackgroundTaskRef"];
          result = ref.result_url;
          return ref.status;
        },
        { timeout: 240_000, intervals: [2_000] },
      )
      .toBe("succeeded");
    const named = /^\/api\/v1\/backups\/([^/?]+)$/.exec(result ?? "")?.[1];
    expect(named, `the backup the task names, ${String(result)}`).toBeDefined();
    const id = named ?? "";
    const known = new Set([...before, id]);
    expect(await backup(id)).toMatchObject({
      origin: "manual",
      verification: "passed",
      is_retained: false,
    });

    await signIn(page, holder, GRID_ADDRESS);
    await untilHydrated(page);
    const grid = page.getByRole("grid", { name: "Sauvegardes" });
    await expect(page.getByText("Maquette")).toHaveCount(0);
    const row = rowOf(page, id);
    await expect(row).toContainText("Manuelle");
    await expect(row).toContainText("Vérifiée");

    // Marked to keep: the service keeps the marking, the page read anew shows it.
    await row.getByRole("button", { name: /^Conserver la sauvegarde du / }).click();
    await expect(
      page.getByRole("status").filter({ hasText: "est marquée à conserver" }),
    ).toBeVisible({ timeout: WORKING });
    await expect(row).toContainText("Marquée à conserver");
    expect((await backup(id)).is_retained).toBe(true);
    await page.reload();
    await untilHydrated(page);
    await expect(rowOf(page, id)).toContainText("Marquée à conserver");

    // Filtered by the marking, under the name of the contract: the backup is there marked, not
    // among those the rotation takes.
    await openFilters(page);
    const identifiers = async (query: string): Promise<string[]> =>
      (await backups(query)).map((one) => one.backup_id);
    await listedAs(
      grid,
      /is_retained=true/,
      () => identifiers("?is_retained=true&limit=100"),
      known,
      () =>
        page.getByRole("combobox", { name: "Conservation" }).selectOption({
          label: "Marquées à conserver",
        }),
    );
    await expect(rowOf(page, id)).toHaveCount(1);
    await page.getByRole("combobox", { name: "Conservation" }).selectOption({
      label: "Soumises à la rotation",
    });
    await expect(page).toHaveURL(/is_retained=false/, { timeout: WORKING });
    await expect(page.locator(`a[href^="${BACKUPS}/${id}/content"]`)).toHaveCount(0);
    await page.getByRole("combobox", { name: "Conservation" }).selectOption({
      label: "Toutes les sauvegardes",
    });
    await expect(page).not.toHaveURL(/is_retained/, { timeout: WORKING });

    // Filtered by the origin: the backup of the path is a manual one, no scheduled one.
    await listedAs(
      grid,
      /origins=scheduled/,
      () => identifiers("?origins=scheduled&limit=100"),
      known,
      () => pick(page, "Filtrer par déclenchement", "Planifiée"),
    );
    await expect(page.locator(`a[href^="${BACKUPS}/${id}/content"]`)).toHaveCount(0);
    await pick(page, "Filtrer par déclenchement", "Planifiée");
    await pick(page, "Filtrer par déclenchement", "Manuelle");
    await expect(page).toHaveURL(/origins=manual/, { timeout: WORKING });
    await expect(menuButton(page, "Filtrer par déclenchement")).toContainText("Manuelle");
    await expect(rowOf(page, id)).toHaveCount(1);

    // Sorted by size by the service: each row of the page no smaller (descending), then no larger
    // (ascending), than the one before it, as the service gives the size of each.
    await page.goto(`${BACKUPS}?limit=${String(GRID_PAGE)}&sort_by=size_bytes&sort_order=desc`);
    await untilHydrated(page);
    await expect(grid.getByRole("columnheader", { name: /^Taille/ })).toHaveAttribute(
      "aria-sort",
      "descending",
    );
    const sizeOf = async (one: string): Promise<number | undefined> => {
      const answer = await calls.get(`${API}/backups/${one}`, { headers });
      if (answer.status() === 404) {
        return undefined;
      }
      expect(answer.status(), `GET backups/${one}`).toBe(200);
      return ((await answer.json()) as Backup).size_bytes;
    };
    await bySize(sizeOf, await listedOnceFilled(grid), "desc");
    await page.goto(`${BACKUPS}?limit=${String(GRID_PAGE)}&sort_by=size_bytes&sort_order=asc`);
    await untilHydrated(page);
    await expect(grid.getByRole("columnheader", { name: /^Taille/ })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );
    await bySize(sizeOf, await listedOnceFilled(grid), "asc");

    // Released: « Ne plus conserver », kept by the service as well.
    await page.goto(GRID_ADDRESS);
    await untilHydrated(page);
    await rowOf(page, id)
      .getByRole("button", { name: /^Ne plus conserver la sauvegarde du / })
      .click();
    await expect(
      page.getByRole("status").filter({ hasText: "n’est plus marquée à conserver" }),
    ).toBeVisible({ timeout: WORKING });
    await expect(rowOf(page, id)).not.toContainText("Marquée à conserver");
    expect((await backup(id)).is_retained).toBe(false);

    // The locations of the copy: the one the platform of the paths declares, and no other. The
    // test of an unknown one is refused (404); a copy set to a location it does not declare is
    // refused at its field (422); the form of the schedule offers the one declared.
    const listing = await calls.get(LOCATIONS, { headers });
    expect(listing.status(), "GET external-backup-locations").toBe(200);
    expect(await listing.json()).toEqual([
      {
        name: LOCATION,
        kind: "mounted_share",
        description: "Partage monté du parcours de service, le volume external-share.",
      },
    ]);
    const tested = await calls.post(`${LOCATIONS}/ailleurs/test`, { headers, data: {} });
    expect(tested.status(), "POST external-backup-locations/ailleurs/test").toBe(404);
    const schedule = (await (await calls.get(SCHEDULE, { headers })).json()) as Schedule;
    const unknown = await calls.put(SCHEDULE, {
      headers,
      data: {
        ...schedule,
        external_copy: { is_enabled: true, location: "ailleurs", path: "a", retained_count: 7 },
      },
    });
    expect(unknown.status(), "PUT backup-schedule, a copy to an unknown location").toBe(422);
    const problem = (await unknown.json()) as { fields?: { pointer: string; code: string }[] };
    expect(problem.fields).toContainEqual(
      expect.objectContaining({
        pointer: "/external_copy/location",
        code: "UNKNOWN_EXTERNAL_BACKUP_LOCATION",
      }),
    );
    expect((await calls.get(SCHEDULE, { headers })).status()).toBe(200);
    await page.goto(GRID_ADDRESS);
    await untilHydrated(page);
    await page
      .getByRole("region", { name: "Planification", exact: true })
      .getByRole("button", { name: "Modifier la planification" })
      .click();
    const form = page.getByRole("dialog", { name: "Modifier la planification" });
    await expect(form.getByLabel("Sauvegardes conservées")).toBeVisible();
    await expect(form.getByLabel("Copie externe vers")).toContainText(LOCATION);
  } finally {
    withdrawRoles(holder.email);
    await calls.dispose();
  }
});

/** What the worker sees in a folder of the location: the volume has no path on the host. */
function onTheLocation(path: string): string[] {
  const worker = container("worker");
  try {
    return execFileSync("docker", ["exec", worker, "ls", `${FOLDER}/${path}`], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "pipe"],
    })
      .split("\n")
      .filter((name) => name !== "");
  } catch (error) {
    // The folder is written with the first copy: none yet. Any other failure is not an empty
    // folder.
    const said = (error as { stderr?: string }).stderr ?? "";
    if (said.includes("No such file or directory")) {
      return [];
    }
    throw error;
  }
}

/**
 * Whether the worker has ended the copy of a backup: read back, the folder turned, then
 * `backup_copy.made`. A copy refused is not tried again (`backup_copy.refused`): it throws at
 * once with the record, which names the reason (`failure`). The log is read from the moment the
 * backup was taken, on the clock of the containers, its two outputs, the worker writing its
 * records on the error one.
 */
function copyMade(id: string, since: string): boolean {
  const read = spawnSync("docker", ["logs", "--since", since, container("worker")], {
    encoding: "utf8",
    maxBuffer: 1 << 28,
  });
  expect(read.status, `docker logs of the worker: ${read.stderr}`).toBe(0);
  const records = `${read.stdout}\n${read.stderr}`.split("\n").filter((line) => line.includes(id));
  const refused = records.find((line) => line.includes("backup_copy.refused"));
  if (refused !== undefined) {
    throw new Error(`the copy was refused: ${refused}`);
  }
  return records.some((line) => line.includes("backup_copy.made"));
}

/**
 * Remove the folder a path wrote on the location, that one alone, nothing to do when it wrote none.
 * A removal that fails fails the path without throwing: it neither hides the failure of the path
 * nor stops the rest of its end.
 */
function removeFromTheLocation(path: string): void {
  let failure: unknown;
  try {
    execFileSync("docker", ["exec", container("worker"), "rm", "-r", "-f", `${FOLDER}/${path}`], {
      stdio: ["ignore", "pipe", "pipe"],
    });
  } catch (error) {
    failure = error;
  }
  expect.soft(failure, `${FOLDER}/${path} removed from the location`).toBeUndefined();
}

/**
 * Deposit what is due, as the planners do every five minutes: the container of the worker has the
 * settings.
 */
function planDue(): void {
  execFileSync("docker", ["exec", container("worker"), "waterfall-worker", "schedule"], {
    stdio: "ignore",
  });
}

/** The name of the copy of a backup: its date, in universal time (`copy_name` of the service). */
const copyName = (takenAt: string): string =>
  `waterfall-backup-${new Date(takenAt)
    .toISOString()
    .replace(/\.\d+Z$/, "Z")
    .replaceAll(/[-:]/g, "")}.tar`;

test("the copy of a schedule to a declared location is chosen, its location tested (« fichier témoin écrit puis effacé »), kept and found on the location [WF-ADM-0170-A] [US-2910]", async ({
  browser,
  page,
  playwright,
}) => {
  // A scheduled backup by the worker, its verification, its copy: a minute or two, after the
  // minute the schedule is set to.
  test.setTimeout(SCHEDULED_BACKUP_COPIED + BACKUP_DONE + 2 * WORKING);
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  const administrator = await accountAdministrator(browser, calls);
  const holder = await localAccount(browser, administrator);
  const headers = { Authorization: `Bearer ${await frontToken(browser, holder)}` };
  const current = async (): Promise<Schedule> => {
    const answer = await calls.get(SCHEDULE, { headers });
    expect(answer.status(), "GET backup-schedule").toBe(200);
    return (await answer.json()) as Schedule;
  };
  const scheduled = async (): Promise<(Backup & { taken_at: string })[]> => {
    const answer = await calls.get(`${API}/backups?origins=scheduled&limit=100`, { headers });
    expect(answer.status(), "GET backups, scheduled").toBe(200);
    return ((await answer.json()) as { items: (Backup & { taken_at: string })[] }).items;
  };
  const folder = `parcours-${String(Date.now())}`;
  let shipped: Schedule | undefined;
  try {
    await administrator.give(holder.id, KEEPER, PERMISSIONS);
    shipped = await current();
    const before = new Set((await scheduled()).map((one) => one.backup_id));

    await signIn(page, holder, GRID_ADDRESS);
    await untilHydrated(page);
    const section = page.getByRole("region", { name: "Planification", exact: true });
    await section.getByRole("button", { name: "Modifier la planification" }).click();
    const form = page.getByRole("dialog", { name: "Modifier la planification" });

    // The location chosen, its folder given, then tested: the service writes a witness file on it
    // and erases it.
    await form.getByLabel("Copie externe vers").selectOption(LOCATION);
    await form.getByLabel("Dossier dans l’emplacement").fill(folder);
    await form.getByRole("textbox", { name: "Copies gardées" }).fill("7");
    await form.getByRole("button", { name: "Tester l’emplacement" }).click();
    await expect(form.getByRole("status")).toContainText(`« ${LOCATION} » éprouvé le`, {
      timeout: WORKING,
    });
    await expect(form.getByRole("status")).toContainText(
      `dossier ${folder} : le fichier témoin a été écrit puis effacé.`,
    );
    expect(onTheLocation(folder), "the witness file is erased").toEqual([]);

    // Due at the next minute, with a margin to save before it: the occurrence must come after the
    // writing of the schedule (`backup_is_due`).
    // At least forty seconds of margin: the next minute, or the one after it.
    const ahead = new Date(Date.now() + (new Date().getUTCSeconds() > 20 ? 120_000 : 60_000));
    ahead.setUTCSeconds(0, 0);
    const at = ahead.toISOString().slice(11, 16);
    await form.getByLabel("Heure (UTC)").fill(at);
    await form.getByRole("button", { name: "Enregistrer" }).click();
    await expect(form).toBeHidden({ timeout: WORKING });
    await expect(section.getByRole("status")).toHaveText("Planification enregistrée.");
    await expect(section).toContainText(`Vers ${LOCATION}, dossier ${folder}`);

    // Saved before the minute, or the occurrence is tomorrow's and nothing would be deposited.
    expect(
      Date.now(),
      `the schedule was saved after ${at} UTC, the minute it is due: the runner is too slow`,
    ).toBeLessThan(ahead.getTime());

    // The copy kept by the service: the schedule read anew carries it, and the page too.
    const written = await current();
    expect(written).toMatchObject({
      at_time: at,
      external_copy: { is_enabled: true, location: LOCATION, path: folder, retained_count: 7 },
    });
    await page.reload();
    await expect(page.getByRole("region", { name: "Planification", exact: true })).toContainText(
      `Vers ${LOCATION}, dossier ${folder}`,
    );

    // The minute passed, the planners' command deposits the backup due; the worker takes it,
    // verifies it, and copies it.
    let taken: (Backup & { taken_at: string }) | undefined;
    await expect
      .poll(
        async () => {
          if (taken === undefined && Date.now() > ahead.getTime()) {
            planDue();
          }
          taken = (await scheduled()).find((one) => !before.has(one.backup_id));
          return taken?.verification;
        },
        { timeout: SCHEDULED_BACKUP_COPIED, intervals: [5_000] },
      )
      .toBe("passed");
    const name = copyName(taken?.taken_at ?? "");
    // The file stands there once renamed, before the worker reads it back and turns the folder: a
    // removal then would have the copy refused. The end of the copy is awaited first.
    await expect
      .poll(() => copyMade(taken?.backup_id ?? "", taken?.taken_at ?? ""), {
        timeout: BACKUP_DONE,
        intervals: [2_000],
        message: "backup_copy.made in the log of the worker",
      })
      .toBe(true);
    expect(onTheLocation(folder)).toEqual([name]);
  } finally {
    try {
      if (shipped !== undefined) {
        // Put back whole as it was shipped, without the copy, from the version held now.
        const now = await current();
        const whole = withoutVersion(shipped);
        const back = await calls.put(SCHEDULE, {
          headers,
          data: { ...whole, lock_version: now.lock_version },
        });
        expect(back.status(), "PUT backup-schedule, shipped value put back").toBe(200);
        expect(withoutVersion(await current())).toEqual(whole);
      }
    } finally {
      // Once the schedule is put back: a copy not begun yet reads it, and is not made. A path that
      // failed before the end of the copy was told does not wait for one under way: the removal
      // may have it refused, or come before it writes its file.
      removeFromTheLocation(folder);
      withdrawRoles(holder.email);
      await calls.dispose();
    }
  }
});
