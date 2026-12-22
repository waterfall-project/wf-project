// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The pages of the history of the imports on the screen of a nature (US-4260, #6137): the address
 * keeps the nature (`kind`) and the context while the pages turn. A path of its own in a browser
 * cannot show it: the fake back answers the first example of `listImports`, six imports on one
 * page, whatever it is asked, and the contract holds no example of a list of several pages.
 */
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { ListPages } from "@/components/grid/list-pages";
import { CATALOGUES } from "@/i18n/catalogues";

import { EXCHANGES_LIST } from "./import-address";
import { ImportList } from "./import-list";

const PATHNAME = "/projects/p/revisions/r/exchanges";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams("as_of=2026-05-31&kind=estimate&offset=10"),
}));

/** The list of the imports, none on the page shown, in French. */
function emptyPage(total: number, ofKind: boolean, start: string, current?: string) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <ImportList imports={[]} total={total} current={current} start={start} ofKind={ofKind} />
    </NextIntlClientProvider>,
  );
}

const { none, noneOfKind, noneOnPage, firstPage } = CATALOGUES.fr.exchanges.list;

describe("the list of the imports of a nature", () => {
  it.each([
    ["of a nature", true, "as_of=2026-05-31&kind=estimate"],
    ["of every nature", false, "as_of=2026-05-31"],
  ])(
    "says a page past the end holds none, not that none was opened, and leads to the first page, the rest of the address kept: %s [US-4260] [US-4810]",
    (_, ofKind, kept) => {
      emptyPage(7, ofKind, `${PATHNAME}?${kept}&offset=10`);
      expect(screen.queryByRole("table")).toBeNull();
      expect(screen.getByText(noneOnPage)).toBeVisible();
      expect(screen.queryByText(none)).toBeNull();
      expect(screen.queryByText(noneOfKind)).toBeNull();
      expect(screen.queryByText(/Aucun des 0/)).toBeNull();
      expect(screen.getByRole("link", { name: firstPage })).toHaveAttribute(
        "href",
        `${PATHNAME}?${kept}`,
      );
    },
  );

  it("keeps the report shown on the way back to the first page [US-4810]", () => {
    emptyPage(7, true, `${PATHNAME}?kind=estimate&offset=10`, "i");
    expect(screen.getByRole("link", { name: firstPage })).toHaveAttribute(
      "href",
      `${PATHNAME}?kind=estimate&import=i`,
    );
  });

  it.each([
    ["of a nature", true, noneOfKind],
    ["of every nature", false, none],
  ])("says an empty list by its own text, with no way back: %s [US-4810]", (_, ofKind, text) => {
    emptyPage(0, ofKind, PATHNAME);
    expect(screen.getByText(text)).toBeVisible();
    expect(screen.queryByText(noneOnPage)).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
  });
});

describe("the pages of the imports of a nature", () => {
  it("keep the nature and the context of the address when they turn [US-4260]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ListPages
          list={EXCHANGES_LIST}
          texts="actualCosts.pages.exchanges"
          page={{ offset: 10, limit: 10, total: 30 }}
          shown={10}
        />
      </NextIntlClientProvider>,
    );
    const nav = screen.getByRole("navigation", { name: /imports/i });
    const hrefs = within(nav)
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(hrefs).toEqual([
      `${PATHNAME}?as_of=2026-05-31&kind=estimate`,
      `${PATHNAME}?as_of=2026-05-31&kind=estimate&offset=20`,
    ]);
  });
});
