// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The grid of the hourly rates read for an activity (EP-43, US-4160/L2, WF-REF-0210): the cell that
 * tells its own rate from the default rate it takes over, the entry that sets an own rate, the
 * emptied cell that removes it, and the choice above the grid. The exemples are those of the jeu à
 * part of the contract: two activities, NUC « Nucléaire » and FER « Ferroviaire ».
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  type FakeTiming,
  fakeClient,
  type Problem,
} from "@/test/fixtures";

import { RateActivityChoice } from "./rate-activity";
import type { RateSort } from "./rate-columns";
import { type HourlyRateGrid, RateGrid } from "./rate-grid";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/reference/costs",
  useSearchParams: () => new URLSearchParams(page.search),
}));

const RATE = "PUT /reference/cost-categories/{cost_category_id}/hourly-rates/{year}";
const REMOVAL = "DELETE /reference/cost-categories/{cost_category_id}/hourly-rates/{year}";
const NUCLEAR = "01926f3a-7c00-7000-8000-000000003100";
const RAIL = "01926f3a-7c00-7000-8000-000000003101";
const STUDIES = "01926f3a-7c00-7000-8000-000000000442";
/** The rates NUC resolves: ESS the default taken over, ETU and MON its own. */
const nuclear = example("activities/hourly_rate_grid_own_rates") as HourlyRateGrid;
/** The rates FER resolves: ESS its own, ETU the default taken over, MON none. */
const rail = example("activities/hourly_rate_grid_default_taken") as HourlyRateGrid;
const ESS = 0;
const ETU = 1;
const MON = 2;
const NO_QUERY: GridQuery<RateSort> = { sort: undefined, search: undefined, size: undefined };

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient({ "PATCH /me/preferences": "preferences", ...answers }, timing);
  server.client = client;
  return client;
}

/** The grid of the rates read for an activity, in French. */
function rates(rows: HourlyRateGrid, activity: string | undefined, query = NO_QUERY) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RateGrid
        grid={rows}
        currency="EUR"
        editable
        query={query}
        preferences={undefined}
        activity={activity}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a year. */
function cell(row: number, year: number): HTMLElement {
  const found = screen
    .getByRole("grid")
    .querySelector<HTMLElement>(
      `td[data-row="${row.toString()}"][data-column="year_${year.toString()}"]`,
    );
  if (found === null) {
    throw new Error(`no cell of ${year.toString()} in the row ${row.toString()}`);
  }
  return found;
}

/** Wait until a cell no longer shows a write under way. */
async function answered(row: number, year: number) {
  await vi.waitFor(() => {
    expect(cell(row, year)).not.toHaveAttribute("aria-busy");
  });
}

/** What the grid sent to an operation: the path, the query and the body. */
function sent(client: FakeClient, route: string) {
  return client.calls
    .filter((call) => call.route === route)
    .map((call) => ({
      path: call.path,
      query: Object.fromEntries(call.query),
      body: call.body,
    }));
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  router.push.mockClear();
  refresh.mockClear();
  page.search = "";
});

