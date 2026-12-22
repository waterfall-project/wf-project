// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { closeMenu, openMenu, pick } from "@/test/check-menu";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { readRiskFilters, type RiskState } from "./address";
import { RISK_GRID, riskRow, type RiskRows, type RiskSortColumn } from "./risk-grid";
import { RisksGrid } from "./risks-grid";
import { RiskFilterPanel } from "./risk-filters";

// The server of Next, as far as the grid needs it: the preferences it writes, the address it reads.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));
const PATHNAME = "/projects/p/revisions/r/risks";

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(page.search),
}));

type RiskList = { readonly items: components["schemas"]["Risk"][] } & Pick<RiskRows, "totals">;

const NO_QUERY: GridQuery<RiskSortColumn> = { sort: undefined, search: undefined, size: undefined };
// The spaces of the French formats: before a sign, and between thousands.
const NBSP = "\u00a0";
const NARROW = "\u202f";
const CABLING = "01926f3a-7c00-7000-8000-000000000751";

/** The risks of an example, as the page hands them to the grid. */
function risksOf(name: "risks" | "risks_empty" | "risks_opportunity"): RiskRows {
  const list = example(name) as RiskList;
  return { items: list.items.map(riskRow), totals: list.totals };
}

/** The grid of the risks on an example, in a language, as the address asked it. */
function risksGrid(
  risks: RiskRows,
  locale: Locale,
  query: GridQuery<RiskSortColumn> = NO_QUERY,
  originGrid?: string,
) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <RisksGrid risks={risks} query={query} preferences={undefined} originGrid={originGrid} />
    </NextIntlClientProvider>
  );
}

/** Render the grid of the risks on an example, in a language. */
function renderRisks(risks: RiskRows = risksOf("risks"), locale: Locale = "fr") {
  return render(risksGrid(risks, locale));
}

/** The grid of the risks. */
function grid(): HTMLElement {
  return screen.getByRole("grid", { name: "Registre des risques" });
}

/** The rows of the answer rendered, between the header and the totals. */
function bodyRows(): HTMLElement[] {
  return within(grid()).getAllByRole("row").slice(1, -1);
}

/** The cells of the row of a risk, by its label. */
function cellsOf(label: string): HTMLElement[] {
  const row = bodyRows().find((candidate) =>
    within(candidate).queryByRole("link", { name: label }),
  );
  return [...(row?.querySelectorAll("td") ?? [])];
}

/** A cell of the row of a risk, by its place in the row. */
function cell(label: string, position: number): HTMLElement {
  const found = cellsOf(label)[position];
  if (found === undefined) {
    throw new Error(`no cell ${position.toString()} in the row of ${label}`);
  }
  return found;
}

// The places of the columns in a row: label, probability, severity, provision, cost at the
// occurrence, reestimated of the occurred, state, review, cell.
const SEVERITY = 2;
const PROVISION = 3;
const OCCURRENCE = 4;
const REESTIMATED = 5;
const STATE = 6;
const TREND = 8;
const ZONE = 9;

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

/**
 * The width of the pane of the register at 1366 points, with no detail open: the window less the
 * menu and the margins, as `e2e/risks.spec.ts` measures it.
 */
const PANE_AT_1366 = 984;

