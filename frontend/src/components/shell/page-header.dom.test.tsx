// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";

import { COLLAPSE, collapseOf, type HeaderViews } from "./header-views";
import { PageHeader } from "./page-header";

/** Every view of the remaining to commit, given in an order of its own, not the header's. */
const VIEWS: HeaderViews = {
  exchanges: "/p/exchanges",
  spending: "/p/spending",
  kanban: "/p/kanban",
  workload: "/p/workload",
};

/** Render a header in a language, without its help, which needs the address of a screen. */
function header(views: HeaderViews | undefined, actions?: ReactNode, locale: Locale = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <PageHeader title="Écran" helped={false} views={views} actions={actions} />
    </NextIntlClientProvider>,
  );
}

/** The commands of the header, at the right of its title. */
function commands(container: HTMLElement): HTMLElement {
  const slot = container.querySelector<HTMLElement>('[data-slot="screen-commands"]');
  if (slot === null) {
    throw new Error("the header has no commands");
  }
  return slot;
}

describe("the links of the header of a screen to other views (US-4320, #5681)", () => {
  it.each([
    ["fr", ["Kanban", "Charge", "Dépenses", "Importer / Exporter"]],
    ["en", ["Kanban", "Workload", "Spending", "Import / Export"]],
  ] as const)(
    "bear in %s an icon and a short label each, the views linked first, the imports and exports last, whatever the order given [US-4320]",
    (locale, labels) => {
      const { container } = header(VIEWS, undefined, locale);
      const links = within(commands(container)).getAllByRole("link");
      expect(links.map((link) => link.textContent)).toEqual(labels);
      expect(links.map((link) => link.getAttribute("href"))).toEqual([
        "/p/kanban",
        "/p/workload",
        "/p/spending",
        "/p/exchanges",
      ]);
      for (const link of links) {
        expect(link.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
        expect(link).toHaveAccessibleName(link.textContent);
      }
    },
  );

  it("keeps the full name of the function to the tooltip of the link, with what it opens [US-4320]", async () => {
    header({ kanban: "/p/kanban" });
    await userEvent.tab();
    expect(screen.getByRole("link", { name: "Kanban" })).toHaveFocus();
    await screen.findByRole("tooltip");
    const shown = document.querySelector("[data-slot=tooltip-content]");
    expect([...(shown?.querySelectorAll("p") ?? [])].map((line) => line.textContent)).toEqual([
      "Kanban — démarrage des tâches",
      "Ouvre le kanban des tâches à faire, en cours et terminées.",
    ]);
  });

  it("makes every link an icon alone under one width of the header, together, its label kept for a reader [US-4320]", () => {
    const { container } = header(VIEWS);
    const links = within(commands(container)).getAllByRole("link");
    const shared = collapseOf(4);
    for (const link of links) {
      expect(link.className.split(" ")).toEqual(expect.arrayContaining(shared.link.split(" ")));
      expect(link.querySelector("span")?.className).toBe(shared.label);
    }
    // A CSS query on the header itself, no script: the header is the container measured.
    expect(container.firstElementChild?.className.split(" ")).toContain("@container/header");
    expect(shared.label).toMatch(/^@max-\[\d+rem\]\/header:sr-only$/);
  });

  it("collapses later the fewer links the header has, the widest for four and more [US-4320]", () => {
    const widths = COLLAPSE.map(({ label }) => Number(/\[(\d+)rem\]/.exec(label)?.[1]));
    expect(widths).toEqual([...widths].sort((a, b) => a - b));
    expect(new Set(widths).size).toBe(widths.length);
    expect(collapseOf(1)).toBe(COLLAPSE[0]);
    expect(collapseOf(6)).toBe(COLLAPSE.at(-1));
  });

  it("sets the links after the commands of the screen, and no slot when there is neither", () => {
    const { container, unmount } = header(
      { avatar: "/account/avatar", actualCostMapping: undefined },
      <button type="button">Commande</button>,
    );
    const slot = commands(container);
    expect([...slot.children].map((child) => child.textContent)).toEqual(["Commande", "Avatar"]);
    unmount();
    expect(
      header({ exchanges: undefined }).container.querySelector('[data-slot="screen-commands"]'),
    ).toBeNull();
  });
});

describe("a view offered but unavailable (US-4260, WF-IHM-0090)", () => {
  it("is drawn as the others, no link, marked unavailable and described by what it lacks [US-4260]", () => {
    const { container } = header({
      kanban: "/p/kanban",
      exchanges: {
        unavailable: { is_available: false, missing_conditions: ["may_create_revision"] },
      },
    });
    const links = within(commands(container)).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual(["Kanban", "Importer / Exporter"]);
    const [, exchanges] = links;
    expect(exchanges).toHaveAttribute("aria-disabled", "true");
    expect(exchanges).not.toHaveAttribute("href");
    expect(exchanges).toHaveAccessibleName("Importer / Exporter");
    expect(exchanges).toHaveAccessibleDescription(/Condition non remplie/);
  });

  it("collapses to an icon alone with the others, its name and its description kept, as the container narrows [US-4260]", () => {
    // The query of the container is measured in a browser only where the fake back can make a view
    // unavailable, which it does on no screen: here, that the unavailable view takes the very
    // classes of the available ones, its label out of sight (`sr-only`) but in the tree, which
    // names it and which its description follows.
    const { container } = header({
      kanban: "/p/kanban",
      exchanges: {
        unavailable: { is_available: false, missing_conditions: ["may_create_revision"] },
      },
    });
    const [kanban, exchanges] = within(commands(container)).getAllByRole("link");
    const { label, link } = collapseOf(2);
    for (const each of [kanban, exchanges]) {
      expect(each).toHaveClass(...link.split(" "));
      expect(each?.querySelector("span")).toHaveClass(label);
    }
    expect(exchanges).toHaveAccessibleName("Importer / Exporter");
    expect(exchanges).toHaveAccessibleDescription(/Condition non remplie/);
  });
});