describe("the grid of the rates read for an activity", () => {
  it("shows the own rate of the activity and the default rate it takes over, each told as such: 120 for the activity that has its own, 100 for the one that has none [WF-REF-0210-A]", () => {
    serve();
    const { unmount } = render(rates(nuclear, NUCLEAR));
    // [US-4160] NUC: the studies at its own 120; the tests at the default 82, which it takes over.
    expect(cell(ETU, 2026)).toHaveTextContent(/^120,00 \(taux propre\)$/);
    expect(cell(ETU, 2026).querySelector("[data-rate]")).toHaveAttribute("data-rate", "own");
    expect(cell(ESS, 2027)).toHaveTextContent(/^82,00 \(taux par défaut repris\)$/);
    expect(cell(ESS, 2027).querySelector("[data-rate]")).toHaveAttribute("data-rate", "taken");
    // An own rate where the default one is missing; and the empty cell, which is no rate.
    expect(cell(MON, 2026)).toHaveTextContent(/^110,00 \(taux propre\)$/);
    expect(cell(MON, 2027)).toHaveTextContent(/^$/);
    unmount();
    // FER: the studies take over the default rate of 100.
    render(rates(rail, RAIL));
    expect(cell(ETU, 2026)).toHaveTextContent(/^100,00 \(taux par défaut repris\)$/);
    expect(cell(ESS, 2026)).toHaveTextContent(/^90,00 \(taux propre\)$/);
  });

  it("shows the default rate as before, with no mark, when it is read for none [WF-REF-0200-A]", () => {
    serve();
    render(rates(nuclear, undefined));
    expect(cell(ETU, 2026)).toHaveTextContent(/^120,00$/);
    expect(screen.getByRole("grid").querySelector("[data-rate]")).toBeNull();
  });

  it("sets an own rate where the cell takes the default rate over, without a version, for the activity [WF-REF-0210-A]", async () => {
    const client = serve({ [RATE]: "activities/hourly_rate_own_entered" });
    render(rates(rail, RAIL));
    cell(ETU, 2027).focus();
    await userEvent.keyboard("120{Enter}");
    await answered(ETU, 2027);
    // The rate the server answered carries the activity: the cell now tells it its own.
    expect(cell(ETU, 2027)).toHaveTextContent(/^120,00 \(taux propre\)$/);
    expect(sent(client, RATE)).toEqual([
      {
        path: `/reference/cost-categories/${STUDIES}/hourly-rates/2027`,
        query: { activity_id: RAIL },
        body: { amount: "120" },
      },
    ]);
  });

  it("sets an own rate where the default one is missing, and corrects an own rate with its own version [WF-REF-0210-A]", async () => {
    const client = serve({ [RATE]: "activities/hourly_rate_own_entered" });
    render(rates(nuclear, NUCLEAR));
    // The studies of 2027 hold their own rate, at the version 1.
    cell(ETU, 2027).focus();
    await userEvent.keyboard("130{Enter}");
    await answered(ETU, 2027);
    expect(sent(client, RATE).map(({ query, body }) => ({ query, body }))).toEqual([
      { query: { activity_id: NUCLEAR }, body: { amount: "130", lock_version: 1 } },
    ]);
  });

  it("removes the own rate when its cell is emptied, with the version read, and reads the page anew [WF-REF-0210-A]", async () => {
    const client = serve({ [REMOVAL]: { status: 204 } });
    render(rates(nuclear, NUCLEAR));
    cell(ETU, 2026).focus();
    await userEvent.keyboard("{F2}");
    await userEvent.clear(screen.getByRole("textbox", { name: "2026" }));
    await userEvent.keyboard("{Enter}");
    await answered(ETU, 2026);
    expect(sent(client, REMOVAL)).toEqual([
      {
        path: `/reference/cost-categories/${STUDIES}/hourly-rates/2026`,
        query: { activity_id: NUCLEAR, lock_version: "2" },
        body: undefined,
      },
    ]);
    // The grid computes no rate: the cell is empty until the page read anew says the default one.
    expect(cell(ETU, 2026)).toHaveTextContent(/^$/);
    expect(refresh).toHaveBeenCalled();
    expect(sent(client, RATE)).toEqual([]);
  });

  it("lets the late answer of an entry under way restore nothing of the own rate removed meanwhile [WF-REF-0210-A]", async () => {
    // [US-4160] The entry is held while the removal of the same cell is asked: the late answer of
    // the entry comes before the removal, and must leave the cell as the removal then leaves it.
    let release: () => void = () => undefined;
    const gate = new Promise<void>((settle) => {
      release = settle;
    });
    const client = serve(
      { [RATE]: "activities/hourly_rate_own_entered", [REMOVAL]: { status: 204 } },
      { hold: (route) => (route === RATE ? gate : undefined) },
    );
    render(rates(nuclear, NUCLEAR));
    cell(ETU, 2026).focus();
    await userEvent.keyboard("130{Enter}");
    await vi.waitFor(() => {
      expect(sent(client, RATE)).toHaveLength(1);
    });
    cell(ETU, 2026).focus();
    await userEvent.keyboard("{F2}");
    await userEvent.clear(screen.getByRole("textbox", { name: "2026" }));
    await userEvent.keyboard("{Enter}");
    // The cells of a row leave one after the other: the removal waits for the entry's answer.
    expect(sent(client, REMOVAL)).toHaveLength(0);
    release();
    await vi.waitFor(() => {
      expect(sent(client, REMOVAL)).toHaveLength(1);
    });
    await answered(ETU, 2026);
    // The cell stays the one the removal left, whatever rate the late entry answered.
    expect(cell(ETU, 2026)).toHaveTextContent(/^$/);
    expect(cell(ETU, 2026).querySelector("[data-rate]")).toBeNull();
  });

  it("removes nothing from a cell that shows the default rate taken over, and leaves it as it was [WF-REF-0210-A]", async () => {
    const client = serve({ [REMOVAL]: { status: 204 } });
    render(rates(nuclear, NUCLEAR));
    cell(ESS, 2027).focus();
    await userEvent.keyboard("{F2}");
    await userEvent.clear(screen.getByRole("textbox", { name: "2027" }));
    await userEvent.keyboard("{Enter}");
    await answered(ESS, 2027);
    expect(client.calls.filter((call) => call.route === REMOVAL)).toEqual([]);
    expect(cell(ESS, 2027)).toHaveTextContent(/^82,00 \(taux par défaut repris\)$/);
    expect(screen.queryByRole("alert")?.textContent).toBeUndefined();
  });

  it("says the removal refused for a version another one made stale, the cell kept as it was [US-4160]", async () => {
    serve({
      [REMOVAL]: {
        problem: example("activities/hourly_rate_own_removal_stale") as Problem & { status: 412 },
      },
    });
    render(rates(nuclear, NUCLEAR));
    cell(ETU, 2026).focus();
    await userEvent.keyboard("{F2}");
    await userEvent.clear(screen.getByRole("textbox", { name: "2026" }));
    await userEvent.keyboard("{Enter}");
    await answered(ETU, 2026);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(cell(ETU, 2026)).toHaveTextContent(/^120,00 \(taux propre\)$/);
  });

  it("keeps the columns it added for the default rate and for each activity, empty, as the same columns [WF-REF-0210-A]", async () => {
    serve();
    const { rerender } = render(rates(nuclear, NUCLEAR));
    const form = screen.getByRole("form", { name: "Ajouter une année à la grille" });
    await userEvent.type(within(form).getByRole("textbox", { name: "Année" }), "2031");
    await userEvent.click(within(form).getByRole("button", { name: "Ajouter la colonne" }));
    expect(cell(ETU, 2031)).toHaveTextContent(/^$/);
    // Read for another activity, and for the default rate: the column stands, empty.
    rerender(rates(rail, RAIL));
    expect(cell(ETU, 2031)).toHaveTextContent(/^$/);
    rerender(rates(nuclear, undefined));
    expect(cell(ESS, 2031)).toHaveTextContent(/^$/);
  });

  it("sorts and pages as under the default rate, the activity kept in the address [WF-REF-0210-A]", async () => {
    serve();
    page.search = `activity_id=${NUCLEAR}`;
    const paged: HourlyRateGrid = {
      ...nuclear,
      rows: nuclear.rows.slice(0, 2),
      meta: { limit: 2, offset: 0, total: 3 },
    };
    render(rates(paged, NUCLEAR));
    await userEvent.click(
      within(screen.getByRole("grid"))
        .getAllByRole("columnheader")
        .find((header) => header.textContent === "2026")
        ?.querySelector("button") as HTMLElement,
    );
    const address = String(router.push.mock.calls.at(-1)?.[0]);
    expect(address).toContain(`activity_id=${NUCLEAR}`);
    expect(address).toContain("sort_by=rate.2026");
    expect(screen.getByRole("link", { name: /^Suivant/ })).toHaveAttribute(
      "href",
      expect.stringContaining(`activity_id=${NUCLEAR}`),
    );
  });
});

