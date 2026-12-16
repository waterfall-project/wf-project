// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example, fakeClient } from "@/test/fixtures";

import { type ImportCount, NO_IMPORT_FILTERS, readImportFilters } from "./import-address";
import type { ImportSortColumn } from "./import-columns";
import { type CostImport, ImportJournal } from "./import-journal";
import { type ImportAuthor, ImportFilterPanel } from "./import-filters";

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

const NO_QUERY: GridQuery<ImportSortColumn> = { sort: undefined, search: undefined, size: 10 };
const CAMILLE = "01926f3a-7c00-7000-8000-000000000301";
const AUTHORS: readonly ImportAuthor[] = [{ id: CAMILLE, name: "Camille Martin" }];

/** An example of the journal. */
function journalOf(name: "cost_imports" | "cost_imports_empty") {
  return example(name) as {
    readonly items: CostImport[];
    readonly meta: { limit: number; offset: number; total: number };
  };
}

/** The journal as the address asks it, in a language. */
function journal(
  name: Parameters<typeof journalOf>[0] = "cost_imports",
  options: { locale?: Locale; query?: GridQuery<ImportSortColumn>; refused?: boolean } = {},
): ReactNode {
  const locale = options.locale ?? "fr";
  const { items, meta } = journalOf(name);
  const filters = readImportFilters(new URLSearchParams(page.search));
  const narrowed = page.search !== "";
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PendingAddress>
        <ImportJournal
          imports={items}
          page={meta}
          query={options.query ?? NO_QUERY}
          preferences={undefined}
          filters={filters}
          authors={AUTHORS}
          narrowed={narrowed}
          panel={<ImportFilterPanel filters={filters} authors={AUTHORS} />}
          refused={options.refused ?? false}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The grid of the journal. */
function grid(): HTMLElement {
  return screen.getByRole("grid", { name: "Journal des imports" });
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

describe("the journal of the imports", () => {
  it("presents each import with its date, its author, the start and the end of the period extracted and its counts of lines [WF-CRE-0050-A]", async () => {
    const { container } = render(journal());
    expect(
      within(grid())
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual([
      "Date",
      "Par",
      "Début de la période",
      "Fin de la période",
      "Créées",
      "Mises à jour",
      "Inchangées",
      "Rejetées",
    ]);
    const rows = within(grid()).getAllByRole("row");
    // A period not declared is an empty cell; the counts are in the format of the language.
    const may = rows
      .find((row) => row.textContent.startsWith("11 mai 2026"))
      ?.querySelectorAll("td");
    expect(may?.[2]).toHaveTextContent(/^$/);
    expect(may?.[3]).toHaveTextContent("30/04/2026");
    expect(may?.[7]).toHaveTextContent(/^12\s345$/);
    await expectAccessible(container);
  });

  it("says how many imports the filters retain, and writes its counts in English the English way [WF-CRE-0050-A]", () => {
    render(journal("cost_imports", { locale: "en" }));
    expect(screen.getByText("5 imports")).toBeVisible();
    expect(screen.getByText("12,345")).toBeVisible();
  });

  it("says no import was ever made, and not that a filter retains none [WF-CRE-0050-A] [US-4620]", () => {
    const { unmount } = render(journal("cost_imports_empty"));
    expect(screen.getByRole("region", { name: "Journal des imports" })).toHaveTextContent(
      "Aucun coût réel n’a encore été importé.",
    );
    unmount();
    page.search = "imports_created_count_min=900";
    render(journal("cost_imports_empty"));
    expect(screen.queryByText("Aucun coût réel n’a encore été importé.")).toBeNull();
    expect(screen.getByRole("grid", { name: "Journal des imports" })).toBeVisible();
  });

  it("asks the server to sort by each column, in the address under the prefix of the journal, the costs' sort left alone [WF-IHM-0130-A] [US-4620]", async () => {
    page.search = "sort_by=amount&sort_order=asc";
    render(journal());
    const headings: [string, string][] = [
      ["Par", "actor"],
      ["Début de la période", "period_from"],
      ["Fin de la période", "period_to"],
      ["Créées", "created_count"],
      ["Rejetées", "rejected_count"],
    ];
    for (const [name, column] of headings) {
      const heading = within(grid()).getByRole("columnheader", { name: new RegExp(name) });
      await userEvent.click(within(heading).getByRole("button"));
      await waitFor(() => {
        expect(router.push).toHaveBeenLastCalledWith(
          `${PATHNAME}?sort_by=amount&sort_order=asc&imports_sort_by=${column}&imports_sort_order=asc`,
          { scroll: false },
        );
      });
    }
  });

  it("asks the most recent first from the header of the date, and keeps the sort once shown [WF-IHM-0130-A] [US-4620]", async () => {
    render(
      journal("cost_imports", {
        query: { sort: { column: "actor", order: "asc" }, search: undefined, size: 10 },
      }),
    );
    const heading = within(grid()).getByRole("columnheader", { name: /^Date/ });
    await userEvent.click(within(heading).getByRole("button"));
    await waitFor(() => {
      expect(router.push).toHaveBeenLastCalledWith(
        `${PATHNAME}?imports_sort_by=imported_at&imports_sort_order=desc`,
        { scroll: false },
      );
    });
  });
});

describe("the filters of the journal of the imports", () => {
  it("write the bounds of a count under the prefix of the journal, back to the first page of the journal alone [WF-IHM-0130-A] [US-4620]", async () => {
    page.search = "offset=20&imports_offset=10&sort_by=amount";
    render(journal());
    await userEvent.click(screen.getByRole("button", { name: /^Filtres/ }));
    await userEvent.type(screen.getByRole("textbox", { name: "Créées, du" }), "3");
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      `${PATHNAME}?offset=20&sort_by=amount&imports_created_count_min=3`,
      { scroll: false },
    );
  });

  it("write the period of the date of the import as instants, and lift it when emptied [WF-IHM-0130-A] [US-4620]", async () => {
    page.search = "imports_from=2026-05-01T00:00:00Z&imports_to=2026-06-01T00:00:00Z";
    render(journal());
    await userEvent.click(screen.getByRole("button", { name: /^Filtres/ }));
    await waitFor(() => {
      expect(screen.getByLabelText("Importés depuis le")).not.toHaveValue("");
    });
    await userEvent.clear(screen.getByLabelText("Importés depuis le"));
    await userEvent.clear(screen.getByLabelText("Importés avant le"));
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(PATHNAME, { scroll: false });
  });

  it("choose the author among the accounts the journal names, and tell each filter on by a chip lifted by its parameters [WF-IHM-0130-A] [US-4620]", async () => {
    page.search = `imports_actor_id=${CAMILLE}&imports_rejected_count_min=1&imports_rejected_count_max=40`;
    render(journal());
    await userEvent.click(screen.getByRole("button", { name: /^Filtres/ }));
    expect(screen.getByLabelText("Par", { selector: "select" })).toHaveValue(CAMILLE);
    const chips = screen.getByRole("list", { name: "Filtres actifs" });
    expect(chips).toHaveTextContent("Par : Camille Martin");
    expect(chips).toHaveTextContent("Rejetées : de 1 à 40");
    await userEvent.click(screen.getByRole("button", { name: /Retirer le filtre Rejetées/ }));
    expect(router.push).toHaveBeenLastCalledWith(`${PATHNAME}?imports_actor_id=${CAMILLE}`, {
      scroll: false,
    });
  });

  it("tell an author the journal does not name as unknown, never by its identifier [US-4620]", () => {
    page.search = "imports_actor_id=01926f3a-7c00-7000-8000-0000000003ff";
    render(journal());
    expect(screen.getByRole("list", { name: "Filtres actifs" })).toHaveTextContent(
      "Par : Un compte",
    );
    expect(screen.queryByText(/0000000003ff/)).toBeNull();
  });

  it("say the journal unread when the API refuses the filters, and keep them to be changed [US-4620]", () => {
    page.search = "imports_created_count_min=9";
    render(journal("cost_imports", { refused: true }));
    expect(screen.getByText(/Le journal n’est pas lu/)).toBeVisible();
    expect(screen.queryByRole("grid")).toBeNull();
    expect(screen.getByRole("textbox", { name: "Créées, du" })).toBeVisible();
  });

  it("offer no filter state of their own when the address names none [WF-IHM-0130-A] [US-4620]", () => {
    expect(NO_IMPORT_FILTERS.actor).toBeUndefined();
    const counts: ImportCount[] = ["created_count", "rejected_count"];
    for (const count of counts) {
      expect(NO_IMPORT_FILTERS.counts[count]).toEqual({ min: undefined, max: undefined });
    }
  });
});
