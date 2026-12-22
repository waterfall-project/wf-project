// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The side bar on a narrow screen (US-4810, #7119): a sheet no trigger of Radix opens, which gives
 * the focus back to the button of the bar as it closes.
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

describe("the side bar on a narrow screen", () => {
  it("gives the focus back to the button that opened it, closed by Escape [US-4810]", async () => {
    vi.spyOn(window, "matchMedia").mockImplementation(
      (query) =>
        ({
          matches: true,
          media: query,
          addEventListener: () => undefined,
          removeEventListener: () => undefined,
        }) as unknown as MediaQueryList,
    );
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <SidebarProvider>
          <SidebarTrigger />
          <Sidebar>
            <button type="button">Dedans</button>
          </Sidebar>
        </SidebarProvider>
      </NextIntlClientProvider>,
    );
    await userEvent.tab();
    const trigger = screen.getByRole("button", { name: CATALOGUES.fr.sidebar.expand });
    expect(trigger).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    await screen.findByRole("dialog");
    expect(screen.getByRole("button", { name: "Dedans" })).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    // Radix gives the focus back in a task of its own.
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
  });
});