describe("the choice of the activity the rates are read for", () => {
  const activities = [
    { id: RAIL, code: "FER", label: "Ferroviaire", active: true },
    { id: NUCLEAR, code: "NUC", label: "Nucléaire", active: true },
  ];

  function choice(chosen: string | undefined, list = activities) {
    return (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <RateActivityChoice activities={list} chosen={chosen} />
      </NextIntlClientProvider>
    );
  }

  it("offers « Taux par défaut » and each active activity, the default rate chosen first [WF-REF-0210-A]", () => {
    render(choice(undefined));
    const select = screen.getByRole("combobox", { name: "Activité" });
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Taux par défaut", "FER · Ferroviaire", "NUC · Nucléaire"]);
    expect(select).toHaveValue("");
  });

  it("marks « désactivée » the deactivated activity the address names, which stays offered to be chosen [WF-REF-0210-A]", () => {
    page.search = `activity_id=${RAIL}`;
    render(
      choice(RAIL, [
        { id: RAIL, code: "FER", label: "Ferroviaire", active: false },
        { id: NUCLEAR, code: "NUC", label: "Nucléaire", active: true },
      ]),
    );
    const select = screen.getByRole("combobox", { name: "Activité" });
    expect(select).toHaveValue(RAIL);
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Taux par défaut", "FER · Ferroviaire (désactivée)", "NUC · Nucléaire"]);
  });

  it("shows the activity the address names chosen, and asks the server for another by the address, back to the first page [WF-REF-0210-A]", async () => {
    page.search = `activity_id=${NUCLEAR}&offset=50`;
    render(choice(NUCLEAR));
    const select = screen.getByRole("combobox", { name: "Activité" });
    expect(select).toHaveValue(NUCLEAR);
    await userEvent.selectOptions(select, RAIL);
    const address = String(router.push.mock.calls.at(-1)?.[0]);
    expect(address).toContain(`activity_id=${RAIL}`);
    expect(address).not.toContain("offset=");
    await userEvent.selectOptions(select, "");
    expect(String(router.push.mock.calls.at(-1)?.[0])).not.toContain("activity_id");
  });

  it("is absent while the reference holds no active activity, and the grid is that of before [WF-REF-0200-A]", () => {
    render(choice(undefined, []));
    expect(screen.queryByRole("combobox")).toBeNull();
  });
});
