// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { example, fakeClient } from "@/test/fixtures";
import { estimateReference } from "@/test/reference";

import { EstimateGrid, type EstimateGridProps } from "./estimate-grid";
import type { NodeList } from "./nodes";

// The headers of the columns of a grid carry their definition in a tooltip (US-0580/L2, #1137): the
// definition of the catalogue (`columns.<grid>.<column>.help`).

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const installation = example("nodes_installation") as NodeList;
const revision = example("revision") as components["schemas"]["Revision"];

/** The grid of the estimate of the witness, in a language, given what corrects its amounts. */
function renderGrid(locale: Locale = "fr", inflation?: EstimateGridProps["inflation"]) {
  server.client = fakeClient({});
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <EstimateGrid
        nodes={installation}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable={false}
        tasksEditable={false}
        query={{ sort: undefined, search: undefined, size: undefined }}
        filters={{}}
        preferences={undefined}
        inflation={inflation}
      />
    </NextIntlClientProvider>,
  );
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

/** The tooltip that says the help of a header, among those its focus opens (the mark Σ has one). */
async function helpTooltip(said: string | RegExp): Promise<HTMLElement> {
  return waitFor(() => {
    const found = screen
      .getAllByRole("tooltip")
      .find((tip) =>
        typeof said === "string" ? tip.textContent === said : said.test(tip.textContent),
      );
    if (found === undefined) {
      throw new Error("no tooltip says it");
    }
    return found;
  });
}

describe("the tooltip of the header of a column", () => {
  it("gives a column its definition of the catalogue [WF-IHM-0140-A]", async () => {
    renderGrid();
    const quantity = screen.getByRole("columnheader", { name: /Qté/ });
    await userEvent.hover(quantity);
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      CATALOGUES.fr.columns.estimate.quantity.help,
    );
  });

  it.each([
    ["fr", "Charge unitaire", "multipliée par sa quantité"],
    ["en", "Unit effort", "multiplied by its quantity"],
  ] as const)(
    "says, in %s, that a line bears a unit effort and that the total counts its quantity [US-5350] [WF-DEV-0050-A]",
    async (locale, unit, counted) => {
      renderGrid(locale);
      const { columns, grid } = CATALOGUES[locale];
      const header = screen
        .getAllByRole("columnheader")
        .find((each) => each.textContent.startsWith(grid.columns.hours));
      expect.assert(header !== undefined, "the grid has the column of the effort");
      await userEvent.hover(header);
      const tooltip = await helpTooltip(columns.estimate.hours.help);
      expect(tooltip).toHaveTextContent(unit);
      expect(tooltip).toHaveTextContent(counted);
      // The grid of the remaining to commit says the same of its own column.
      expect(columns.remaining.hours.help).toContain(unit);
      expect(columns.remaining.hours.help).toContain(counted);
      expect(columns.remaining.previousHours.help).toContain(unit);
    },
  );

  it.each([
    ["fr", "charge unitaire", "multipliée par sa quantité"],
    ["en", "unit effort", "multiplied by its quantity"],
  ] as const)(
    "says, in %s, that the load of a role counts the quantity of each line [US-5350] [WF-DEV-0050-A] [WF-DEV-0090-A]",
    (locale, unit, counted) => {
      const { help } = CATALOGUES[locale].columns.workloadDetail.hours;
      expect(help).toContain(unit);
      expect(help).toContain(counted);
    },
  );

  it("opens on the focus of the keyboard and speaks the language of the reader [WF-IHM-0140-A]", async () => {
    renderGrid("en");
    const header = screen.getByRole("columnheader", { name: /Amount \(reference year\)/ });
    header.focus();
    const tooltip = await helpTooltip(CATALOGUES.en.columns.estimate.referenceAmount.help);
    expect(tooltip).toHaveTextContent(CATALOGUES.en.columns.estimate.referenceAmount.help);
    // The mark Σ of the header opens its own tooltip on the same focus: one Escape each.
    await userEvent.keyboard("{Escape}{Escape}");
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(header).toHaveFocus();
  });

  it("names the year of reference and the rate of inflation on the header of the amount re-estimated, from the revision [WF-IHM-0140-A]", async () => {
    const { reference_year: referenceYear, inflation_rate: rate } = revision;
    if (rate === undefined) {
      throw new Error("the revision of the example keeps no rate of inflation");
    }
    renderGrid("fr", { referenceYear, rate });
    const header = screen.getByRole("columnheader", { name: /Montant réestimé/ });
    await userEvent.hover(header);
    const tooltip = await screen.findByRole("tooltip");
    // The witness: reference year 2026, inflation of 3 %.
    expect(referenceYear).toBe(2026);
    expect(rate).toBe("0.03");
    expect(tooltip).toHaveTextContent(/année de référence \(2026\)/);
    expect(tooltip).toHaveTextContent(/taux d’inflation de la révision \(3\s%/);
    expect(header).toHaveAccessibleDescription(/2026.*3\s%/);
  });

  it("speaks the language of the reader on that header, and names neither year nor rate when the revision is unknown [WF-IHM-0140-A]", async () => {
    const { unmount } = renderGrid("en", { referenceYear: 2027, rate: "0.025" });
    const header = screen.getByRole("columnheader", { name: /Re-estimated amount/ });
    header.focus();
    const tooltip = await helpTooltip(/reference year \(2027\)/);
    expect(tooltip).toHaveTextContent(/reference year \(2027\)/);
    expect(tooltip).toHaveTextContent(/inflation rate of the revision \(2\.5% a year\)/);
    unmount();
    renderGrid("fr");
    const plain = screen.getByRole("columnheader", { name: /Montant réestimé/ });
    await userEvent.hover(plain);
    await waitFor(() => {
      expect(plain).toHaveAccessibleDescription(
        CATALOGUES.fr.columns.estimate.reestimatedAmountStatic.help,
      );
    });
    expect(plain).not.toHaveAccessibleDescription(/2026|3\s?%/);
  });
});