describe("the grid of the risks", () => {
  it("presents the columns of the register, the cost at the occurrence, the reestimated of the occurred and the cell of the matrix, each risk as the API gives it [WF-RIS-0040-A]", async () => {
    const { container } = renderRisks();
    expect(
      within(grid())
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual([
      "Libellé",
      "Probabilité",
      "Gravité",
      "Provision",
      "Coût à la survenance",
      "Réestimé des survenus",
      "État",
      "Dernier réexamen",
      "Tendance",
      "",
    ]);
    expect(within(grid()).getByRole("columnheader", { name: /Case de la matrice/ })).toBeVisible();
    expect(cellsOf("Risque de reprise du câblage").map((each) => each.textContent)).toEqual([
      "Risque de reprise du câblage",
      `40${NBSP}%`,
      `1${NARROW}250${NARROW}000,00`,
      `500${NARROW}000,00`,
      "",
      "",
      "Identifié",
      "02/03/2026",
      "",
      "",
    ]);
    expect(cell("Retard de livraison des armoires", STATE)).toHaveTextContent("Survenu");
    expect(cell("Indisponibilité de l'automaticien", STATE)).toHaveTextContent("Écarté");
    await expectAccessible(container);
  });

  it("presents an opportunity with its negative severity, a provision of nought and the mention « Opportunité », and no other risk with it [US-3140] [WF-RIS-0040-A]", async () => {
    const { container } = renderRisks(risksOf("risks_opportunity"));
    const label = "Mise en service par l'automaticien du client";
    const cells = cellsOf(label).map((each) => each.textContent);
    expect(cells[0]).toBe(`${label}Opportunité`);
    expect(cells[SEVERITY]).toBe(`-6${NARROW}018,00`);
    expect(cells[PROVISION]).toBe("0,00");
    // The mention is in words, beside the label; the others bear none.
    expect(within(grid()).getAllByText("Opportunité")).toHaveLength(1);
    expect(cellsOf("Risque de reprise du câblage")[0]?.textContent).toBe(
      "Risque de reprise du câblage",
    );
    await expectAccessible(container);
  });

  it("names the mention in English too [US-3140]", () => {
    renderRisks(risksOf("risks_opportunity"), "en");
    expect(within(screen.getByRole("grid")).getByText("Opportunity")).toBeVisible();
  });

  it("leads from the label of a risk to its detail — its notes and the history of its reviews —, the rest of the address kept [WF-RIS-0040-A]", () => {
    page.search = "states=identified&sort_by=provision_amount&sort_order=desc";
    renderRisks();
    const link = within(grid()).getByRole("link", { name: "Risque de reprise du câblage" });
    expect(link).toHaveAttribute(
      "href",
      `${PATHNAME}?states=identified&sort_by=provision_amount&sort_order=desc&risk=${CABLING}`,
    );
    // Out of the order of tabulation: the grid is one stop.
    expect(link).toHaveAttribute("tabindex", "-1");
    expect(link).not.toHaveAttribute("aria-current");
  });

  it("says which risk the detail shows", () => {
    page.search = `risk=${CABLING}`;
    renderRisks();
    expect(
      within(grid()).getByRole("link", { name: "Risque de reprise du câblage" }),
    ).toHaveAttribute("aria-current", "true");
    expect(
      within(grid()).getByRole("link", { name: "Retard de livraison des armoires" }),
    ).not.toHaveAttribute("aria-current");
  });

  it("follows the label of a risk to its detail from the keyboard, Enter on its cell", async () => {
    renderRisks();
    const link = within(grid()).getByRole("link", { name: "Risque de reprise du câblage" });
    const followed = vi.fn((event: Event) => {
      event.preventDefault();
    });
    link.addEventListener("click", followed);
    cell("Risque de reprise du câblage", 0).focus();
    await userEvent.keyboard("{Enter}");
    expect(followed).toHaveBeenCalledTimes(1);
  });

  it("presents the severity and the provision of a risk as computed, and takes no entry of them, naming what they depend on [WF-IHM-0030-A]", async () => {
    renderRisks();
    for (const name of [/^Calculé\s*Gravité/, /^Calculé\s*Provision/]) {
      expect(within(grid()).getByRole("columnheader", { name })).toBeVisible();
    }
    const severity = cell("Risque de reprise du câblage", SEVERITY);
    const provision = cell("Risque de reprise du câblage", PROVISION);
    expect(severity).toHaveAccessibleName(/^Calculé/);
    expect(provision).toHaveAccessibleName(/^Calculé/);

    // Typed into, from the keyboard: refused, naming what the value depends on, nothing entered.
    severity.focus();
    await userEvent.keyboard("9");
    const refusal = screen.getByRole("dialog", { name: "Valeur calculée" });
    expect([...refusal.querySelectorAll("p")].map((p) => p.textContent)).toEqual([
      "Valeur calculée",
      `Gravité ne se saisit pas${NBSP}: Waterfall calcule cette valeur.`,
      "La gravité d’un risque est l’écart de son devis propre et de sa base.",
    ]);
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.keyboard("{Escape}");

    // Double-clicked: refused as well, never an entry.
    await userEvent.dblClick(provision);
    expect(screen.getByRole("dialog", { name: "Valeur calculée" })).toHaveTextContent(
      "Provision ne se saisit pas : Waterfall calcule cette valeur." +
        "La provision d’un risque est sa gravité pondérée par sa probabilité.",
    );
    expect(screen.queryByRole("textbox")).toBeNull();
    // Nothing is asked of the server: the risk names itself what they depend on.
    expect((server.client as FakeClient).calls).toEqual([]);
  });

  it("presents the cost at the occurrence of a risk occurred alone, computed, and the provision of the reference for a risk occurred or dismissed", async () => {
    renderRisks();
    expect(
      within(grid()).getByRole("columnheader", { name: /^Calculé\s*Coût à la survenance/ }),
    ).toBeVisible();
    const occurred = cell("Retard de livraison des armoires", OCCURRENCE);
    expect(occurred).toHaveTextContent("200,00");
    expect(occurred).toHaveAccessibleName(/^Calculé/);
    expect(cell("Retard de livraison des armoires", PROVISION)).toHaveTextContent("60,00");
    expect(cell("Indisponibilité de l'automaticien", PROVISION).textContent).toBe(
      `600${NARROW}000,00`,
    );
    for (const label of ["Risque de reprise du câblage", "Indisponibilité de l'automaticien"]) {
      expect(cell(label, OCCURRENCE).textContent).toBe("");
      expect(cell(label, OCCURRENCE)).not.toHaveAccessibleName(/^Calculé/);
    }

    // Typed into: refused, naming the rules the risk says, nothing asked of the server.
    occurred.focus();
    await userEvent.keyboard("9");
    expect(screen.getByRole("dialog", { name: "Valeur calculée" })).toHaveTextContent(
      "Coût à la survenance ne se saisit pas : Waterfall calcule cette valeur." +
        "Le coût à la survenance d’un risque est le total de son devis propre quand il a été déclaré survenu.",
    );
    await userEvent.keyboard("{Escape}");
    await userEvent.dblClick(cell("Retard de livraison des armoires", PROVISION));
    expect(screen.getByRole("dialog", { name: "Valeur calculée" })).toHaveTextContent(
      "La provision d’un risque survenu ou écarté est celle qu’il portait dans la révision de référence.",
    );
    expect((server.client as FakeClient).calls).toEqual([]);
  });

  it("shows the reestimated amount of a risk occurred beside its cost at the occurrence, as the server gives it, and nothing for the others [WF-RIS-0050-A]", () => {
    renderRisks();
    expect(cell("Retard de livraison des armoires", OCCURRENCE)).toHaveTextContent("200,00");
    expect(cell("Retard de livraison des armoires", REESTIMATED)).toHaveTextContent("200,00");
    for (const label of ["Risque de reprise du câblage", "Indisponibilité de l'automaticien"]) {
      expect(cell(label, REESTIMATED).textContent).toBe("");
    }
  });

  it("leads from a risk occurred to the estimate filtered on the lines that came of it, the context kept, and from no other [WF-RIS-0060-A]", () => {
    render(
      risksGrid(risksOf("risks"), "fr", NO_QUERY, "/projects/p/revisions/r/estimate?revision_id=r"),
    );
    const link = within(cell("Retard de livraison des armoires", STATE)).getByRole("link");
    expect(link).toHaveAttribute(
      "href",
      "/projects/p/revisions/r/estimate?revision_id=r&origin_risk_ids=01926f3a-7c00-7000-8000-000000000752",
    );
    expect(link).toHaveAccessibleName(
      "Survenu, voir les lignes issues de « Retard de livraison des armoires »",
    );
    for (const label of ["Risque de reprise du câblage", "Indisponibilité de l'automaticien"]) {
      expect(within(cell(label, STATE)).queryByRole("link")).toBeNull();
    }
  });

  it("leads nowhere when the session does not read the estimate [WF-RIS-0060-A]", () => {
    renderRisks();
    expect(within(cell("Retard de livraison des armoires", STATE)).queryByRole("link")).toBeNull();
  });

  it("names in a tooltip a label and a heading the width cuts, the register narrow enough for its pane at 1366 points [WF-IHM-0070-A] [US-3140]", () => {
    renderRisks();
    expect(screen.getByRole("link", { name: "Retard de livraison des armoires" })).toHaveAttribute(
      "title",
      "Retard de livraison des armoires",
    );
    for (const heading of ["Probabilité", "État", "Dernier réexamen", "Coût à la survenance"]) {
      const header = within(grid()).getByRole("columnheader", { name: new RegExp(heading) });
      expect(header.querySelector(`[title="${heading}"]`)).not.toBeNull();
    }
    // What counts: the columns, side by side, fit in the pane of the register at 1366 points.
    expect(
      RISK_GRID.columns.reduce((width, column) => width + column.width, 0),
    ).toBeLessThanOrEqual(PANE_AT_1366);
  });

  it("keeps the widths of the columns of the register — the label at 144, the cost at the occurrence and the reestimated of the occurred at 120 — and the tooltip of a label they cut [US-4370] [US-3780] (#5773)", () => {
    const width = (key: string) => RISK_GRID.columns.find((column) => column.key === key)?.width;
    expect(width("label")).toBe(144);
    expect(width("occurrence_cost")).toBe(120);
    expect(width("occurred_reestimated_amount")).toBe(120);
    // The grid lays out the amounts at their width (the label stretches to the pane); the label
    // it cuts says itself whole.
    const { container } = renderRisks();
    const label = "Retard de livraison des armoires";
    const cols = [...container.querySelectorAll("col")].map((col) => col.style.width);
    expect(cols[OCCURRENCE]).toBe("120px");
    expect(cols[REESTIMATED]).toBe("120px");
    // The label has no width on its `<col>`, it stretches: its 144 shows in the table, which is no
    // narrower than the sum of the columns (144 + 80 + 104 + 104 + 120 + 120 + 88 + 88 + 80 + 44).
    // The test document drops a width it cannot compute: the page as the server writes it says it.
    expect(renderToStaticMarkup(risksGrid(risksOf("risks"), "fr"))).toContain(
      'style="width:max(100%, 972px)"',
    );
    const link = screen.getByRole("link", { name: label });
    expect(link).toHaveClass("truncate");
    expect(link).toHaveAttribute("title", label);
  });

  it("sorts by the cost at the occurrence and by the reestimated amount of the occurred risks, as the contract does, and offers no sort on the cell of the matrix [WF-RIS-0050-A]", async () => {
    renderRisks();
    const header = (name: RegExp) => within(grid()).getByRole("columnheader", { name });
    expect(within(header(/Coût à la survenance/)).getByRole("button")).toBeVisible();
    expect(within(header(/Case de la matrice/)).queryByRole("button")).toBeNull();
    await userEvent.click(within(header(/Réestimé des survenus/)).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=occurred_reestimated_amount&sort_order=asc`,
        { scroll: false },
      );
    });
  });

  it("presents no cell of the grid for entry: a risk is entered by the epic of the risks", async () => {
    renderRisks();
    for (const position of [0, 1, OCCURRENCE, REESTIMATED, STATE, STATE + 1]) {
      cell("Risque de reprise du câblage", position).focus();
      await userEvent.keyboard("{F2}");
      expect(screen.queryByRole("textbox")).toBeNull();
    }
  });

  it("tells the trend in a tooltip the focus of its cell opens, as the pointer over the icon does, Escape dismissing it [US-3140] [WF-IHM-0070-A] (#5561)", async () => {
    renderRisks();
    const trend = cell("Risque de reprise du câblage", TREND);
    expect(screen.queryByRole("tooltip")).toBeNull();
    // The keyboard: the grid gives the focus to the cell, which bears the mark.
    trend.focus();
    const tip = await screen.findByRole("tooltip");
    expect(tip).toHaveTextContent(
      /En hausse : le risque pèse plus qu’à la dernière révision marquée/,
    );
    expect(within(trend).getByRole("img", { name: "En hausse" })).toHaveAccessibleDescription(
      /pèse plus qu’à la dernière révision marquée/,
    );
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("tooltip")).toBeNull();
    // The pointer: over the icon.
    trend.blur();
    await userEvent.hover(within(trend).getByRole("img", { name: "En hausse" }));
    expect(await screen.findByRole("tooltip")).toHaveTextContent(/pèse plus/);
    await userEvent.unhover(within(trend).getByRole("img", { name: "En hausse" }));
    await waitFor(() => {
      expect(screen.queryByRole("tooltip")).toBeNull();
    });
  });

  it("shows the trend of a risk by an icon of its own — up, down, stable, new — with its name and its tooltip, and nothing for a risk without one [US-3160] [WF-RIS-0040-A] [WF-IHM-0070-A]", () => {
    const rows = risksOf("risks");
    const [, second, third] = rows.items;
    const trends = ["up", "down", "stable", "new"] as const;
    const named = { up: "En hausse", down: "En baisse", stable: "Stable", new: "Nouveau" };
    const shapes = {
      up: "lucide-trending-up",
      down: "lucide-trending-down",
      stable: "lucide-equal",
      new: "lucide-sparkles",
    };
    for (const trend of trends) {
      const { unmount } = renderRisks({
        ...rows,
        items: rows.items.map((risk, rank) => (rank === 0 ? { ...risk, trend } : risk)),
      });
      const icon = within(cell("Risque de reprise du câblage", TREND)).getByRole("img", {
        name: named[trend],
      });
      expect(icon).not.toHaveAttribute("title");
      expect(icon.querySelector(`.${shapes[trend]}`)).not.toBeNull();
      unmount();
    }
    renderRisks(rows);
    // The example: the first risk is up, the occurred and the dismissed ones have none.
    expect(
      within(cell("Risque de reprise du câblage", TREND)).getByRole("img"),
    ).toHaveAccessibleName("En hausse");
    expect(second?.trend).toBeNull();
    expect(third?.trend).toBeNull();
    expect(within(cell("Retard de livraison des armoires", TREND)).queryByRole("img")).toBeNull();
    expect(within(cell("Indisponibilité de l'automaticien", TREND)).queryByRole("img")).toBeNull();
  });

  it("asks the server to sort by the trend, the column offering its sort [US-3160] [WF-RIS-0040-A]", async () => {
    renderRisks();
    const header = within(grid()).getByRole("columnheader", { name: /Tendance/ });
    await userEvent.click(within(header).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?sort_by=trend&sort_order=asc`, {
        scroll: false,
      });
    });
  });

  it("gives each risk the cell of the matrix the server classes it in, by a shape and a name, never by colour alone [WF-IHM-0070-A]", () => {
    renderRisks();
    const zone = (label: string) =>
      within(cell(label, ZONE)).getByRole("img").getAttribute("aria-label");
    expect(zone("Risque de reprise du câblage")).toBe("Vigilance");
    expect(zone("Retard de livraison des armoires")).toBe("Nominal");
    // 12 000 000 is over a tenth of the reference budget of the whole structure, 70 316 396,56:
    // its cell is of vigilance at a probability of 5 %, as the server classes it.
    expect(zone("Indisponibilité de l'automaticien")).toBe("Vigilance");
  });

  it("asks the server to sort by the provision, from the heaviest to the lightest [WF-RIS-0040-A]", async () => {
    const { rerender } = renderRisks();
    const heading = () => within(grid()).getByRole("columnheader", { name: /Provision/ });
    await userEvent.click(within(heading()).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=provision_amount&sort_order=asc`,
        { scroll: false },
      );
    });
    // The page reads anew, sorted as the address asks.
    page.search = "sort_by=provision_amount&sort_order=asc";
    rerender(
      risksGrid(risksOf("risks"), "fr", {
        sort: { column: "provision_amount", order: "asc" },
        search: undefined,
        size: undefined,
      }),
    );
    expect(heading()).toHaveAttribute("aria-sort", "ascending");
    await userEvent.click(within(heading()).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=provision_amount&sort_order=desc`,
        { scroll: false },
      );
    });
  });

  it("shows in its totals row the general total of the provisions the server gives, never a sum [WF-RIS-0040-A]", () => {
    renderRisks();
    const totals = within(grid()).getAllByRole("row").at(-1);
    expect(totals).toHaveTextContent(/^Total général.*1 100 060,00$/);
  });

  it("says no risk answers the request, its totals those of the server", () => {
    renderRisks(risksOf("risks_empty"));
    expect(grid()).toHaveTextContent("Aucune ligne ne répond à la demande.");
    expect(within(grid()).getAllByRole("row").at(-1)).toHaveTextContent(/^Total général.*0,00$/);
  });

  it("is named and headed in English too", () => {
    renderRisks(risksOf("risks"), "en");
    const english = screen.getByRole("grid", { name: "Risk register" });
    expect(within(english).getByRole("columnheader", { name: /Severity/ })).toBeVisible();
    expect(within(english).getAllByRole("row").at(-1)).toHaveTextContent(
      /^General total.*1,100,060\.00$/,
    );
  });
});

