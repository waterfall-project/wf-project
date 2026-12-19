// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { COST_IMPORT_GRID_KEY } from "@/components/costs/address";
import { NO_IMPORT_FILTERS } from "@/components/costs/import-address";
import { type CostImport, ImportJournal } from "@/components/costs/import-journal";
import { ImportList } from "@/components/exchanges/import-list";
import { IMPORT_GRID_KEY } from "@/components/exchanges/offers";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { ListPages } from "./list-pages";
import { PendingAddress } from "./pending-address";
import { pageSizeOf } from "./query";
import type { GridPreferences } from "./settings";

// The server of Next, as far as the journals need it: the fake back, which keeps the settings of
// the grids, the address the journal reads and the navigations it asks.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ path: "/screen", search: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => page.path,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const journal = example("cost_imports") as { items: CostImport[] };
const listed = example("imports") as { items: React.ComponentProps<typeof ImportList>["imports"] };

/** The journal of the imports of actual costs, a hundred and twenty entries held. */
function costJournal(limit: number, kept?: GridPreferences) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ImportJournal
          imports={journal.items}
          page={{ limit, offset: 0, total: 120 }}
          query={{ sort: undefined, search: undefined, size: pageSizeOf(limit) }}
          preferences={kept}
          filters={NO_IMPORT_FILTERS}
          authors={[]}
          narrowed={false}
          panel={null}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The imports of a project, with the way through their pages, a hundred and twenty held. */
function projectImports(limit: number, kept?: GridPreferences) {
  const meta = { limit, offset: 0, total: 120 };
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ImportList
          imports={listed.items}
          total={120}
          current={undefined}
          start="/screen"
          query={{ sort: undefined, search: undefined, size: pageSizeOf(limit) }}
          preferences={kept}
        >
          <ListPages
            list={{ page: "offset", size: "limit", reads: ["limit"] }}
            texts="actualCosts.pages.exchanges"
            page={meta}
            shown={listed.items.length}
          />
        </ImportList>
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The calls the settings of the grids were written by. */
function writes(): FakeClient["calls"] {
  return (server.client as FakeClient).calls.filter(
    ({ route }) => route === "PATCH /me/preferences",
  );
}

beforeEach(() => {
  page.search = "";
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
});

afterEach(() => {
  router.push.mockReset();
});

/** A record that holds at least these fields, for the grid's own settings the test leaves aside. */
function containing(fields: Record<string, unknown>): unknown {
  return expect.objectContaining(fields) as unknown;
}

describe("the number of rows per page of the journal of the imports of actual costs", () => {
  it("is offered beside its pages, named after the journal, and written in the address under its own name, back to its first page [WF-IHM-0060-A] [US-4670]", async () => {
    page.search = "offset=50&imports_offset=50";
    const { container } = render(costJournal(50));
    const choice = screen.getByRole("combobox", {
      name: "Lignes par page de «\u00a0Journal des imports\u00a0»",
    });
    expect(choice).toHaveValue("50");
    await expectAccessible(container);
    await userEvent.selectOptions(choice, "25");
    expect(router.push).toHaveBeenLastCalledWith("/screen?offset=50&imports_limit=25", {
      scroll: false,
    });
  });

  it("is recorded under the key of the journal once the address shows it, the rest of what the account kept sent back as it came [WF-IHM-0060-A] [US-4670]", async () => {
    page.search = "imports_limit=25";
    const kept: GridPreferences = { hidden_columns: ["actor"], page_size: 50 };
    render(costJournal(25, kept));
    await waitFor(() => {
      expect(writes()).toHaveLength(1);
    });
    // A grid records its size with the settings it keeps; what the account kept for it stays.
    expect(writes()[0]?.body).toEqual({
      grids: { [COST_IMPORT_GRID_KEY]: containing({ hidden_columns: ["actor"], page_size: 25 }) },
    });
  });

  it("records nothing when the size shown is the one kept, or the address names none [WF-IHM-0060-A]", async () => {
    page.search = "imports_limit=25";
    const { unmount } = render(costJournal(25, { page_size: 25 }));
    unmount();
    page.search = "";
    render(costJournal(50));
    // The effects having run and their calls settled, nothing was sent.
    await act(async () => {
      await Promise.resolve();
    });
    expect(writes()).toEqual([]);
  });
});

describe("the number of rows per page of the imports of a project", () => {
  it("is offered beside the pages, written in the address as `limit` [WF-IHM-0060-A]", async () => {
    render(projectImports(50));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Lignes par page" }), "100");
    expect(router.push).toHaveBeenLastCalledWith("/screen?limit=100", { scroll: false });
  });

  it("is kept apart from the other journal's, in the address and in the settings of the grids, when both are shown [WF-IHM-0060-A] [US-4670]", async () => {
    page.search = "imports_limit=25&limit=100";
    render(
      <>
        {costJournal(25)}
        {projectImports(100)}
      </>,
    );
    await userEvent.selectOptions(
      screen.getByRole("combobox", {
        name: "Lignes par page de «\u00a0Journal des imports\u00a0»",
      }),
      "50",
    );
    expect(router.push).toHaveBeenLastCalledWith("/screen?imports_limit=50&limit=100", {
      scroll: false,
    });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Lignes par page" }), "50");
    expect(router.push).toHaveBeenLastCalledWith("/screen?imports_limit=25&limit=50", {
      scroll: false,
    });
    await waitFor(() => {
      expect(writes()).toHaveLength(2);
    });
    expect(writes().map(({ body }) => body)).toEqual(
      expect.arrayContaining([
        { grids: { [COST_IMPORT_GRID_KEY]: containing({ page_size: 25 }) } },
        { grids: { [IMPORT_GRID_KEY]: containing({ page_size: 100 }) } },
      ]),
    );
  });

  it("is recorded under the key of the imports once the address shows it, fifty as any size that is not the default of ten [WF-IHM-0060-A]", async () => {
    page.search = "limit=50";
    render(projectImports(50));
    await waitFor(() => {
      expect(writes()).toHaveLength(1);
    });
    expect(writes()[0]?.body).toEqual({
      grids: { [IMPORT_GRID_KEY]: containing({ page_size: 50 }) },
    });
  });
});
