// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The focus of a link to another page of a list that leaves with its page (US-4810, #7121): at an
 * end of the list and back to the first page, it goes to the list, or else to the title of the
 * screen, and never takes it from where it is.
 */
import { act, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { ImportList, type ImportListProps } from "@/components/exchanges/import-list";
import { CATALOGUES } from "@/i18n/catalogues";
import type { ListPage, PagedList } from "@/navigation/pages";
import { example } from "@/test/fixtures";

import { ListPages } from "./list-pages";

const PATHNAME = "/reference/costs";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(),
}));

const LIST: PagedList = { page: "offset", reads: ["offset"] };

const listed = example("imports") as { items: ImportListProps["imports"] };

function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <h1>Écran</h1>
      {children}
      <button type="button">Autre</button>
    </NextIntlClientProvider>
  );
}

/** The pages of a list of 150 rows, at an offset, in the card of the list. */
function pages(offset: number, card = true, page: Partial<ListPage> = {}) {
  const list = (
    <ListPages
      list={LIST}
      title="Rôles"
      page={{ offset, limit: 50, total: 150, ...page }}
      shown={50}
    />
  );
  return inFrench(card ? <section aria-label="Liste">{list}</section> : list);
}

const next = () => screen.getByRole("link", { name: "Suivant, Rôles" });
const previous = () => screen.getByRole("link", { name: "Précédent, Rôles" });

/** Give the focus to a link, then show the page read, once its commit is made. */
async function follow(link: HTMLElement, show: () => void) {
  link.focus();
  expect(link).toHaveFocus();
  await act(async () => {
    show();
    await Promise.resolve();
  });
}

describe("the link to another page that leaves with its page", () => {
  it("gives the focus to the list when « Suivant » turns inert at its end [US-4810]", async () => {
    const { rerender } = render(pages(50));
    await follow(next(), () => {
      rerender(pages(100));
    });
    const list = screen.getByRole("region", { name: "Liste" });
    expect(list).toHaveFocus();
    expect(list).toHaveAttribute("tabindex", "-1");
  });

  it("gives it to the title of the screen when no named list holds the link [US-4810]", async () => {
    const { rerender } = render(pages(50, false));
    await follow(previous(), () => {
      rerender(pages(0, false));
    });
    expect(screen.getByRole("heading", { name: "Écran" })).toHaveFocus();
  });

  it("gives it to the list when the pages leave altogether, the list down to one page [US-4810]", async () => {
    const { rerender } = render(pages(50));
    await follow(next(), () => {
      rerender(pages(0, true, { total: 3 }));
    });
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.getByRole("region", { name: "Liste" })).toHaveFocus();
  });

  it("leaves the focus on a link that stays [US-4810]", async () => {
    const { rerender } = render(pages(0));
    const link = next();
    await follow(link, () => {
      rerender(pages(50));
    });
    expect(link).toHaveFocus();
  });

  it("takes the focus from no one: the link not holding it, as at the load of a page [US-4810]", async () => {
    const { rerender } = render(pages(50));
    screen.getByRole("button", { name: "Autre" }).focus();
    await act(async () => {
      rerender(pages(100));
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "Autre" })).toHaveFocus();
  });

  it("leaves the focus on the document when nothing held it, the link removed [US-4810]", async () => {
    const { rerender } = render(pages(50));
    const link = next();
    expect(document.body).toHaveFocus();
    await act(async () => {
      rerender(pages(100));
      await Promise.resolve();
    });
    expect(link).not.toBeInTheDocument();
    expect(document.body).toHaveFocus();
  });

  it("gives the focus to the list of the imports when the way back to its first page leaves with the page past the end [US-4810]", async () => {
    const imports = (items: ImportListProps["imports"]) =>
      inFrench(<ImportList imports={items} total={2} current={undefined} start={PATHNAME} />);
    const { rerender } = render(imports([]));
    await follow(screen.getByRole("link", { name: CATALOGUES.fr.exchanges.list.firstPage }), () => {
      rerender(imports(listed.items));
    });
    expect(screen.getByRole("region", { name: CATALOGUES.fr.exchanges.list.title })).toHaveFocus();
  });
});
