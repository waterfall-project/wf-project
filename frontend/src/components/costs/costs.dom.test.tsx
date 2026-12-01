// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, startTransition } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { ApiClient } from "@/api/client";
import { ListPages } from "@/components/grid/list-pages";
import { PendingAddress } from "@/components/grid/pending-address";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { menuSummary, openMenu, pick } from "@/test/check-menu";
import { example, fakeClient } from "@/test/fixtures";

import { COSTS_LIST, IMPORTS_LIST, readCostFilters } from "./address";
import { CostFilterPanel, type SubprojectChoice } from "./cost-filters";
import { costRow, type CostRows, type CostSortColumn, type ListPage } from "./cost-grid";
import { CostSummary } from "./cost-totals";
import { CostsGrid } from "./costs-grid";
import { type CostImport, ImportJournal } from "./import-journal";

// The server of Next, as far as the screen needs it: the preferences it writes, the address it
// reads.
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

/** What the server answers of the actual costs, as an example of the contract gives it. */
interface CostList {
  readonly items: components["schemas"]["ActualCostLine"][];
  readonly totals: CostRows["totals"];
  readonly last_import_at: string | null;
  readonly meta: ListPage & { readonly passthrough_columns: string[] };
}

const NO_QUERY: GridQuery<CostSortColumn> = { sort: undefined, search: undefined, size: undefined };
// The spaces of the French formats: between thousands.
const NARROW = "\u202F";
const COMMAND = "01926f3a-7c00-7000-8000-000000000801";
const SUBPROJECTS: readonly SubprojectChoice[] = [
  { id: COMMAND, code: "SP-CMD", label: "Poste de commande" },
];

/** An example of the actual costs, as the contract gives it. */
function listOf(name: "actual_costs" | "actual_costs_page" | "actual_costs_subproject") {
  return example(name) as CostList;
}

/** The lines of an example, as the page hands them to the grid. */
function costsOf(name: Parameters<typeof listOf>[0]): CostRows {
  const list = listOf(name);
  return {
    items: list.items.map(costRow),
    totals: list.totals,
    kept: list.meta.passthrough_columns,
  };
}

/** A part of the screen, in a language. */
function inLanguage(children: ReactNode, locale: Locale = "fr") {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      {children}
    </NextIntlClientProvider>
  );
}

/** The grid of the actual costs on an example, as the address asked it. */
function costsGrid(costs: CostRows, query: GridQuery<CostSortColumn> = NO_QUERY) {
  return inLanguage(<CostsGrid costs={costs} query={query} preferences={undefined} />);
}

/** The grid of the actual costs. */
function grid(): HTMLElement {
  return screen.getByRole("grid", { name: "Coûts réels" });
}

/** The pages of the costs, or of the journal of their imports, which name their links alike. */
function pagesOf(list: "costs" | "journal"): HTMLElement {
  const name = list === "costs" ? "Pages des coûts réels" : "Pages du journal des imports";
  return screen.getByRole("navigation", { name });
}

/** The cells of the row of a document, by its number. */
function cellsOf(number: string): HTMLElement[] {
  const row = within(grid())
    .getAllByRole("row")
    .find((candidate) => candidate.querySelector("td")?.textContent === number);
  return [...(row?.querySelectorAll("td") ?? [])];
}

