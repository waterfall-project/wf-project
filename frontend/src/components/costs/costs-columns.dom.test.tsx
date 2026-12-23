// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

import { keptColumns, readCostFilters } from "./address";
import { CostFilterPanel } from "./cost-filters";
import { costRow, type CostRows, type CostSortColumn } from "./cost-grid";
import { CostsGrid } from "./costs-grid";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));
const PATHNAME = "/projects/p/revisions/r/actual-costs";

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const NO_QUERY: GridQuery<CostSortColumn> = { sort: undefined, search: undefined, size: undefined };

/** The grid of the actual costs as the address asks it, the filters in its bar. */
function costs(rows: CostRows) {
  const address = new URLSearchParams(page.search);
  const filters = readCostFilters(address);
  const kept = keptColumns(rows.kept, filters, [address.get("sort_by")]);
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <CostsGrid
        costs={{ ...rows, kept }}
        query={NO_QUERY}
        preferences={undefined}
        filters={filters}
        panel={
          <CostFilterPanel filters={filters} subproject={undefined} subprojects={[]} kept={kept} />
        }
      />
    </NextIntlClientProvider>
  );
}

/** An example of the actual costs as the grid reads it, or the same with no line retained. */
function rowsOf(name: "actual_costs" | "actual_costs_empty"): CostRows {
  const list = example(name) as {
    items: components["schemas"]["ActualCostLine"][];
    totals: CostRows["totals"];
    meta: { passthrough_columns: string[] };
  };
  return {
    items: list.items.map(costRow),
    totals: list.totals,
    kept: list.meta.passthrough_columns,
  };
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

/** Open the panel of the filters of the bar. */
async function openFilters() {
  await userEvent.click(screen.getByRole("button", { name: /^Filtres/ }));
}

describe("the filters of the actual costs on each column [US-4620]", () => {
  it.each([
    ["N° de pièce", "document_number"],
    ["Poste", "document_item"],
    ["Motif de l’exclusion", "excluded_reason"],
  ] as const)(
    "write a text of %s in the address, back to the first page [US-4620]",
    async (label, parameter) => {
      page.search = "offset=50&sort_by=amount";
      render(costs(rowsOf("actual_costs")));
      await openFilters();
      await userEvent.type(screen.getByRole("searchbox", { name: label }), "x{Enter}");
      expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?sort_by=amount&${parameter}=x`, {
        scroll: false,
      });
    },
  );

  it("write the bounds of the amount as the contract writes an amount, and tell them by a chip [WF-IHM-0060-A] [US-4620]", async () => {
    page.search = "amount_min=100.00";
    render(costs(rowsOf("actual_costs")));
    expect(screen.getByRole("list", { name: "Filtres actifs" })).toHaveTextContent(/Montant : /);
    await openFilters();
    await userEvent.type(screen.getByRole("textbox", { name: "Montant, au" }), "5000,5{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?amount_min=100.00&amount_max=5000.5`,
      { scroll: false },
    );
  });

  it("offer a text filter on each column kept, written as `passthrough[<column>]`, and tell it by a chip lifted by it [WF-IHM-0060-A] [US-4620]", async () => {
    page.search = "passthrough[Fournisseur]=Atelier";
    render(costs(rowsOf("actual_costs")));
    const chips = screen.getByRole("list", { name: "Filtres actifs" });
    expect(chips).toHaveTextContent("Fournisseur : Atelier");
    await openFilters();
    expect(screen.getByRole("searchbox", { name: "Fournisseur" })).toHaveValue("Atelier");
    await userEvent.type(
      screen.getByRole("searchbox", { name: "Texte de commande" }),
      "câbles{Enter}",
    );
    expect(
      new URLSearchParams(String(router.push.mock.calls.at(-1)?.[0]).split("?")[1]).get(
        "passthrough[Texte de commande]",
      ),
    ).toBe("câbles");
    // Lifted from the address last asked: the text typed just before stays.
    await userEvent.click(screen.getByRole("button", { name: /Retirer le filtre Fournisseur/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?passthrough%5BTexte+de+commande%5D=c%C3%A2bles`,
      { scroll: false },
    );
  });

  it("keep the header and the field of the columns kept the address names when no line is retained, so that the filter can be emptied [US-4620] (#6495)", async () => {
    page.search = "passthrough[Atelier]=zzz&sort_by=passthrough.Fournisseur&sort_order=asc";
    render(costs(rowsOf("actual_costs_empty")));
    const headers = within(screen.getByRole("grid", { name: "Coûts réels" })).getAllByRole(
      "columnheader",
    );
    expect(headers.map((header) => header.textContent)).toEqual(
      expect.arrayContaining(["Atelier", "Fournisseur"]),
    );
    await openFilters();
    expect(screen.getByRole("searchbox", { name: "Atelier" })).toHaveValue("zzz");
    expect(screen.getByRole("searchbox", { name: "Fournisseur" })).toHaveValue("");
    await userEvent.clear(screen.getByRole("searchbox", { name: "Atelier" }));
    await userEvent.keyboard("{Enter}");
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=passthrough.Fournisseur&sort_order=asc`,
        { scroll: false },
      );
    });
  });

  it("show in the totals row the total the server gives for the lines the filters retain, not a sum of the page [WF-IHM-0130-A]", () => {
    page.search = "document_number=FA";
    const rows = rowsOf("actual_costs");
    // The server's total is not that of the lines the page carries.
    const retained = { ...rows, totals: { ...rows.totals, overall: "12345.67" } };
    render(costs(retained));
    expect(
      within(screen.getByRole("grid", { name: "Coûts réels" })).getByText(/12\s345,67/),
    ).toBeVisible();
  });
});
