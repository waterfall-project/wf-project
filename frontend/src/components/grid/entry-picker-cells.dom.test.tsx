// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { estimateReference } from "@/test/reference";

import type { EstimateReference } from "./estimate";
import { EstimateGrid } from "./estimate-grid";
import type { NodeList } from "./nodes";

// The cells Rôle and Catégorie of the estimate, entered by the search of the picker (US-3660).
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(""),
}));

const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const AUTOMATION_ENGINEER = "01926f3a-7c00-7000-8000-000000000453";
// The workshop of cabling, the node of the monteur câbleur alone.
const CABLING_WORKSHOP = "01926f3a-7c00-7000-8000-000000000472";
const estimate = example("nodes_estimate") as NodeList;
function rowOf(label: string): number {
  return estimate.items.findIndex(
    (node) => (node.task?.label ?? node.estimate_line?.label) === label,
  );
}
const LABOUR = rowOf("Raccordement des borniers");
const DISBURSEMENT = rowOf("Borniers");

function serve(): FakeClient {
  const client = fakeClient({ [LINE]: "estimate_line_updated" });
  server.client = client;
  return client;
}

function grid(nodes: NodeList = estimate, reference: EstimateReference = estimateReference()) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        reference={reference}
        editable
        tasksEditable
        query={{ sort: undefined, search: undefined, size: undefined }}
        filters={{}}
        preferences={SHOWN}
      />
    </NextIntlClientProvider>
  );
}

function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === LINE).map((call) => call.body);
}

/** The texts of the options of the list open. */
function offered(name: string): (string | null)[] {
  return within(screen.getByRole("listbox", { name }))
    .getAllByRole("option")
    .map((option) => option.textContent);
}