beforeEach(() => {
  router.push.mockReset();
  page.search = "";
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the grid of the actual costs", () => {
  it("presents the four attributes of each line, and the columns of the file kept, as imported [WF-CRE-0010-A]", () => {
    render(costsGrid(costsOf("actual_costs")));
    expect(
      within(grid())
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual([
      "N° de pièce",
      "Poste",
      "Date de pièce",
      "Montant",
      "Sous-projet",
      "Périmètre suivi",
      "Motif de l’exclusion",
      "Fournisseur",
      "Texte de commande",
    ]);
    const cells = cellsOf("FA-2026-0412");
    expect(cells.slice(0, 6).map((each) => each.textContent)).toEqual([
      "FA-2026-0412",
      "10",
      "21/04/2026",
      `1${NARROW}800,00`,
      "Hors sous-projet",
      "Suivie",
    ]);
    // Each column kept from the file, under the name the file gives it, as imported.
    expect(cells.slice(7, 9).map((each) => each.textContent)).toEqual([
      "Câbles du Rhône",
      "Câbles de commande du pupitre",
    ]);
  });

  it("shows the item of a line next to its document number, and nothing for a line the extraction gave none [WF-CRE-0010-A]", () => {
    // FA-2026-0301 is split into two items (US-0630); the credit note has none.
    render(costsGrid(costsOf("actual_costs")));
    const items = within(grid())
      .getAllByRole("row")
      .map((row) => [...row.querySelectorAll("td")].slice(0, 2))
      .filter((cells) => cells[0]?.textContent === "FA-2026-0301")
      .map((cells) => cells[1]?.textContent);
    expect(items).toEqual(["10", "20"]);
    expect(cellsOf("AV-2026-0388")[1]?.textContent).toBe("");
  });

  it("presents the lines in a grid a screen reader reads as such", async () => {
    // The check of the axis on its own, on a window of three of the twenty-seven lines of the
    // example (docs/dev/typescript.md, defect 23): the rows of the grid are alike.
    const costs = costsOf("actual_costs");
    const { container } = render(costsGrid({ ...costs, items: costs.items.slice(0, 3) }));
    expect(within(grid()).getAllByRole("row")).toHaveLength(1 + 3 + 1);
    await expectAccessible(container);
  });

  it("presents the columns kept of every line retained, in the order the server names them, whatever the lines of the page carry [WF-CRE-0010-A]", () => {
    // Les colonnes conservées sont restituées à la consultation. The same from one page to the
    // next (#414), even on a page whose lines carry none of them, the server naming them for the
    // whole reading.
    const { items, totals, kept } = costsOf("actual_costs_page");
    const bare = items.map((line) => ({ ...line, passthrough: {} }));
    render(costsGrid({ items: bare, totals, kept }));
    expect(
      within(grid())
        .getAllByRole("columnheader")
        .map((header) => header.textContent)
        .slice(7),
    ).toEqual(["Fournisseur", "Texte de commande"]);
  });

  it("accepts a line of negative amount, which lessens the actual cost [WF-CRE-0010-A]", () => {
    render(costsGrid(costsOf("actual_costs")));
    expect(cellsOf("AV-2026-0388")[3]).toHaveTextContent("-200,00");
  });

  it("shows a line charged to the project alone as outside any sub-project, with no code [WF-CRE-0020-A]", () => {
    render(costsGrid(costsOf("actual_costs")));
    for (const number of ["FA-2026-0412", "AV-2026-0388", "FA-2026-0301", "FA-2026-0295"]) {
      expect(cellsOf(number)[4]).toHaveTextContent(/^Hors sous-projet$/);
    }
  });

  it("names the sub-project of a line by its code and its label, as the server resolves them [WF-CRE-0020-A]", () => {
    render(costsGrid(costsOf("actual_costs_subproject")));
    expect(cellsOf("FA-2026-0521")[4]).toHaveTextContent("PRJ-001/SP-CMDPoste de commande");
  });

  it("cuts a code of a hundred characters within the column, and gives it whole by its title [WF-PRJ-0050-A] [US-3270]", () => {
    // The code the reprise of the codes gives: the project's, a slash, the former code (#4896).
    const code = `PRJ-001/${"SP-".padEnd(92, "X")}`;
    expect(code).toHaveLength(100);
    const costs = costsOf("actual_costs_subproject");
    const long = costs.items.map((line) => ({ ...line, subproject_code: code }));
    render(costsGrid({ ...costs, items: long }));
    const shown = within(cellsOf("FA-2026-0521")[4] ?? grid()).getByText(code);
    expect(shown).toHaveAttribute("title", code);
    // The width bound is what leaves the label its place; jsdom does not measure the layout.
    expect(shown).toHaveClass("truncate", "max-w-3/5", "shrink-0");
    // The label keeps its place beside the code cut.
    expect(cellsOf("FA-2026-0521")[4]).toHaveTextContent(`${code}Poste de commande`);
  });

  it("keeps an excluded line visible, said excluded in words, with the reason of its exclusion [WF-CRE-0030-A]", () => {
    render(costsGrid(costsOf("actual_costs")));
    const cells = cellsOf("FA-2026-0295");
    expect(cells[5]).toHaveTextContent("Exclue");
    expect(cells[6]).toHaveTextContent("Réception du client, non budgétée");
  });

  it("shows in its totals row the general total of the lines retained the server gives, never a sum of the page [WF-CRE-0040-A]", () => {
    render(costsGrid(costsOf("actual_costs_page")));
    const total = within(grid()).getAllByRole("row").at(-1);
    expect(total).toHaveTextContent(/^Total général des lignes retenues\s*1\s413\s620,20$/);
  });

  it("offers no search, which the server does not make, and asks it to sort by the amount", async () => {
    render(costsGrid(costsOf("actual_costs")));
    expect(screen.queryByRole("search")).toBeNull();
    const heading = within(grid()).getByRole("columnheader", { name: /Montant/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?sort_by=amount&sort_order=asc`, {
        scroll: false,
      });
    });
  });

  it("asks the server to sort by each column, the scope, the reason and each column kept from the file, in both directions [WF-IHM-0060-A]", async () => {
    const { rerender } = render(costsGrid(costsOf("actual_costs")));
    const sortBy = async (name: string, asked: string) => {
      const heading = within(grid()).getByRole("columnheader", { name: new RegExp(name) });
      await userEvent.click(within(heading).getByRole("button"));
      await waitFor(() => {
        expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?${asked}`, { scroll: false });
      });
    };
    await sortBy("Poste", "sort_by=document_item&sort_order=asc");
    await sortBy("Périmètre suivi", "sort_by=in_tracked_scope&sort_order=asc");
    await sortBy("Motif de l’exclusion", "sort_by=excluded_reason&sort_order=asc");
    await sortBy("Fournisseur", "sort_by=passthrough.Fournisseur&sort_order=asc");
    // A column kept is named by the file: one with an accent and an apostrophe is encoded in the
    // address. The example, with "Texte de commande" renamed in the meta and in every line.
    const OLD = "Texte de commande";
    const NAME = "Élément d'OTP";
    const list = listOf("actual_costs");
    const renamed: CostRows = {
      items: list.items.map((line) =>
        costRow({
          ...line,
          passthrough: Object.fromEntries(
            Object.entries(line.passthrough).map(([key, value]) => [
              key === OLD ? NAME : key,
              value,
            ]),
          ),
        }),
      ),
      totals: list.totals,
      kept: list.meta.passthrough_columns.map((column) => (column === OLD ? NAME : column)),
    };
    rerender(costsGrid(renamed));
    await sortBy(NAME, "sort_by=passthrough.%C3%89l%C3%A9ment+d%27OTP&sort_order=asc");
    // Sorted ascending by a column kept, the address asks it descending.
    const ascending = { column: `passthrough.${NAME}`, order: "asc" } as const;
    rerender(costsGrid(renamed, { sort: ascending, search: undefined, size: undefined }));
    await sortBy(NAME, "sort_by=passthrough.%C3%89l%C3%A9ment+d%27OTP&sort_order=desc");
  });

  it("is named and headed in English too", () => {
    render(
      inLanguage(
        <CostsGrid costs={costsOf("actual_costs")} query={NO_QUERY} preferences={undefined} />,
        "en",
      ),
    );
    const english = screen.getByRole("grid", { name: "Actual costs" });
    expect(within(english).getByRole("columnheader", { name: /Document no\./ })).toBeVisible();
    expect(within(english).getAllByText("No subproject")).toHaveLength(15);
    expect(within(english).getByText("Excluded")).toBeVisible();
  });
});

