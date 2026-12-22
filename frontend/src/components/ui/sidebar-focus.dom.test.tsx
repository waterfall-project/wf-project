// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The side bar on a narrow screen (US-4810, #7119, #7170): a sheet no trigger of Radix opens,
 * which gives the focus back, as it closes, to what had it as it opened, or else to the button of
 * the bar.
 */
import { act, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { Sidebar, SidebarProvider, SidebarTrigger } from "./sidebar";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => "/",
}));

afterEach(() => {
  vi.restoreAllMocks();
});

/** The bar on a narrow screen, beside a field of the page; its button, in the document. */
function renderNarrow(): HTMLElement {
  vi.spyOn(window, "matchMedia").mockImplementation(
    (query) =>
      ({
        matches: true,
        media: query,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
      }) as unknown as MediaQueryList,
  );
  const page = (shown: boolean) => (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <SidebarProvider>
        <SidebarTrigger />
        {shown ? <input aria-label="Champ" /> : null}
        <Sidebar>
          <button type="button">Dedans</button>
        </Sidebar>
      </SidebarProvider>
    </NextIntlClientProvider>
  );
  const view = render(page(true));
  removeField = () => {
    view.rerender(page(false));
  };
  return screen.getByRole("button", { name: CATALOGUES.fr.sidebar.expand });
}

/** Take the field of the page out of the document. */
let removeField: () => void;

/** Open the sheet by the keys given, and wait for the focus to be in it. */
async function open(keys: string) {
  await userEvent.keyboard(keys);
  await screen.findByRole("dialog");
  expect(screen.getByRole("button", { name: "Dedans" })).toHaveFocus();
}

/** Close the sheet by the keys given; Radix gives the focus back in a task of its own. */
async function close(keys: string) {
  await userEvent.keyboard(keys);
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  expect(screen.queryByRole("dialog")).toBeNull();
}

describe("the side bar on a narrow screen", () => {
  it("gives the focus back to the button that opened it, closed by Escape [US-4810]", async () => {
    const trigger = renderNarrow();
    await userEvent.tab();
    expect(trigger).toHaveFocus();
    await open("{Enter}");
    await close("{Escape}");
    expect(trigger).toHaveFocus();
  });

  it.each([
    ["Escape", "{Escape}"],
    ["a second Ctrl+B", "{Control>}b{/Control}"],
  ])("gives the focus back to the field Ctrl+B left, closed by %s [US-4810]", async (_, keys) => {
    renderNarrow();
    const field = screen.getByRole("textbox", { name: "Champ" });
    await userEvent.click(field);
    await open("{Control>}b{/Control}");
    await close(keys);
    expect(field).toHaveFocus();
  });

  it("gives the focus to its button once the field is gone [US-4810]", async () => {
    const trigger = renderNarrow();
    await userEvent.click(screen.getByRole("textbox", { name: "Champ" }));
    await open("{Control>}b{/Control}");
    removeField();
    await close("{Escape}");
    expect(trigger).toHaveFocus();
  });

  it("gives the focus to its button when nothing had it [US-4810]", async () => {
    const trigger = renderNarrow();
    expect(document.body).toHaveFocus();
    await open("{Control>}b{/Control}");
    await close("{Escape}");
    expect(trigger).toHaveFocus();
  });
});
