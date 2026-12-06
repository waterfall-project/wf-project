// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { vi } from "vitest";

import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import type { ListPage } from "@/navigation/pages";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
} from "@/test/fixtures";
import { found } from "@/test/example-rows";
import type { CostCategory, CostType } from "@/components/reference/cost-grids";
import { type NatureChoice, natureChoice } from "@/components/reference/cost-kinds";
import { CostCategoryList, CostTypeList } from "@/components/reference/cost-lists";
import { address, refresh, router, server } from "@/test/cost-lists-state";

// What the tests of the lists of natures and categories share: the server of Next as far as they
// need it (the fake back, the page rendered again once an object is created, the address they read
// and the navigations they ask, which each test file wires to its mocks), the witness rows and the
// ways of rendering and reading the lists.
export const TYPES = "POST /reference/cost-types";
export const TYPE = "PATCH /reference/cost-types/{cost_type_id}";
export const TYPE_ACTIVATION = "PUT /reference/cost-types/{cost_type_id}/activation";
export const CATEGORIES = "POST /reference/cost-categories";
export const CATEGORY = "PATCH /reference/cost-categories/{cost_category_id}";
export const CATEGORY_ACTIVATION = "PUT /reference/cost-categories/{cost_category_id}/activation";

export const NO_QUERY = { sort: undefined, search: undefined, size: undefined };
export const types = example("cost_types") as { items: CostType[]; meta: ListPage };
export const categories = example("volume/cost_categories_page") as {
  items: CostCategory[];
  meta: ListPage;
};
/** The first categories of the volumes: the subcontracting first, under the disbursements. */
export const first = (example("volume/cost_categories") as { items: CostCategory[] }).items.slice(
  0,
  3,
);

/** The category of labour an active role carries: its deactivation lists the condition it lacks. */
export const labour = found(
  (example("volume/cost_categories") as { items: CostCategory[] }).items.find(
    ({ available_commands: commands }) =>
      commands.some((command) =>
        command.missing_conditions.includes("cost_category_without_active_role"),
      ),
  ),
);

/** A category the server created today under the disbursements, attached to no line nor rate. */
export const created = example("cost_category_created") as CostCategory;

/**
 * The natures of the witness, as the page offers them to a category: the labour one deactivated.
 */
export const NATURES: readonly NatureChoice[] = types.items.map((nature) => ({
  ...natureChoice(nature),
  active: nature.code !== "MO",
}));

/** Serve the fake back, and give it back to read its calls. */
export function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(
    {
      [TYPES]: { example: "cost_type_created", status: 201 },
      [TYPE]: "cost_type_updated",
      [TYPE_ACTIVATION]: "cost_type_deactivated",
      [CATEGORIES]: { example: "cost_category_created", status: 201 },
      [CATEGORY]: "cost_category_updated",
      [CATEGORY_ACTIVATION]: "cost_category_deactivated",
      ...answers,
    },
    timing,
  );
  server.client = client;
  return client;
}

/** A part of the screen, in French, sharing the address last asked as the page does. */
export function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The list of the natures of the witness, for a session that may modify the cost settings. */
export function natures(rows: readonly CostType[] = types.items, editable = true) {
  return inFrench(
    <CostTypeList
      rows={rows}
      page={types.meta}
      query={NO_QUERY}
      preferences={undefined}
      state={undefined}
      editable={editable}
      kinds={[]}
    />,
  );
}

/** The list of the categories, for a session that may modify the cost settings. */
export function categoryList(
  rows: readonly CostCategory[] = first,
  offered: readonly NatureChoice[] = NATURES,
) {
  return inFrench(
    <CostCategoryList
      rows={rows}
      page={{ ...categories.meta, offset: 0 }}
      query={NO_QUERY}
      preferences={undefined}
      state={undefined}
      editable
      natures={offered}
      nature={undefined}
    />,
  );
}

/** The calls the lists made of the fake back. */
export function writes(client: FakeClient) {
  return client.calls.map(({ route, path, body }) => ({ route, path, body }));
}

/** What the regions of the screen announce, a dialog closed. */
export function announced(): (string | null)[] {
  return screen.getAllByRole("status").map((status) => status.textContent);
}

/** The open dialog, by its name. */
export function dialog(name: string): HTMLElement {
  return screen.getByRole("dialog", { name });
}

/** The setup each test of the lists starts from, the messages of the history forgotten apart. */
export function prepare(): void {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
}

/** What each test of the lists leaves behind, put back. */
export function restore(): void {
  vi.restoreAllMocks();
  address.query = "";
  refresh.mockClear();
  router.refresh.mockClear();
}