describe("the totals of the actual costs", () => {
  it("presents the total of the tracked scope, the total excluded and the general total the server gives, and the date of the last import [WF-CRE-0040-A] [WF-CRE-0050-A]", () => {
    const list = listOf("actual_costs");
    render(inLanguage(<CostSummary totals={list.totals} lastImport={list.last_import_at} />));
    const totals = screen.getByRole("region", { name: "Totaux des lignes retenues" });
    expect(totals).toHaveTextContent(
      /Périmètre suivi.*1\s412\s970,20.*Exclu du périmètre suivi.*650,00.*Total général.*1\s413\s620,20/,
    );
    expect(within(totals).getAllByRole("img", { name: "Calculé" })).toHaveLength(3);
    expect(totals).toHaveTextContent(/Dernier import.*3 juin 2026/);
  });

  it("says no import has been made yet, rather than a date", () => {
    const list = example("actual_costs_empty") as CostList;
    render(inLanguage(<CostSummary totals={list.totals} lastImport={list.last_import_at} />));
    expect(screen.getByRole("region", { name: "Totaux des lignes retenues" })).toHaveTextContent(
      /Dernier import\s*Aucun import/,
    );
  });
});

describe("the filters of the actual costs, in the bar of the grid", () => {
  it("tell the scope, the sub-project and the period of the documents by chips, each lifted by its parameters [WF-IHM-0130-A] (#2916)", async () => {
    page.search = `sort_by=amount&in_tracked_scope=false&subproject_id=${COMMAND}&from=2026-04-01&to=2026-04-30`;
    const address = new URLSearchParams(page.search);
    const filters = readCostFilters(address);
    render(
      inLanguage(
        <CostsGrid
          costs={costsOf("actual_costs")}
          query={NO_QUERY}
          preferences={undefined}
          filters={filters}
          subproject={COMMAND}
          subprojects={SUBPROJECTS}
          panel={
            <CostFilterPanel filters={filters} subproject={COMMAND} subprojects={SUBPROJECTS} />
          }
        />,
      ),
    );
    const chips = screen.getByRole("list", { name: "Filtres actifs" });
    expect(chips).toHaveTextContent("Périmètre suivi : Exclues");
    expect(chips).toHaveTextContent("Sous-projet : SP-CMD — Poste de commande");
    expect(chips).toHaveTextContent("Date de pièce : du 1 avr. 2026 au 30 avr. 2026");
    await userEvent.click(
      screen.getByRole("button", {
        name: "Retirer le filtre Sous-projet : SP-CMD — Poste de commande",
      }),
    );
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=amount&in_tracked_scope=false&from=2026-04-01&to=2026-04-30`,
      { scroll: false },
    );
  });
});

describe("the filters of the actual costs", () => {
  /** Render the filters as the address asks them. */
  function renderFilters(search = "") {
    page.search = search;
    const address = new URLSearchParams(search);
    return render(
      inLanguage(
        <CostFilterPanel
          filters={readCostFilters(address)}
          subproject={address.get("subproject_id") ?? undefined}
          subprojects={SUBPROJECTS}
        />,
      ),
    );
  }

  it("asks the server for the excluded lines alone, by the address, back to the first page [WF-CRE-0040-A]", async () => {
    const { container } = renderFilters("sort_by=amount&sort_order=asc&offset=50");
    await openMenu("Périmètre");
    expect(screen.getByRole("radio", { name: "Toutes les lignes" })).toBeChecked();
    await userEvent.click(screen.getByRole("radio", { name: "Exclues" }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=amount&sort_order=asc&in_tracked_scope=false`,
      { scroll: false },
    );
    await expectAccessible(container);
  });

  it("lifts the filter on the scope, and presses the scope the address asks", async () => {
    renderFilters("in_tracked_scope=true");
    expect(menuSummary("Périmètre")).toBe("Suivies");
    await pick("Périmètre", "Toutes les lignes", "radio");
    expect(router.push).toHaveBeenLastCalledWith(PATHNAME, { scroll: false });
  });

  it("shows the scope asked chosen while the server reads the lines anew, and the address once it has answered", async () => {
    let arrive: () => void = () => undefined;
    const navigation = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    // A navigation of Next stays pending until the server has answered for the new address.
    router.push.mockImplementation(() => {
      startTransition(() => navigation);
    });
    const bar = (search: string) => {
      page.search = search;
      const filters = readCostFilters(new URLSearchParams(search));
      return inLanguage(
        <PendingAddress>
          <CostFilterPanel filters={filters} subproject={undefined} subprojects={SUBPROJECTS} />
        </PendingAddress>,
      );
    };
    const { rerender } = render(bar(""));
    await pick("Périmètre", "Exclues", "radio");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?in_tracked_scope=false`, {
      scroll: false,
    });
    // The address has not changed yet: the scope asked shows chosen, never the address before it.
    expect(menuSummary("Périmètre")).toBe("Exclues");
    // The server answers: the address names the scope, which the menu goes on showing chosen.
    await act(async () => {
      arrive();
      await navigation;
    });
    rerender(bar("in_tracked_scope=false"));
    expect(menuSummary("Périmètre")).toBe("Exclues");
  });

  it("asks the server for a sub-project, or for the lines charged to the project alone [WF-CRE-0040-A]", async () => {
    renderFilters();
    const select = screen.getByRole("combobox", { name: "Sous-projet" });
    await userEvent.selectOptions(select, "SP-CMD — Poste de commande");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?subproject_id=${COMMAND}`, {
      scroll: false,
    });
    await userEvent.selectOptions(select, "Hors sous-projet");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?subproject_id=unassigned`, {
      scroll: false,
    });
  });

  it("takes the costs back to their first page when a sub-project is chosen", async () => {
    renderFilters("sort_by=amount&sort_order=asc&offset=50");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Sous-projet" }),
      "SP-CMD — Poste de commande",
    );
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=amount&sort_order=asc&subproject_id=${COMMAND}`,
      { scroll: false },
    );
  });

  it("asks the server for the documents of a period, and lifts it when emptied [WF-CRE-0040-A]", async () => {
    const { unmount } = renderFilters("in_tracked_scope=true");
    await userEvent.type(screen.getByLabelText("Pièces du"), "2026-04-01");
    await userEvent.type(screen.getByLabelText("Pièces jusqu’au"), "2026-04-30");
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?in_tracked_scope=true&from=2026-04-01&to=2026-04-30`,
      { scroll: false },
    );
    unmount();
    renderFilters("from=2026-04-01&to=2026-04-30");
    expect(screen.getByLabelText("Pièces du")).toHaveValue("2026-04-01");
    await userEvent.clear(screen.getByLabelText("Pièces du"));
    await userEvent.clear(screen.getByLabelText("Pièces jusqu’au"));
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(PATHNAME, { scroll: false });
  });

  it("keeps the focus on the field that applied a period once the address arrives, and shows anew a period the address changes", async () => {
    const bar = (search: string) => {
      page.search = search;
      const filters = readCostFilters(new URLSearchParams(search));
      return inLanguage(
        <PendingAddress>
          <CostFilterPanel filters={filters} subproject={undefined} subprojects={SUBPROJECTS} />
        </PendingAddress>,
      );
    };
    const { rerender } = render(bar(""));
    await userEvent.type(screen.getByLabelText("Pièces du"), "2026-04-01");
    const apply = screen.getByLabelText("Pièces du");
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?from=2026-04-01`, { scroll: false });
    // The address applied arrives: the form stays, and the field with the focus (#537).
    rerender(bar("from=2026-04-01"));
    expect(screen.getByLabelText("Pièces du")).toBe(apply);
    expect(apply).toHaveFocus();
    // Back in the history to the address the entry was made over: it shows that address, the
    // entry given up.
    rerender(bar(""));
    expect(screen.getByLabelText("Pièces du")).toHaveValue("");
    // Back in the history: the address names another period, which the fields show.
    rerender(bar("from=2026-03-01"));
    expect(screen.getByLabelText("Pièces du")).toHaveValue("2026-03-01");
    expect(apply).toHaveFocus();
  });

  it("keeps a period entered and not applied, and the focus, through another filter that arrives meanwhile", async () => {
    const bar = (search: string) => {
      page.search = search;
      const filters = readCostFilters(new URLSearchParams(search));
      return inLanguage(
        <PendingAddress>
          <CostFilterPanel filters={filters} subproject={undefined} subprojects={SUBPROJECTS} />
        </PendingAddress>,
      );
    };
    const { rerender } = render(bar(""));
    const start = screen.getByLabelText("Pièces du");
    await userEvent.type(start, "2026-04-01");
    // The scope chosen arrives, the period of the address as it was: the entry stays (#553).
    rerender(bar("in_tracked_scope=false"));
    expect(screen.getByLabelText("Pièces du")).toBe(start);
    expect(start).toHaveValue("2026-04-01");
    expect(start).toHaveFocus();
  });

  it("keeps a bound of the period typed while the other was on its way, once a scope composed on it arrives (#557)", async () => {
    // The bar alone, as no screen shares the address last asked: its filters share it themselves.
    const bar = (search: string) => {
      page.search = search;
      const filters = readCostFilters(new URLSearchParams(search));
      return inLanguage(
        <PendingAddress>
          <CostFilterPanel filters={filters} subproject={undefined} subprojects={SUBPROJECTS} />
        </PendingAddress>,
      );
    };
    const { rerender } = render(bar(""));
    await userEvent.type(screen.getByLabelText("Pièces du"), "2026-04-01");
    await userEvent.keyboard("{Enter}");
    // Typed before the server answers, then a scope chosen, which carries the period sent.
    await userEvent.type(screen.getByLabelText("Pièces jusqu’au"), "2026-04-30");
    await pick("Périmètre", "Exclues", "radio");
    // Leaving the period with the end typed sent it too, and the scope goes on from it.
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?from=2026-04-01&to=2026-04-30&in_tracked_scope=false`,
      { scroll: false },
    );
    rerender(bar("from=2026-04-01&to=2026-04-30&in_tracked_scope=false"));
    expect(screen.getByLabelText("Pièces du")).toHaveValue("2026-04-01");
    expect(screen.getByLabelText("Pièces jusqu’au")).toHaveValue("2026-04-30");
  });

  it("keeps each bound of the period on its side of the other", async () => {
    renderFilters("from=2026-04-01&to=2026-04-30");
    expect(screen.getByLabelText("Pièces du")).toHaveAttribute("max", "2026-04-30");
    expect(screen.getByLabelText("Pièces jusqu’au")).toHaveAttribute("min", "2026-04-01");
    await userEvent.clear(screen.getByLabelText("Pièces jusqu’au"));
    expect(screen.getByLabelText("Pièces du")).not.toHaveAttribute("max");
  });

  it("keeps chosen a sub-project the address names that the project does not hold, said unknown", () => {
    const unknown = "01926f3a-7c00-7000-8000-000000000899";
    renderFilters(`subproject_id=${unknown}`);
    const select = screen.getByRole("combobox", { name: "Sous-projet" });
    expect(select).toHaveValue(unknown);
    expect(within(select).getByRole("option", { selected: true })).toHaveTextContent(
      /^Sous-projet inconnu$/,
    );
  });

  it("does not ask a date or a scope the contract would refuse", () => {
    expect(
      readCostFilters(new URLSearchParams("in_tracked_scope=yes&from=avril&to=2026-4-1")),
    ).toEqual({ scope: undefined, from: undefined, to: undefined });
  });

  it("does not ask a date the calendar does not hold", () => {
    expect(readCostFilters(new URLSearchParams("from=2026-02-30&to=2026-13-01"))).toEqual({
      scope: undefined,
      from: undefined,
      to: undefined,
    });
    expect(readCostFilters(new URLSearchParams("from=2028-02-29"))).toMatchObject({
      from: "2028-02-29",
    });
  });
});

describe("the pages of a list the server pages", () => {
  it("leads to the page before and the page after the one shown, the rest of the address kept [WF-CRE-0040-A]", () => {
    page.search = "in_tracked_scope=true&offset=1";
    const list = listOf("actual_costs_page");
    render(
      inLanguage(
        <ListPages
          list={COSTS_LIST}
          texts="actualCosts.pages.costs"
          page={list.meta}
          shown={list.items.length}
        />,
      ),
    );
    const pages = screen.getByRole("navigation", { name: "Pages des coûts réels" });
    expect(within(pages).getByRole("link", { name: /^Précédent/ })).toHaveAttribute(
      "href",
      `${PATHNAME}?in_tracked_scope=true`,
    );
    expect(within(pages).getByRole("link", { name: /^Suivant/ })).toHaveAttribute(
      "href",
      `${PATHNAME}?in_tracked_scope=true&offset=2`,
    );
  });

  it("shows a list the page holds whole on its one page, both turns inert, and nothing at all for a list the smallest page holds", () => {
    const list = listOf("actual_costs");
    const { container } = render(
      inLanguage(
        <ListPages
          list={COSTS_LIST}
          texts="actualCosts.pages.costs"
          page={list.meta}
          shown={list.items.length}
        />,
      ),
    );
    const pages = pagesOf("costs");
    for (const name of [/^Précédent/, /^Suivant/]) {
      expect(within(pages).getByRole("link", { name })).toHaveAttribute("aria-disabled", "true");
      expect(within(pages).getByRole("link", { name })).not.toHaveAttribute("href");
    }
    expect(pages).toHaveTextContent("Page 1 sur 1");
    // The size chosen can be taken back, though the list holds a single page.
    expect(screen.getByRole("combobox", { name: "Lignes par page" })).toHaveValue("50");
    const short = render(
      inLanguage(
        <ListPages
          list={COSTS_LIST}
          texts="actualCosts.pages.costs"
          page={{ limit: 50, offset: 0, total: 8 }}
          shown={8}
        />,
      ),
    );
    expect(short.container).toBeEmptyDOMElement();
    expect(container).not.toBeEmptyDOMElement();
  });

  it("says a page asked beyond the end, and leads back to the last page", () => {
    const beyond = example("cost_imports_beyond") as {
      readonly items: [];
      readonly meta: ListPage;
    };
    render(
      inLanguage(
        <ListPages
          list={IMPORTS_LIST}
          texts="actualCosts.pages.imports"
          page={beyond.meta}
          shown={beyond.items.length}
        />,
      ),
    );
    expect(screen.getByText("La page demandée est au-delà de la fin du journal.")).toBeVisible();
    expect(screen.getByRole("link", { name: /^Précédent/ })).toHaveAttribute("href", PATHNAME);
  });

  it("turns a page from the address last asked: a sort under way is kept, from the first page", async () => {
    page.search = "offset=1";
    const list = listOf("actual_costs_page");
    render(
      inLanguage(
        <PendingAddress>
          <CostsGrid
            costs={costsOf("actual_costs_page")}
            query={NO_QUERY}
            preferences={undefined}
          />
          <ListPages
            list={COSTS_LIST}
            texts="actualCosts.pages.costs"
            page={list.meta}
            shown={list.items.length}
          />
        </PendingAddress>,
      ),
    );
    const heading = within(grid()).getByRole("columnheader", { name: /Date de pièce/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=document_date&sort_order=asc`,
        { scroll: false },
      );
    });
    await userEvent.click(screen.getByRole("link", { name: /^Suivant/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=document_date&sort_order=asc`,
      { scroll: false },
    );
  });

  it("turns a page of the costs from a filter under way to their first page, and keeps the page of the journal", async () => {
    page.search = "offset=1&imports_offset=12";
    const list = listOf("actual_costs_page");
    const journal = example("cost_imports_beyond") as { readonly meta: ListPage };
    render(
      inLanguage(
        <PendingAddress>
          <CostFilterPanel
            filters={readCostFilters(new URLSearchParams(page.search))}
            subproject={undefined}
            subprojects={SUBPROJECTS}
          />
          <ListPages
            list={COSTS_LIST}
            texts="actualCosts.pages.costs"
            page={list.meta}
            shown={list.items.length}
          />
          <ListPages
            list={IMPORTS_LIST}
            texts="actualCosts.pages.imports"
            page={journal.meta}
            shown={0}
          />
        </PendingAddress>,
      ),
    );
    await pick("Périmètre", "Exclues", "radio");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?imports_offset=12&in_tracked_scope=false`,
      { scroll: false },
    );
    await userEvent.click(within(pagesOf("costs")).getByRole("link", { name: /^Suivant/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?imports_offset=12&in_tracked_scope=false`,
      { scroll: false },
    );
    await userEvent.click(within(pagesOf("journal")).getByRole("link", { name: /^Précédent/ }));
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?in_tracked_scope=false`, {
      scroll: false,
    });
  });

  it("keeps the page of the costs when the page of the journal is turned meanwhile: the costs are the same list", async () => {
    page.search = "offset=1&imports_offset=12";
    const list = listOf("actual_costs_page");
    const journal = example("cost_imports_beyond") as { readonly meta: ListPage };
    render(
      inLanguage(
        <PendingAddress>
          <ListPages
            list={COSTS_LIST}
            texts="actualCosts.pages.costs"
            page={list.meta}
            shown={list.items.length}
          />
          <ListPages
            list={IMPORTS_LIST}
            texts="actualCosts.pages.imports"
            page={journal.meta}
            shown={0}
          />
        </PendingAddress>,
      ),
    );
    await userEvent.click(within(pagesOf("journal")).getByRole("link", { name: /^Précédent/ }));
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?offset=1`, { scroll: false });
    // The journal turned reads nothing of the costs: their next page follows the one shown (#294).
    await userEvent.click(within(pagesOf("costs")).getByRole("link", { name: /^Suivant/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?offset=${String(1 + list.items.length)}`,
      { scroll: false },
    );
  });
  it("keeps the page of the costs when a line is shown meanwhile: a detail opened reads no other list", async () => {
    page.search = "offset=1";
    const list = listOf("actual_costs_page");
    render(
      inLanguage(
        <PendingAddress>
          <CostsGrid
            costs={costsOf("actual_costs_page")}
            query={NO_QUERY}
            preferences={undefined}
            linked
          />
          <ListPages
            list={COSTS_LIST}
            texts="actualCosts.pages.costs"
            page={list.meta}
            shown={list.items.length}
          />
        </PendingAddress>,
      ),
    );
    const [first] = list.items;
    await userEvent.click(
      within(grid()).getByRole("link", {
        name: `${first?.document_number ?? ""}, poste ${first?.document_item ?? ""}`,
      }),
    );
    const shown = `line=${first?.cost_line_id ?? ""}`;
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?offset=1&${shown}`, {
      scroll: false,
    });
    // The line asked and not arrived: the next page still follows the one shown.
    await userEvent.click(screen.getByRole("link", { name: /^Suivant/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?offset=${String(1 + list.items.length)}&${shown}`,
      { scroll: false },
    );
  });
});

