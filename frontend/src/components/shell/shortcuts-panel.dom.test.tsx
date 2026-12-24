// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The panel of the keyboard shortcuts (US-4340): « ? » outside a field, or the button of the help,
 * opens the keys of the screen by group, written as the tooltips write them, those no button bears
 * included; the keys several entries of the register declare alike make one line; Escape closes it
 * and gives the focus back; a screen reader reads it, in both languages.
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { PageHeader } from "./page-header";
import { ShortcutsPanel } from "./shortcuts-panel";

const at = vi.hoisted(() => ({ pathname: "/projects/p/revisions/r/planning" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => at.pathname,
}));

vi.mock("@/api/actions/help", () => ({
  readHelp: vi.fn(() => Promise.resolve(undefined)),
}));

beforeEach(() => {
  at.pathname = "/projects/p/revisions/r/planning";
});

/** The panel next to a screen's header and a field, in a language. */
function renderScreen(locale: "fr" | "en" = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <PageHeader title="Planification" />
      <button type="button">Cellule</button>
      <input aria-label="Ailleurs" />
      <ShortcutsPanel />
    </NextIntlClientProvider>,
  );
}

/** The keys of the panel, written. */
function keysOf(dialog: HTMLElement): string[] {
  return within(dialog)
    .getAllByText(/./, { selector: "kbd" })
    .map((kbd) => kbd.textContent);
}

/** The section of a group of the panel, by the name of the group. */
function sectionOf(dialog: HTMLElement, group: string): HTMLElement {
  const section = within(dialog).getByRole("heading", { name: group }).closest("section");
  if (section === null) {
    throw new Error(`no section ${group}`);
  }
  return section;
}

