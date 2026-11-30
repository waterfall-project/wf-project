// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { Problem } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { loginHref } from "@/navigation/login";
import { expectAccessible } from "@/test/axe";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  unreachable,
} from "@/test/fixtures";
import { pressPadDecimal } from "@/test/numpad";
import { estimateReference } from "@/test/reference";
import { SHOWN } from "@/test/grid-preferences";

import type { EstimateReference } from "./estimate";
import { EstimateGrid } from "./estimate-grid";
import type { NodeFilters, NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
// The query of the address shown, which a sort changes.
const address = vi.hoisted(() => ({ query: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(address.query),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const NODES = `/projects/${STRUCTURE.project_id}/revisions/${STRUCTURE.revision_id}/structures/${STRUCTURE.structure_id}/nodes`;
// The category of the disbursement, as its cell shows it.
const ELECTRICAL_MATERIAL = /^Matériel électrique$/;
const COMMISSIONING_TECHNICIAN = "01926f3a-7c00-7000-8000-000000000452";
const AUTOMATION_ENGINEER = "01926f3a-7c00-7000-8000-000000000453";
// The rows of the estimate, by their index: the summary, the task « Câblage des armoires », its
// line of labour « Raccordement des borniers », its disbursement « Borniers », its provision,
// whose quantity and unit disbursement the server computes, then the subtree merged by the risk
// that occurred, its summary first.
const estimate = example("nodes_estimate") as NodeList;
/** The index of a row of the estimate, found by its label in the example (#400). */
function rowOf(label: string): number {
  return estimate.items.findIndex(
    (node) => (node.task?.label ?? node.estimate_line?.label) === label,
  );
}
const TASK_ROW = rowOf("Câblage des armoires");
const LABOUR = rowOf("Raccordement des borniers");
const DISBURSEMENT = rowOf("Borniers");
const PROVISION = rowOf("Provision — Risque de reprise du câblage");
// The row after the provision: the factory acceptance, a milestone.
const ACCEPTANCE = rowOf("Réception usine");
const nodeIdOf = (row: number) => estimate.items[row]?.node_id ?? "";

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, hold?: Promise<unknown>): FakeClient {
  const client = fakeClient(
    { [LINE]: "estimate_line_updated", [TASK]: "task_renamed", ...answers },
    { hold: () => hold },
  );
  server.client = client;
  return client;
}

/**
 * The grid of the estimate on an answer, in a language, open to entry or not, as the address
 * asked, its categories and roles named by the reference data the page read.
 */
function grid(
  locale: Locale = "fr",
  nodes: NodeList = estimate,
  editable = true,
  tasksEditable = true,
  query: GridQuery<NodeSortColumn> = NO_QUERY,
  filters: NodeFilters = {},
  reference: EstimateReference = estimateReference(),
) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        reference={reference}
        editable={editable}
        tasksEditable={tasksEditable}
        query={query}
        filters={filters}
        preferences={SHOWN}
      />
    </NextIntlClientProvider>
  );
}

/** The estimate read anew and sorted otherwise, the line of labour last, and its index then. */
function sortedOtherwise(): { readonly nodes: NodeList; readonly last: number } {
  const read = structuredClone(estimate);
  const labour = read.items.splice(LABOUR, 1);
  return { nodes: { ...read, items: [...read.items, ...labour] }, last: read.items.length };
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The writes the grid sent: the node, and what was written. */
function written(client: FakeClient, route = LINE) {
  return client.calls
    .filter((call) => call.route === route)
    .map((call) => ({ path: call.path, body: call.body }));
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  address.query = "";
});

describe("the decimal key of the pad in a cell of a grid [US-3680]", () => {
  it.each(["fr", "en"] as const)(
    "types the separator of the language in the hours of a line, written as the contract does, in %s [US-3680]",
    async (locale) => {
      const client = serve();
      render(grid(locale));
      cell(LABOUR, "hours").focus();
      // The line has 12.5 hours already: another number, so that the entry is a change.
      await userEvent.keyboard("13");
      pressPadDecimal(screen.getByRole("textbox"));
      await userEvent.keyboard("5{Enter}");
      await vi.waitFor(() => {
        expect(written(client)).toHaveLength(1);
      });
      expect(written(client)[0]?.body).toMatchObject({ hours: "13.5" });
    },
  );

  it("refuses the point of the main row in French, and writes nothing [US-3680]", async () => {
    const client = serve();
    render(grid("fr"));
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5{Enter}");
    // The entry stays open on the number it could not read, and nothing was sent.
    const field = screen.getByRole("textbox");
    expect(field).toHaveValue("12.5");
    expect(field).toBeInvalid();
    expect(written(client)).toHaveLength(0);
  });
});

describe("the keyboard of a grid", () => {
  // The line is one test, as its verification asks: five cells entered and written in a row, each
  // validation rendering the grid anew, and its answer once more — four times the work of a test of
  // a single entry, past five seconds under the load of several lots: fifteen (EP-02/L46).
  it(
    "enters a whole line of the estimate without the pointer — label, role, quantity, effort —, and the last cell validated places the cursor on the next row [WF-IHM-0040-A]",
    { timeout: 15_000 },
    async () => {
      const client = serve();
      render(grid());
      cell(LABOUR, "label").focus();
      // A character typed opens the entry with it; Tab validates it and goes along the row.
      await userEvent.keyboard("Repérage{Tab}");
      // The category of a line of labour is computed from its role (WF-DEV-0020): the cell is
      // read only, and the keyboard goes along the row to the role.
      expect(cell(LABOUR, "resource_role")).toHaveFocus();
      // The role is chosen from its list, by the first letters of a name: a letter typed on the
      // cell opens its list at the first choice it starts, the next ones search on.
      await userEvent.keyboard("T");
      const roles = screen.getByRole("combobox", { name: "Rôle" });
      expect(roles).toHaveFocus();
      // Enter picks the role found, the next Tab validates it and goes along the row [US-3660].
      await userEvent.keyboard("echnicien{Enter}");
      expect(roles).toHaveDisplayValue(/Technicien de mise en service$/);
      await userEvent.keyboard("{Tab}2{Tab}15{Enter}");

      // The row below, at the cell the row was started from.
      expect(cell(DISBURSEMENT, "label")).toHaveFocus();
      expect(screen.queryByRole("textbox")).toBeNull();
      // Each cell left alone, the second and the next carrying the version the server answered.
      const node = `${NODES}/${nodeIdOf(LABOUR)}/estimate-line`;
      await vi.waitFor(() => {
        expect(written(client)).toHaveLength(4);
      });
      const bodies = written(client).map(({ path, body }) => {
        expect(path).toBe(node);
        return body;
      });
      expect(bodies).toMatchObject([
        { label: "Repérage", lock_version: 1 },
        { resource_role_id: COMMISSIONING_TECHNICIAN, lock_version: 2 },
        { quantity: "2", lock_version: 2 },
        { hours: "15", lock_version: 2 },
      ]);
      // Each write carries the cell entered and the version read, nothing else (#178).
      expect(bodies[0]).toEqual({ label: "Repérage", lock_version: 1 });
      // The row the server answered takes the place of what was typed: its effort, its amount.
      await vi.waitFor(() => {
        expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
      });
      expect(cell(LABOUR, "label")).toHaveTextContent("Raccordement des borniers");
      expect(cell(LABOUR, "base_amount")).toHaveTextContent(/1\s120,00$/);
    },
  );

  it(
    "enters a line of disbursement without the pointer — label, category, quantity —, the category searched, the role traversed, the last cell validated placing the cursor on the next row [WF-IHM-0040-A] [US-3660]",
    { timeout: 15_000 },
    async () => {
      const client = serve();
      render(grid());
      cell(DISBURSEMENT, "label").focus();
      await userEvent.keyboard("Câbles{Tab}");
      expect(cell(DISBURSEMENT, "cost_category")).toHaveFocus();
      // The category is searched by a few letters, among those of the nature of the line alone,
      // with no node to filter by.
      await userEvent.keyboard("{Enter}{ArrowDown}");
      const list = within(screen.getByRole("listbox", { name: "Catégorie" }));
      expect(list.queryByText(/Ingénierie/)).toBeNull();
      expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
      await userEvent.keyboard("sous-tr{Enter}{Tab}");
      // The role is not accepted by the line: the keyboard goes on to the quantity.
      expect(cell(DISBURSEMENT, "quantity")).toHaveFocus();
      await userEvent.keyboard("4{Enter}");
      expect(cell(DISBURSEMENT + 1, "label")).toHaveFocus();
      await vi.waitFor(() => {
        expect(written(client)).toHaveLength(3);
      });
      expect(written(client)[2]?.body).toMatchObject({ quantity: "4" });
    },
  );

  it("keeps the cell out of the order of the keyboard while its entry is open, and gives the one stop of the grid back to a cell when it closes, by Escape or by a validation [WF-IHM-0100-A]", async () => {
    serve();
    render(grid());
    const stops = () =>
      screen.getByRole("treegrid").querySelectorAll<HTMLElement>('td[tabindex="0"]');
    cell(LABOUR, "hours").focus();
    // Open: the field is the stop, the cell around it is not a second target.
    await userEvent.keyboard("{F2}");
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toBeInTheDocument();
    expect(cell(LABOUR, "hours")).toHaveAttribute("tabindex", "-1");
    expect(stops()).toHaveLength(0);
    // Escape: the same cell is the stop again, and holds the focus.
    await userEvent.keyboard("{Escape}");
    expect(cell(LABOUR, "hours")).toHaveAttribute("tabindex", "0");
    expect(cell(LABOUR, "hours")).toHaveFocus();
    expect(stops()).toHaveLength(1);
    // Tab validates and moves the cursor: the cell that took the focus is the one stop.
    await userEvent.keyboard("{F2}{Tab}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(stops()).toHaveLength(1);
    expect(stops()[0]).toHaveFocus();
    // Enter validates too, and the cursor goes to the next row.
    await userEvent.keyboard("{F2}{Enter}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(stops()).toHaveLength(1);
    expect(stops()[0]).toHaveFocus();
  });

  it("renames a task by its own operation, and shows the label the server answered", async () => {
    const client = serve();
    render(grid());
    cell(TASK_ROW, "label").focus();
    await userEvent.keyboard("{F2}");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    expect(field).toHaveValue("Câblage des armoires");
    // What is typed differs from what the server answers.
    await userEvent.keyboard("{End} bis{Enter}");
    await vi.waitFor(() => {
      expect(cell(TASK_ROW, "label")).toHaveTextContent("Câblage et repérage des armoires");
    });
    expect(written(client, TASK)).toEqual([
      {
        path: `${NODES}/${nodeIdOf(TASK_ROW)}/task`,
        body: { label: "Câblage des armoires bis", lock_version: 1 },
      },
    ]);
    expect(cell(LABOUR, "label")).toHaveFocus();
  });

  it("leaves the label of a task to the planning, where the revision does not let the caller enter it", async () => {
    serve();
    render(grid("fr", estimate, true, false));
    cell(TASK_ROW, "label").focus();
    await userEvent.keyboard("{F2}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(TASK_ROW, "label")).toHaveAttribute("aria-readonly", "true");
    await userEvent.keyboard("{ArrowDown}{F2}");
    expect(screen.getByRole("textbox", { name: "Libellé" })).toHaveFocus();
  });

  it("renames a task again, from the version it holds, after a refusal", async () => {
    const client = serve({
      [TASK]: [{ problem: { code: "STALE_LOCK_VERSION", status: 412 } }, "task_renamed"],
    });
    render(grid());
    cell(TASK_ROW, "label").focus();
    await userEvent.keyboard("{F2}{End} bis{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(/modifié cette donnée/);
    expect(cell(TASK_ROW, "label")).toHaveTextContent("Câblage des armoires");
    await userEvent.keyboard("{ArrowUp}{F2}{End} et repérage{Enter}");
    await vi.waitFor(() => {
      expect(cell(TASK_ROW, "label")).toHaveTextContent("Câblage et repérage des armoires");
    });
    expect(written(client, TASK).map(({ body }) => body)).toEqual([
      { label: "Câblage des armoires bis", lock_version: 1 },
      { label: "Câblage des armoires et repérage", lock_version: 1 },
    ]);
  });

  it("offers the active roles alone in the search, and keeps a deactivated one a line bears [US-3660]", async () => {
    const client = serve();
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      // The server names the role it bears, deactivated as it is (#305).
      labour.resource_role_id = AUTOMATION_ENGINEER;
      labour.resource_role_label = "Automaticien";
    }
    // A line that does not bear it: the deactivated role is not offered.
    const { rerender } = render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}");
    const offered = within(screen.getByRole("listbox", { name: "Rôle" }))
      .getAllByRole("option")
      .map((option) => option.textContent);
    expect(offered).toHaveLength(3);
    await userEvent.keyboard("{Escape}");
    rerender(grid("fr", read));
    expect(cell(LABOUR, "resource_role")).toHaveTextContent("Automaticien");
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveDisplayValue(/Automaticien$/);
    await userEvent.keyboard("{Tab}");
    expect(written(client)).toEqual([]);
  });

  it("lists first what the revision employs, and searches the code, the label and the node of a role [US-3660] [WF-IHM-0040-A]", async () => {
    serve();
    render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}");
    const list = screen.getByRole("listbox", { name: "Rôle" });
    expect(within(list).getAllByRole("group")[0]).toHaveAccessibleName(
      "Déjà employés dans cette révision",
    );
    // The node filter of the roles is in the cell.
    expect(screen.getByRole("combobox", { name: "Nœud" })).toBeInTheDocument();
    await userEvent.keyboard("mont");
    const found = within(screen.getByRole("listbox", { name: "Rôle" })).getAllByRole("option");
    expect(found.map((option) => option.textContent)).toEqual([expect.stringContaining("Monteur")]);
  });

  it("offers a cell only where the node accepts its field: a line of labour no unit disbursement, another no role nor effort, a provision its label alone [WF-DEV-0020-A]", async () => {
    const client = serve();
    render(grid());
    const readOnly = (row: number, columns: readonly string[]) =>
      columns.filter((column) => cell(row, column).getAttribute("aria-readonly") === "true");
    const figures = ["label", "cost_category", "resource_role", "quantity", "hours"] as const;
    expect(readOnly(LABOUR, [...figures, "unit_disbursement"])).toEqual([
      "cost_category",
      "unit_disbursement",
    ]);
    expect(readOnly(DISBURSEMENT, [...figures, "unit_disbursement"])).toEqual([
      "resource_role",
      "hours",
    ]);
    expect(readOnly(PROVISION, [...figures, "unit_disbursement"])).toEqual([
      "cost_category",
      "resource_role",
      "quantity",
      "hours",
      "unit_disbursement",
    ]);
    // A cell the node does not accept opens nothing, and is not refused as computed either.
    cell(DISBURSEMENT, "hours").focus();
    await userEvent.keyboard("{Enter}5{F2}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(cell(DISBURSEMENT, "hours")).not.toHaveAttribute("aria-haspopup");
    expect(written(client)).toEqual([]);
  });

  it("shows a category the list does not know by the label the server gives, and offers no entry for it", async () => {
    serve();
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      labour.cost_category_id = "01926f3a-7c00-7000-8000-000000009999";
    }
    render(grid("fr", read));
    expect(cell(LABOUR, "cost_category")).toHaveTextContent(/^Ingénierie électrique$/);
    expect(cell(LABOUR, "cost_category")).toHaveAttribute("aria-readonly", "true");
    cell(LABOUR, "cost_category").focus();
    await userEvent.keyboard("{Enter}M");
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("shows a deactivated role a line bears by the label the server gives, never as unknown, though the list does not hold it, and offers no entry for it", async () => {
    serve();
    // A list of the roles that does not hold the deactivated one the line bears, which the server
    // names (#305).
    const reference = estimateReference();
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      labour.resource_role_id = AUTOMATION_ENGINEER;
      labour.resource_role_label = "Automaticien";
      labour.uses_inactive_object = true;
    }
    render(
      grid(
        "fr",
        read,
        true,
        true,
        NO_QUERY,
        {},
        {
          ...reference,
          roles: reference.roles?.filter((role) => role.active),
        },
      ),
    );
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(/^Automaticien$/);
    expect(cell(LABOUR, "resource_role")).toHaveAttribute("aria-readonly", "true");
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("shows a role by the label the server gives when the list could not be read, and offers no entry for it", async () => {
    serve();
    // The API refused the list of the roles (#195, #198): the line of labour bears one all the same.
    render(
      grid("fr", estimate, true, true, NO_QUERY, {}, { ...estimateReference(), roles: undefined }),
    );
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(/^Ingénieur électricien$/);
    expect(cell(LABOUR, "resource_role")).toHaveAttribute("aria-readonly", "true");
    // A line that bears no role shows none.
    expect(cell(DISBURSEMENT, "resource_role")).toHaveTextContent(/^$/);
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("shows a category by the label the server gives when the list could not be read, and offers no entry for it", async () => {
    serve();
    render(
      grid(
        "fr",
        estimate,
        true,
        true,
        NO_QUERY,
        {},
        { ...estimateReference(), categories: undefined },
      ),
    );
    expect(cell(LABOUR, "cost_category")).toHaveTextContent(/^Ingénierie électrique$/);
    expect(cell(LABOUR, "cost_category")).toHaveAttribute("aria-readonly", "true");
    // A task bears no category: it shows none.
    expect(cell(TASK_ROW, "cost_category")).toHaveTextContent(/^$/);
    cell(LABOUR, "cost_category").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("leaves a cell at its value before when its entry under way is abandoned [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("99");
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("99");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    expect(cell(LABOUR, "hours")).toHaveFocus();
    // Entered as it is — the decimal of the language —, changed, abandoned.
    await userEvent.keyboard("{F2}");
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("12,5");
    await userEvent.keyboard("0{Escape}");
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    expect(written(client)).toEqual([]);
  });

  it("leaves a choice at its value before when its entry under way is abandoned [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    // The category of a line of labour is computed, that of a disbursement is chosen.
    expect(cell(DISBURSEMENT, "cost_category")).toHaveTextContent(ELECTRICAL_MATERIAL);
    cell(DISBURSEMENT, "cost_category").focus();
    await userEvent.keyboard("{Enter}Sous-tr{Enter}");
    expect(screen.getByRole("combobox", { name: "Catégorie" })).toHaveDisplayValue(
      /Sous-traitance$/,
    );
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(cell(DISBURSEMENT, "cost_category")).toHaveFocus();
    expect(cell(DISBURSEMENT, "cost_category")).toHaveTextContent(ELECTRICAL_MATERIAL);
    expect(written(client)).toEqual([]);
  });

  // The traversals of a disbursement and of a provision, and the arrows on a computed cell, are
  // three tests: each key renders the grid anew, and together they went past the time of a test
  // under load (EP-02/L46).
  it("traverses the cells a disbursement does not accept, without entering them [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "label").focus();
    // Along the row of the disbursement: its category, its quantity and its unit disbursement are
    // entered, its role and its effort, which it does not accept, traversed (#219).
    await userEvent.keyboard("{Enter}{Tab}");
    expect(cell(DISBURSEMENT, "cost_category")).toHaveFocus();
    await userEvent.keyboard("{Enter}{Tab}");
    expect(cell(DISBURSEMENT, "quantity")).toHaveFocus();
    await userEvent.keyboard("{Enter}{Tab}");
    expect(cell(DISBURSEMENT, "unit_disbursement")).toHaveFocus();
    await userEvent.keyboard("{Enter}{Shift>}{Tab}{/Shift}");
    expect(cell(DISBURSEMENT, "quantity")).toHaveFocus();
    expect(written(client)).toEqual([]);
  });

  it("traverses the computed cells of a provision, and those it does not accept, to the next row [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    // Along the row of the provision: its quantity, its unit disbursement and its sub-project — the
    // one its risk designates (EP-14/L42p) — are computed, and it accepts neither category, nor
    // role, nor effort, nor a payment delay, which it does not carry (EP-14/L42s): its label alone
    // is entered.
    cell(PROVISION, "label").focus();
    expect(cell(PROVISION, "subproject")).toHaveAttribute("aria-readonly", "true");
    expect(cell(PROVISION, "payment_delay_days")).toHaveAttribute("aria-readonly", "true");
    await userEvent.keyboard("{Enter}{Tab}");
    // Nothing more to enter along the row: the next row, at the cell it was started from.
    expect(cell(ACCEPTANCE, "label")).toHaveFocus();
    // Nothing was changed, nothing written.
    expect(written(client)).toEqual([]);
  });

  it("stops the arrows on a computed cell, which opens no entry: a try is refused [WF-IHM-0040-A]", async () => {
    serve();
    render(grid());
    cell(PROVISION, "resource_role").focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(cell(PROVISION, "quantity")).toHaveFocus();
    expect(cell(PROVISION, "quantity")).toHaveAttribute("aria-readonly", "true");
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.keyboard("5");
    expect(screen.getByRole("dialog", { name: "Valeur calculée" })).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("takes a quantity with a comma in French, and writes the exact decimal of the contract", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "quantity").focus();
    await userEvent.keyboard("1 234,5{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.body).toMatchObject({ quantity: "1234.5" });
  });

  it("takes an amount with a point in English, and writes the exact decimal of the contract", async () => {
    const client = serve();
    render(grid("en"));
    cell(DISBURSEMENT, "unit_disbursement").focus();
    await userEvent.keyboard("{F2}");
    expect(screen.getByRole("textbox", { name: "Unit disbursement" })).toHaveValue("1234.56");
    await userEvent.keyboard("{Control>}a{/Control}1,250.5{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.body).toMatchObject({ unit_disbursement: "1250.5" });
  });

  it("keeps open an entry that holds no number of the language, and says so", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5{Enter}");
    const field = screen.getByRole("textbox", { name: "Charge (h)" });
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription(
      "Ce n’est pas un nombre : saisissez-le comme 1\u202F234,5.",
    );
    expect(written(client)).toEqual([]);
    await expectAccessible(document.body);
  });

  it("keeps open an amount of more than two decimals, and abandons it once left elsewhere", async () => {
    const client = serve();
    render(grid());
    // The unit disbursement of a disbursement.
    cell(DISBURSEMENT, "unit_disbursement").focus();
    await userEvent.keyboard("3,456{Enter}");
    expect(screen.getByRole("textbox", { name: "Débours unit." })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    // Left elsewhere, it is abandoned.
    await userEvent.click(cell(0, "label"));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(written(client)).toEqual([]);
  });

  it("empties an effort by an entry left blank", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{F2}{Control>}a{/Control}{Backspace}{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.body).toMatchObject({ hours: null });
  });

  it("is accessible while a text is entered", async () => {
    serve();
    render(grid());
    cell(LABOUR, "label").focus();
    await userEvent.keyboard("{F2}");
    expect(screen.getByRole("textbox", { name: "Libellé" })).toHaveFocus();
    await expectAccessible(document.body);
  });

  it("is accessible while a choice is entered", async () => {
    serve();
    render(grid());
    cell(DISBURSEMENT, "cost_category").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("combobox", { name: "Catégorie" })).toHaveFocus();
    await expectAccessible(document.body);
  });

  it("shows what was validated until the server answers, then the row it answered", async () => {
    const answer = held();
    serve({}, answer.until);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^15$/);
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-busy", "true");
    answer.release();
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
    });
    expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-busy");
  });
});

describe("a write the server refuses", () => {
  it("offers to reload a line changed since it was read, the cell left as it was", async () => {
    serve({ [LINE]: { problem: { code: "STALE_LOCK_VERSION", status: 412 } } });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("button", { name: "Recharger" })).toBeInTheDocument();
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    await userEvent.click(within(alert).getByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("tells the focus of a refused cell by a dashed contour as well as by its ring [WF-IHM-0100-A]", async () => {
    // The walk by Tab (`unmarked`) does not judge this second mark: this test holds its class; the contour
    // the browser draws is no path's to read (EP-14, « Ce que les tests ne prouvent pas », #819, point 1).
    serve({
      [LINE]: {
        problem: example("estimate_line_rate_missing") as Problem & { status: 422 },
      },
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    await screen.findByRole("alert");
    const refused = document.querySelector<HTMLElement>("td[aria-invalid='true']");
    expect(refused).not.toBeNull();
    expect(refused).toHaveClass("ring-destructive", "focus-visible:outline-dashed");
    expect(cell(LABOUR, "quantity")).not.toHaveClass("focus-visible:outline-dashed");
  });

  it("explains a conflict, and says the API is out of reach", async () => {
    serve({
      [LINE]: {
        problem: example("node_create_marked_refused") as Problem & { status: 409 },
      },
    });
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /La révision est marquée\s: elle ne se modifie plus\./,
    );
    server.client = unreachable();
    rerender(grid());
    cell(LABOUR, "quantity").focus();
    await userEvent.keyboard("3{Enter}");
    await vi.waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Le service est injoignable");
    });
    expect(cell(LABOUR, "quantity")).toHaveTextContent(/^1$/);
  });

  it("says the categories of labour without an hourly rate a line entered asks, by their labels and the year [WF-DEV-0010-A]", async () => {
    serve({
      [LINE]: {
        problem: example("estimate_line_rate_missing") as Problem & { status: 422 },
      },
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Sans taux horaire\s: «\sIngénierie électrique\s» en 2026\./,
    );
  });

  it("lets a refusal told be dismissed from the keyboard, the focus back on the active cell and the entry going on [WF-IHM-0040-A]", async () => {
    serve({
      [LINE]: [
        {
          problem: example("node_create_marked_refused") as Problem & { status: 409 },
        },
        "estimate_line_updated",
      ],
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/La révision est marquée\s: elle ne se modifie plus\./);
    // The cursor went down a row; Shift+Tab leaves the grid backwards, to the notice above it.
    expect(cell(DISBURSEMENT, "hours")).toHaveFocus();
    await userEvent.tab({ shift: true });
    expect(within(alert).getByRole("button", { name: "Fermer l’avis" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(cell(DISBURSEMENT, "hours")).toHaveFocus();
    await userEvent.keyboard("{ArrowUp}{ArrowLeft}3{Enter}");
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("lets the API out of reach be dismissed too, the active cell brought back into view", async () => {
    server.client = unreachable();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Le service est injoignable");
    // The grid may have been scrolled away from the active cell meanwhile: the focus given back
    // brings it into view, as the keyboard does (#241).
    const scrolled = vi
      .spyOn(Element.prototype, "scrollIntoView")
      .mockImplementation(() => undefined);
    await userEvent.click(within(alert).getByRole("button", { name: "Fermer l’avis" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(cell(DISBURSEMENT, "hours")).toHaveFocus();
    expect(scrolled.mock.contexts).toEqual([cell(DISBURSEMENT, "hours")]);
  });

  it("drops an answer that comes once the page has been read at another address", async () => {
    const answer = held();
    serve({ [LINE]: { problem: { code: "STALE_LOCK_VERSION", status: 412 } } }, answer.until);
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    // A sort, a search, a filter: the page reads the structure at another address before the
    // server answers, its rows in another order — the line of labour last.
    address.query = "sort_by=label";
    const { nodes, last } = sortedOtherwise();
    rerender(grid("fr", nodes));
    expect(cell(last, "hours")).toHaveTextContent(/^12,5$/);
    await act(async () => {
      answer.release();
      await Promise.resolve();
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(cell(last, "hours")).toHaveTextContent(/^12,5$/);
  });
});

describe("a write under way while the page is read anew at its address", () => {
  it("keeps the cell pending and takes the answer that comes after the page read anew", async () => {
    const answer = held();
    serve({}, answer.until);
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    // `refresh` after a write elsewhere on the screen, which Next may bring after the write left.
    rerender(grid("fr", structuredClone(estimate)));
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^15$/);
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-busy", "true");
    await act(async () => {
      answer.release();
      await Promise.resolve();
    });
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
    });
    expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-busy");
  });
});

describe("an entry refused before it leaves", () => {
  it("says a label may be neither blank nor longer than the contract takes", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "label").focus();
    await userEvent.keyboard("{F2}");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    expect(field).toHaveAttribute("maxlength", "300");
    await userEvent.keyboard("{Control>}a{/Control}{Backspace} {Enter}");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Cette cellule ne peut pas rester vide.");
    expect(written(client)).toEqual([]);
  });

  it("says a quantity may not be emptied, and an amount keeps two decimals at most", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "quantity").focus();
    await userEvent.keyboard("{F2}{Control>}a{/Control}{Backspace}{Enter}");
    expect(screen.getByRole("textbox", { name: "Qté" })).toHaveAccessibleDescription(
      "Cette cellule ne peut pas rester vide.",
    );
    await userEvent.keyboard("{Escape}{ArrowRight}{ArrowRight}");
    await userEvent.keyboard("3,456{Enter}");
    expect(screen.getByRole("textbox", { name: "Débours unit." })).toHaveAccessibleDescription(
      "Un montant a deux décimales au plus : saisissez-le comme 1\u202f234,56.",
    );
    expect(written(client)).toEqual([]);
  });

  it("validates nothing when the window is left, the field keeping the focus of its document", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    const field = screen.getByRole("textbox", { name: "Charge (h)" });
    expect(field).toHaveFocus();
    fireEvent.blur(field);
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("15");
    expect(written(client)).toEqual([]);
  });

  it("follows its row, by its identity, when the page reads the rows anew in another order", async () => {
    serve();
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    // The same rows, read anew and sorted otherwise: the line of labour last.
    const read = structuredClone(estimate);
    const labour = read.items.splice(LABOUR, 1);
    rerender(grid("fr", { ...read, items: [...read.items, ...labour] }));
    const last = read.items.length;
    expect(within(cell(last, "hours")).getByRole("textbox", { name: "Charge (h)" })).toHaveValue(
      "15",
    );
  });

  it("closes the entry of a row a reading anew no longer holds, and never opens it again by itself", async () => {
    const client = serve();
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    const read = structuredClone(estimate);
    rerender(grid("fr", { ...read, items: read.items.filter((_, index) => index !== LABOUR) }));
    expect(screen.queryByRole("textbox")).toBeNull();
    // The focus the field held goes to the active cell, never to the page.
    expect(cell(LABOUR, "hours")).toHaveFocus();
    // A later reading brings the row back: its cell shows its value, and nothing is entered.
    rerender(grid("fr", structuredClone(estimate)));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    expect(written(client)).toEqual([]);
  });
});

describe("a write the server answers otherwise", () => {
  it("keeps a refusal told when a later write succeeds", async () => {
    serve({
      [LINE]: [{ problem: { code: "STALE_LOCK_VERSION", status: 412 } }, "estimate_line_updated"],
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(/modifié cette donnée/);
    cell(LABOUR, "quantity").focus();
    await userEvent.keyboard("3{Enter}");
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
    });
    expect(screen.getByRole("alert")).toHaveTextContent(/modifié cette donnée/);
  });

  it("tells an answer about another row as a failure of the service, the row left as it was", async () => {
    // The fake back answers the line of labour, whatever line is written.
    serve();
    render(grid());
    cell(DISBURSEMENT, "quantity").focus();
    await userEvent.keyboard("3{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(/inattendue|erreur/i);
    expect(cell(DISBURSEMENT, "quantity")).toHaveTextContent(/^1$/);
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
  });
});

describe("a session lost during an entry", () => {
  it("brings the cell back to its value, and leads to the sign-in page, which comes back to the screen [WF-SEC-0020-A]", async () => {
    const lost = { problem: { code: "SESSION_REQUIRED", status: 401 } } as const;
    const client = serve({ [LINE]: lost, [TASK]: lost });
    const { rerender } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Vous devez vous connecter.");
    expect(within(alert).getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      loginHref("/projects/p/revisions/r/estimate"),
    );
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-busy");
    // The page read at another address, its rows in another order, clears the notice; the label
    // of a task, written by its own operation, is refused likewise, and tells it anew.
    address.query = "sort_by=label";
    rerender(grid("fr", sortedOtherwise().nodes));
    expect(screen.queryByRole("alert")).toBeNull();
    cell(TASK_ROW, "label").focus();
    await userEvent.keyboard("{F2}{End} bis{Enter}");
    await vi.waitFor(() => {
      expect(written(client, TASK)).toHaveLength(1);
    });
    await vi.waitFor(() => {
      expect(cell(TASK_ROW, "label")).not.toHaveAttribute("aria-busy");
    });
    expect(cell(TASK_ROW, "label")).toHaveTextContent(/^Câblage des armoires$/);
    const told = await screen.findByRole("alert");
    expect(told).toHaveTextContent("Vous devez vous connecter.");
    expect(within(told).getByRole("link", { name: "Se connecter" })).toBeInTheDocument();
  });
});

describe("a grid the revision does not let the caller enter", () => {
  it("offers no entry: a digit opens no field, every cell read only, nothing written", async () => {
    const client = serve();
    render(grid("fr", estimate, false));
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}5{F2}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-readonly", "true");
    expect(
      [...screen.getByRole("treegrid").querySelectorAll("td[data-column]")].every(
        (element) => element.getAttribute("aria-readonly") === "true",
      ),
    ).toBe(true);
    expect(written(client)).toEqual([]);
  });
});