describe("the journal of the imports", () => {
  /** The journal of an example. */
  function journalOf(name: "cost_imports" | "cost_imports_empty") {
    return example(name) as { readonly items: CostImport[]; readonly meta: ListPage };
  }

  it("presents each import with its date, its author, the period extracted and its counts of lines created, updated, unchanged and rejected [WF-CRE-0050-A]", async () => {
    const journal = journalOf("cost_imports");
    const { container } = render(
      inLanguage(<ImportJournal imports={journal.items} page={journal.meta} />),
    );
    const table = screen.getByRole("table", { name: "Journal des imports" });
    const rows = within(table).getAllByRole("row");
    expect(rows.map((row) => row.textContent)).toEqual([
      "DateParPériode extraiteCrééesMises à jourInchangéesRejetées",
      expect.stringMatching(/^3 juin 2026.*Camille Martinà partir du 01\/05\/202622000$/),
      expect.stringMatching(/^11 mai 2026.*Camille Martinjusqu’au 30\/04\/202606012\s345$/),
      expect.stringMatching(/^6 mai 2026.*Camille MartinNon renseignée00637$/),
      expect.stringMatching(/^4 mai 2026.*Camille Martindu 01\/04\/2026 au 30\/04\/20263001$/),
      expect.stringMatching(/^3 avr\. 2026.*Camille Martindu 01\/03\/2026 au 31\/03\/20263000$/),
    ]);
    await expectAccessible(container);
  });

  it("says a period the API does not give, or gives a bound of, and its counts in the format of the language [WF-CRE-0050-A]", () => {
    const journal = journalOf("cost_imports");
    render(inLanguage(<ImportJournal imports={journal.items} page={journal.meta} />));
    const rows = within(screen.getByRole("table", { name: "Journal des imports" }))
      .getAllByRole("row")
      .slice(1);
    expect(within(rows[0] ?? document.body).getByText("à partir du 01/05/2026")).toBeVisible();
    expect(within(rows[1] ?? document.body).getByText("jusqu’au 30/04/2026")).toBeVisible();
    expect(rows[1]?.querySelectorAll("td")[6]).toHaveTextContent(/^12\s345$/);
    // The lines the file carries as they were imported, counted apart from the rejected.
    expect(rows[2]?.querySelectorAll("td")[5]).toHaveTextContent(/^6$/);
    expect(within(rows[2] ?? document.body).getByText("Non renseignée")).toBeVisible();
  });

  it("writes its counts in English the English way", () => {
    const journal = journalOf("cost_imports");
    render(inLanguage(<ImportJournal imports={journal.items} page={journal.meta} />, "en"));
    expect(screen.getByText("12,345")).toBeVisible();
    expect(screen.getByText("until 30/04/2026")).toBeVisible();
  });

  it("says no import was ever made", () => {
    const journal = journalOf("cost_imports_empty");
    render(inLanguage(<ImportJournal imports={journal.items} page={journal.meta} />));
    expect(screen.getByRole("region", { name: "Journal des imports" })).toHaveTextContent(
      "Aucun coût réel n’a encore été importé.",
    );
  });
});