/** The heading of the first group of the list open. */
function firstGroup(name: string): HTMLElement {
  const group = within(screen.getByRole("listbox", { name })).getAllByRole("group")[0];
  if (group === undefined) {
    throw new Error("no group in the list");
  }
  return group;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the cells Rôle and Catégorie entered by the search of the picker", () => {
  it("offers the active roles alone in the search, and keeps a deactivated one a line bears [US-3660] [WF-REF-0010-A]", async () => {
    const client = serve();
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      // The server names the role it bears, deactivated as it is (#305).
      labour.resource_role_id = AUTOMATION_ENGINEER;
      labour.resource_role_label = "Automaticien";
    }
    // A line that does not bear it: the deactivated roles are not offered.
    const { rerender } = render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}");
    const names = offered("Rôle").join("|");
    expect(offered("Rôle")).toHaveLength(3);
    for (const active of [
      "Ingénieur électricien",
      "Monteur câbleur",
      "Technicien de mise en service",
    ]) {
      expect(names).toContain(active);
    }
    expect(names).not.toContain("Automaticien");
    expect(names).not.toMatch(/Programmeur/u);
    await userEvent.keyboard("{Escape}");
    rerender(grid(read));
    expect(cell(LABOUR, "resource_role")).toHaveTextContent("Automaticien");
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveDisplayValue(/Automaticien$/);
    await userEvent.keyboard("{Tab}");
    expect(written(client)).toEqual([]);
  });

  it("lists first what the revision employs, and searches the code, the label and the node of a role, the categories employed first too [US-3660] [WF-IHM-0040-A]", async () => {
    serve();
    render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}");
    expect(firstGroup("Rôle")).toHaveAccessibleName("Déjà employés dans cette révision");
    for (const typed of ["mont", "MONT-CAB", "atelier"]) {
      // The label, the code, the node.
      await userEvent.keyboard(`{Control>}a{/Control}${typed}`);
      expect(offered("Rôle")).toEqual([expect.stringContaining("Monteur câbleur")]);
    }
    await userEvent.keyboard("{Escape}");
    cell(DISBURSEMENT, "cost_category").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}");
    expect(firstGroup("Catégorie")).toHaveAccessibleName("Déjà employés dans cette révision");
  });

  it("keeps the cell the height of its row: the search alone is in it, the filter of node behind a button, in a popover [US-3660] [WF-IHM-0040-A]", async () => {
    serve();
    render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    const group = screen.getByRole("group", { name: "Rôle" });
    // No filter nor list in the cell, which would make it taller than a row.
    expect(group.querySelector("select")).toBeNull();
    expect(within(group).getAllByRole("combobox")).toHaveLength(1);
    expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
    await userEvent.click(within(group).getByRole("button", { name: "Nœud" }));
    // The filter is in the popover, and narrows the roles; the entry goes on.
    const filter = await screen.findByRole("combobox", { name: "Nœud" });
    expect(group).not.toContainElement(filter);
    await userEvent.selectOptions(filter, CABLING_WORKSHOP);
    expect(screen.getByRole("group", { name: "Rôle" })).toBeInTheDocument();
    await userEvent.click(within(group).getByRole("combobox", { name: "Rôle" }));
    // What the revision employs stays, whatever the node; the others are those of the node.
    const names = offered("Rôle").join("|");
    expect(names).toContain("Monteur câbleur");
    expect(names).not.toContain("Technicien");
  });

  /** Open the entry of the cell Rôle and the popover of its filter of node. */
  async function openNodeFilter(): Promise<HTMLElement> {
    render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    const group = screen.getByRole("group", { name: "Rôle" });
    await userEvent.click(within(group).getByRole("button", { name: "Nœud" }));
    await screen.findByRole("combobox", { name: "Nœud" });
    return group;
  }

  it("closes the popover of the filter of node alone at Escape, the entry of the cell goes on [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    await openNodeFilter();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
    expect(screen.getByRole("combobox", { name: "Rôle" })).toBeInTheDocument();
    expect(written(client)).toEqual([]);
  });

  it("keeps Enter in the popover of the filter of node: the cell is not validated, nothing is written [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    await openNodeFilter();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Nœud" }), CABLING_WORKSHOP);
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("combobox", { name: "Nœud" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Rôle" })).toBeInTheDocument();
    expect(written(client)).toEqual([]);
  });

  it("gives the focus back to the button Nœud of the cell at Tab from the last field of the popover, without validating [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    const group = await openNodeFilter();
    screen.getByRole("checkbox").focus();
    await userEvent.keyboard("{Tab}");
    expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
    expect(within(group).getByRole("button", { name: "Nœud" })).toHaveFocus();
    expect(screen.getByRole("combobox", { name: "Rôle" })).toBeInTheDocument();
    expect(written(client)).toEqual([]);
  });

  it("gives the focus back to the button Nœud of the cell at Shift+Tab from the first field of the popover, without validating [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    const group = await openNodeFilter();
    screen.getByRole("combobox", { name: "Nœud" }).focus();
    await userEvent.keyboard("{Shift>}{Tab}{/Shift}");
    expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
    expect(within(group).getByRole("button", { name: "Nœud" })).toHaveFocus();
    expect(screen.getByRole("combobox", { name: "Rôle" })).toBeInTheDocument();
    expect(written(client)).toEqual([]);
  });

  it("writes nothing and keeps the value before when a request is typed with no option chosen, then Enter [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    const before = cell(LABOUR, "resource_role").textContent;
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}zzzz{Enter}");
    // Enter in a search that found nothing is held: the entry goes on, nothing is written.
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveDisplayValue("zzzz");
    expect(written(client)).toEqual([]);
    await userEvent.keyboard("{Escape}");
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(before);
    expect(written(client)).toEqual([]);
  });

  it("validates the value held, not the option active, at Tab [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid());
    const before = cell(LABOUR, "resource_role").textContent;
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}{ArrowDown}{Tab}");
    expect(screen.queryByRole("combobox", { name: "Rôle" })).toBeNull();
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(before);
    expect(written(client)).toEqual([]);
  });

  it("does not validate the value held on the Enter of a composition, which ends it [WF-IHM-0040-A] [US-3930]", async () => {
    // #5608: the cell editor guarded that Enter, the picker did not.
    const client = serve();
    render(grid());
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}{ArrowDown}{ArrowDown}{Enter}");
    const search = screen.getByRole("combobox", { name: "Rôle" });
    expect(screen.queryByRole("listbox", { name: "Rôle" })).toBeNull();
    fireEvent.keyDown(search, { key: "Enter", isComposing: true });
    expect(screen.getByRole("group", { name: "Rôle" })).toBeInTheDocument();
    expect(written(client)).toEqual([]);
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("group", { name: "Rôle" })).toBeNull();
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
  });

  it("falls back on the native list, « Aucun » among its choices, where the reference data are not whole [US-3660] [WF-IHM-0040-A]", async () => {
    const client = serve();
    render(grid(estimate, { ...estimateReference(), entry: undefined }));
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}Aucun");
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveValue("");
    await userEvent.keyboard("{Tab}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]).toMatchObject({ resource_role_id: null });
  });
});