/** The filter of the risks by state, in French, the address filtering on `states`. */
function filterOf(states: readonly RiskState[]) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RiskStateFilter states={states} />
    </NextIntlClientProvider>
  );
}

/** The filter of the risks by state, the one filter of the panel of the register the tests need. */
function RiskStateFilter({ states }: { readonly states: readonly RiskState[] }) {
  return (
    <RiskFilterPanel
      states={states}
      filters={readRiskFilters(new URLSearchParams(), [], [])}
      fields={[]}
    />
  );
}

/** Render the filter of the risks by state, the address filtering on some. */
function renderFilter(states: readonly RiskState[]) {
  return render(filterOf(states));
}

/** The filter, by its name. */
function filter(): HTMLElement {
  return screen.getByRole("group", { name: "Filtrer par état" });
}

describe("the filter of the risks by state", () => {
  it("offers each state of the contract, and every state checked while the address filters on none [WF-RIS-0040-A]", async () => {
    const { container } = renderFilter([]);
    await openMenu("Filtrer par état");
    const pressed = within(filter())
      .getAllByRole("checkbox")
      .map((box) => [box.closest("label")?.textContent, box.getAttribute("aria-checked")]);
    expect(pressed).toEqual([
      ["Tous les états", "true"],
      ["Identifié", "false"],
      ["Survenu", "false"],
      ["Écarté", "false"],
    ]);
    await closeMenu();
    await expectAccessible(container);
  });

  it("asks the server to filter on a state chosen, by the address, the rest of it kept [WF-RIS-0040-A]", async () => {
    page.search = "sort_by=provision_amount&sort_order=desc";
    renderFilter([]);
    await pick("Filtrer par état", "Survenu");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=provision_amount&sort_order=desc&states=occurred`,
      { scroll: false },
    );
  });

  it("adds a state to those filtered on, in the order of the contract, and takes one off — from the address arrived, what was asked forgotten", async () => {
    page.search = "states=occurred";
    const { rerender } = renderFilter(["occurred"]);
    await openMenu("Filtrer par état");
    expect(within(filter()).getByRole("checkbox", { name: "Survenu" })).toBeChecked();
    await closeMenu();
    await pick("Filtrer par état", "Identifié");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?states=identified%2Coccurred`, {
      scroll: false,
    });
    // A navigation arrives — another than the one asked, which it replaced —: the next change
    // goes on from the address of the screen, what was asked forgotten (#288).
    page.search = "states=identified";
    rerender(filterOf(["identified"]));
    await pick("Filtrer par état", "Survenu");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?states=identified%2Coccurred`, {
      scroll: false,
    });
    // What was just asked is kept until it arrives: the next change goes on from it.
    await pick("Filtrer par état", "Identifié");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?states=occurred`, {
      scroll: false,
    });
  });

  it("lifts the filter on every state", async () => {
    page.search = "states=dismissed&search=automaticien";
    renderFilter(["dismissed"]);
    await pick("Filtrer par état", "Tous les états");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?search=automaticien`, {
      scroll: false,
    });
  });

  it("lifts the filter when the last state is chosen too: every state is every risk", async () => {
    page.search = "states=identified%2Coccurred&search=automaticien";
    renderFilter(["identified", "occurred"]);
    await pick("Filtrer par état", "Écarté");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?search=automaticien`, {
      scroll: false,
    });
  });
});

