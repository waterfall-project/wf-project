// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { example, fakeClient } from "@/test/fixtures";
import { keysOf, PREFERENCES } from "@/test/grid-preferences";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import type { GridPreferences } from "./settings";

// « Colonnes par défaut » (US-3720): the menu of the columns of a grid, which rewrites the
// settings of the grid — and nothing else of what the account keeps for it. The server of Next, as
// far as the grid needs it: the fake back behind serverClient, which the action recording the
// settings calls.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const planning = example("nodes_planning") as NodeList;

// An account that knows every column of the planning, shows them all, widened the name, and kept
// filters, a size of pages and a panel of the filters open: what the default columns must not
// touch.
const CUSTOM: GridPreferences = {
  hidden_columns: ["timelines"],
  known_columns: keysOf(PLANNING_GRID.columns),
  column_widths: { label: 400, duration: 120 },
  filters: { search: "revue" },
  page_size: 25,
  filters_open: true,
};

/** The grid of the planning, under the preferences given, in a language. */
function grid(preferences: GridPreferences, locale: Locale) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={preferences}
      />
    </NextIntlClientProvider>
  );
}

/** Whether the grid shows the column of a heading. */
function shown(heading: string): boolean {
  return screen.queryByRole("columnheader", { name: heading }) !== null;
}

describe("the default columns of a grid", () => {
  // `WF-IHM-0060-A` : « Les colonnes masquées et les largeurs choisies sont retrouvées à la
  // réouverture » ; propre à l'US, « Colonnes par défaut » rétablit visibilité et largeurs.
  it("restore the columns hidden by default and the widths, and record those alone [WF-IHM-0060-A]", async () => {
    const client = fakeClient({ [PREFERENCES]: "preferences" });
    server.client = client;
    render(grid(CUSTOM, "fr"));
    expect(shown("Description")).toBe(true);
    expect(shown("Calculé Marge")).toBe(true);
    expect(shown("Avancement")).toBe(true);
    expect(shown("Démarrée le")).toBe(true);

    await userEvent.click(screen.getByRole("button", { name: "Colonnes" }));
    await userEvent.click(
      within(screen.getByRole("menu")).getByRole("menuitem", { name: "Colonnes par défaut" }),
    );
    expect(shown("Description")).toBe(false);
    expect(shown("Calculé Marge")).toBe(false);
    expect(shown("Avancement")).toBe(false);
    expect(shown("Démarrée le")).toBe(false);
    expect(shown("Durée")).toBe(true);
    expect(shown("Prédécesseurs")).toBe(true);

    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PREFERENCES)).toHaveLength(1);
    });
    const [call] = client.calls;
    const recorded = (call?.body as { grids: { planning: GridPreferences } }).grids.planning;
    // The columns hidden by default — those of the config, and the differences to a base, which a
    // grid offers and hides — every column known, no width; the filters, the size of the pages and
    // the panel as the account kept them.
    const { hidden_columns: hidden = [], known_columns: known = [], ...rest } = recorded;
    expect(rest).toEqual({
      column_widths: {},
      filters: { search: "revue" },
      page_size: 25,
      filters_open: true,
    });
    const byDefault = PLANNING_GRID.columns
      .filter((column) => column.hidden === true)
      .map((column) => column.key);
    expect(hidden.filter((key) => !key.startsWith("delta_"))).toEqual(byDefault);
    expect(hidden.filter((key) => key.startsWith("delta_"))).not.toEqual([]);
    // Every column known, once: those of the config and the columns of difference the grid offers.
    const differences = hidden.filter((key) => key.startsWith("delta_"));
    expect([...known].sort()).toEqual([...keysOf(PLANNING_GRID.columns), ...differences].sort());
  });

  it("are offered in English too, after the columns", async () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    render(grid(CUSTOM, "en"));
    await userEvent.click(screen.getByRole("button", { name: "Columns" }));
    const items = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expect(items.map((item) => item.textContent)).toEqual(["Default columns"]);
  });
});
