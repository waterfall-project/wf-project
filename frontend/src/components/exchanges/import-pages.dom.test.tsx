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

import { ImportList } from "./import-list";
import { EXCHANGES_LIST } from "./offers";

const PATHNAME = "/projects/p/revisions/r/exchanges";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams("as_of=2026-05-31&kind=estimate&offset=10"),
}));

describe("the list of the imports of a nature", () => {
  it("says the usual empty list, not « none of the 0 », for a page past the end read with a nature [US-4260]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ImportList imports={[]} total={7} read={0} current={undefined} start={PATHNAME} />
      </NextIntlClientProvider>,
    );
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByText(CATALOGUES.fr.exchanges.list.none)).toBeVisible();
    expect(screen.queryByText(/Aucun des 0/)).toBeNull();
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