describe("the changes the screen makes to its address, before the server has answered", () => {
  /** Render the filter and the grid of the risks, as the page shares the address they ask. */
  function renderScreen() {
    return render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>
          <RiskStateFilter states={[]} />
          <RisksGrid risks={risksOf("risks")} query={NO_QUERY} preferences={undefined} />
        </PendingAddress>
      </NextIntlClientProvider>,
    );
  }

  it("compose: two states chosen in a row, then a sort, all asked of the server [WF-RIS-0040-A]", async () => {
    renderScreen();
    // The address of the screen stays the one before: no navigation has arrived.
    await pick("Filtrer par état", "Identifié");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?states=identified`, {
      scroll: false,
    });
    await pick("Filtrer par état", "Survenu");
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?states=identified%2Coccurred`, {
      scroll: false,
    });
    const heading = within(grid()).getByRole("columnheader", { name: /Provision/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?states=identified%2Coccurred&sort_by=provision_amount&sort_order=asc`,
        { scroll: false },
      );
    });
  });

  it("leave a click with a modifier to the browser, on the address shown — without the sort asked —, and navigate nothing themselves", async () => {
    renderScreen();
    const heading = within(grid()).getByRole("columnheader", { name: /Provision/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=provision_amount&sort_order=asc`,
        { scroll: false },
      );
    });
    const link = within(grid()).getByRole("link", { name: "Risque de reprise du câblage" });
    // The `href` is the address shown, the sort not arrived: a new tab opens without it (#288).
    expect(link).toHaveAttribute("href", `${PATHNAME}?risk=${CABLING}`);
    const pushes = router.push.mock.calls.length;
    fireEvent.click(link, { ctrlKey: true });
    fireEvent.click(link, { button: 1 });
    expect(router.push).toHaveBeenCalledTimes(pushes);
  });

  it("keep a sort under way when a risk is opened, by a click or from the keyboard [WF-RIS-0040-A]", async () => {
    renderScreen();
    const heading = within(grid()).getByRole("columnheader", { name: /Provision/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?sort_by=provision_amount&sort_order=asc`,
        { scroll: false },
      );
    });
    await userEvent.click(
      within(grid()).getByRole("link", { name: "Risque de reprise du câblage" }),
    );
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=provision_amount&sort_order=asc&risk=${CABLING}`,
      { scroll: false },
    );
    cell("Retard de livraison des armoires", 0).focus();
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?sort_by=provision_amount&sort_order=asc&risk=01926f3a-7c00-7000-8000-000000000752`,
      { scroll: false },
    );
  });

  it("records the number of rows per page the address shows, under the key of the registry, as for every flat table the server pages [WF-IHM-0060-A]", async () => {
    page.search = "limit=25";
    renderRisks();
    const writes = () =>
      (server.client as FakeClient).calls.filter(({ route }) => route === "PATCH /me/preferences");
    await waitFor(() => {
      expect(writes()).toHaveLength(1);
    });
    expect(writes()[0]?.body).toMatchObject({ grids: { risks: { page_size: 25 } } });
  });
});
