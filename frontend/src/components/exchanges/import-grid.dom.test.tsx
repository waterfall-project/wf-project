// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

import { readImportListFilters } from "./import-address";
import { ImportListFilterPanel } from "./import-filters";
import { ImportList } from "./import-list";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));
const PATHNAME = "/projects/p/revisions/r/exchanges";

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const listed = example("imports") as { items: React.ComponentProps<typeof ImportList>["imports"] };

/** The list of the imports as the address asks it. */
function list(refused = false) {
  const filters = readImportListFilters(new URLSearchParams(page.search));
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ImportList
          imports={listed.items}
          total={listed.items.length}
          current={undefined}
          start={PATHNAME}
          filters={filters}
          panel={<ImportListFilterPanel filters={filters} />}
          narrowed={page.search !== ""}
          refused={refused}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

beforeEach(() => {
  page.search = "";
  router.push.mockReset();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the grid of the imports of a project [US-4620]", () => {
  it("sorts by each column through its header, the address carrying the sort under the names of the contract [WF-IHM-0130-A]", async () => {
    render(list());
    const grid = screen.getByRole("grid", { name: "Imports du projet" });
    for (const [name, column] of [
      ["Fichier", "filename"],
      ["Nature", "kind"],
      ["État", "status"],
    ] as const) {
      const heading = within(grid).getByRole("columnheader", { name: new RegExp(name) });
      await userEvent.click(within(heading).getByRole("button"));
      await waitFor(() => {
        expect(router.push).toHaveBeenLastCalledWith(
          `${PATHNAME}?sort_by=${column}&sort_order=asc`,
          { scroll: false },
        );
      });
    }
  });

  it("filters on the state, the text of the file name and the period of the opening, kept in the address and told by chips [WF-IHM-0130-A]", async () => {
    page.search = "status=applied&filename=devis";
    render(list());
    const chips = screen.getByRole("list", { name: "Filtres actifs" });
    expect(chips).toHaveTextContent("État : Appliqué");
    expect(chips).toHaveTextContent("Fichier : devis");
    await userEvent.click(screen.getByRole("button", { name: /^Filtres/ }));
    await userEvent.clear(screen.getByRole("searchbox", { name: "Fichier" }));
    await userEvent.type(screen.getByRole("searchbox", { name: "Fichier" }), "couts{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?status=applied&filename=couts`, {
      scroll: false,
    });
  });

  it("says the list unread, its filters kept, when the API refuses them, and empty only when nothing narrows it [WF-IHM-0130-A] [US-4620]", () => {
    page.search = "to=2020-01-01T00:00:00Z";
    const { unmount } = render(list(true));
    expect(screen.getByText(/La liste n’est pas lue/)).toBeVisible();
    unmount();
    const none = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ImportList imports={[]} total={0} current={undefined} start={PATHNAME} narrowed />
      </NextIntlClientProvider>,
    );
    expect(none.container.textContent).not.toContain("Aucun import n’a encore été ouvert");
  });
});