describe("the panel of the keyboard shortcuts", () => {
  it("opens by « ? » outside a field, by group, the keys no button bears included, and Escape gives the focus back [US-4340]", async () => {
    const user = userEvent.setup();
    renderScreen();
    screen.getByRole("button", { name: "Cellule" }).focus();
    await user.keyboard("?");
    const dialog = await screen.findByRole("dialog", { name: "Raccourcis clavier" });
    expect(
      within(dialog)
        .getAllByRole("heading", { level: 3 })
        .map((h) => h.textContent),
    ).toEqual(["Déplacement", "Saisie", "Structure", "Sélection", "Affichage"]);
    // Moving in a grid, entering a cell, selecting rows, the menu of a cell: no button bears them.
    for (const text of [
      "Passer à la cellule voisine",
      "Entrer en saisie dans la cellule, comme en tapant un caractère ou par un double-clic",
      "Sélectionner la ligne",
      "Ouvrir le menu de la cellule",
    ]) {
      expect(within(dialog).getByText(text, { selector: "dt" })).toBeInTheDocument();
    }
    // Written as the tooltips write them: Ctrl for the workstation, arrows by their signs.
    expect(keysOf(dialog)).toContain("Ctrl+Z");
    expect(keysOf(dialog)).toContain("↑");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Raccourcis clavier" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cellule" })).toHaveFocus();
  });

  it("makes one line of the keys several entries declare alike on the screen: Insert, Space [US-4340]", async () => {
    const user = userEvent.setup();
    renderScreen();
    await user.keyboard("?");
    const dialog = await screen.findByRole("dialog", { name: "Raccourcis clavier" });
    const structure = sectionOf(dialog, "Structure");
    const insert = within(structure)
      .getAllByText("Inser", { selector: "kbd" })
      .map((kbd) =>
        [...(kbd.closest("div")?.querySelectorAll("dt") ?? [])].map((name) => name.textContent),
      );
    expect(insert).toEqual([["Créer la première tâche", "Insérer une tâche en dessous"]]);
    const selection = sectionOf(dialog, "Sélection");
    expect(within(selection).getAllByText("Espace", { selector: "kbd" })).toHaveLength(1);
  });

  it("holds the keys of the screen only: a screen without a grid lists those of every screen [US-4340]", async () => {
    const user = userEvent.setup();
    at.pathname = "/account";
    renderScreen();
    await user.keyboard("?");
    const dialog = await screen.findByRole("dialog", { name: "Raccourcis clavier" });
    expect(within(dialog).queryByText("Passer à la cellule voisine")).not.toBeInTheDocument();
    expect(within(dialog).getByText("Ouvrir l’aide de l’écran")).toBeInTheDocument();
    expect(keysOf(dialog)).toEqual(["F1", "Ctrl+B", "?"]);
  });

  it.each([
    ["fr", "Seulement dans le volet des détails"],
    ["en", "Only in the details pane"],
  ] as const)(
    "says where a key of a part of the screen holds, in %s [US-4340] [#6110]",
    async (locale, where) => {
      const user = userEvent.setup();
      renderScreen(locale);
      await user.keyboard("?");
      const dialog = await screen.findByRole("dialog");
      // The bold of the editor holds in the pane of the details; the side bar's Ctrl+B everywhere.
      const bold = within(dialog)
        .getByText(locale === "fr" ? "Gras" : "Bold")
        .closest("dt");
      expect(bold).toHaveTextContent(where);
      const sidebar = within(dialog)
        .getByText(locale === "fr" ? /^Replier ou déplier/ : /^Collapse or expand/)
        .closest("dt");
      expect(sidebar).not.toHaveTextContent(where);
    },
  );

  it("leaves « ? » to a field [US-4340]", async () => {
    const user = userEvent.setup();
    renderScreen();
    await user.click(screen.getByRole("textbox", { name: "Ailleurs" }));
    await user.keyboard("?");
    expect(screen.getByRole("textbox", { name: "Ailleurs" })).toHaveValue("?");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it.each(["alertdialog", "menu"])("stays closed over an open %s [US-4340]", async (role) => {
    const user = userEvent.setup();
    renderScreen();
    const over = document.createElement("div");
    over.setAttribute("role", role);
    document.body.append(over);
    await user.click(screen.getByRole("button", { name: "Cellule" }));
    await user.keyboard("?");
    expect(screen.queryByRole("dialog", { name: "Raccourcis clavier" })).not.toBeInTheDocument();
    over.remove();
  });

  it("opens from the panel of the help, which gives way to it, Escape giving the focus back to the help's button [US-4340]", async () => {
    const user = userEvent.setup();
    renderScreen();
    await user.click(screen.getByRole("button", { name: "Aide" }));
    const help = await screen.findByRole("dialog", { name: "Aide" });
    await user.click(within(help).getByRole("button", { name: "Raccourcis clavier" }));
    expect(await screen.findByRole("dialog", { name: "Raccourcis clavier" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Aide" })).not.toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("button", { name: "Aide" })).toHaveFocus();
  });

  it.each([
    ["fr", "Raccourcis clavier", "Déplacement"],
    ["en", "Keyboard shortcuts", "Moving"],
  ] as const)(
    "is named, grouped and read by a screen reader in %s [US-4340]",
    async (locale, title, group) => {
      const user = userEvent.setup();
      const { baseElement } = renderScreen(locale);
      await user.keyboard("?");
      const dialog = await screen.findByRole("dialog", { name: title });
      const region = within(dialog).getByRole("region", { name: title });
      expect(region).toHaveAttribute("tabindex", "0");
      // Tab goes from the close button to the region that scrolls.
      const close = within(dialog).getByRole("button", { name: /^(Fermer|Close)/ });
      close.focus();
      await user.tab();
      expect(region).toHaveFocus();
      expect(within(dialog).getByRole("heading", { name: group })).toBeInTheDocument();
      // The keys are not hidden from a screen reader, as the tooltips' are.
      expect(
        within(dialog).getAllByText("↑", { selector: "kbd" })[0]?.closest("[aria-hidden]"),
      ).toBe(null);
      await expectAccessible(baseElement);
    },
  );
});
