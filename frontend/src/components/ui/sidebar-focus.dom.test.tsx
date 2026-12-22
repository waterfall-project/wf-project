// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The side bar on a narrow screen (US-4810, #7119, #7170, #7182, #7185): a sheet no trigger of
 * Radix opens, which gives the focus back, as it closes, to what had it as it opened, or else, that
 * gone or unable to take it, to the button of the bar — which also takes it once the page of a link
 * followed removes that element, the sheet opened again before its arrival included.
 */
import { act, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { Sidebar, SidebarProvider, SidebarTrigger } from "./sidebar";

const address = vi.hoisted(() => ({ pathname: "/" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => address.pathname,
}));

afterEach(() => {
  address.pathname = "/";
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
        <button type="button">Ailleurs</button>
        <Sidebar>
          <button type="button">Dedans</button>
          <a
            href="#autre"
            onClick={(event) => {
              event.preventDefault();
            }}
          >
            Lien
          </a>
        </Sidebar>
      </SidebarProvider>
    </NextIntlClientProvider>
  );
  const view = render(page(true));
  removeField = () => {
    view.rerender(page(false));
  };
  navigate = (pathname, { keepsField }) => {
    address.pathname = pathname;
    view.rerender(page(keepsField));
  };
  return screen.getByRole("button", { name: CATALOGUES.fr.sidebar.expand });
}

/** Take the field of the page out of the document. */
let removeField: () => void;

/** Show the page of another address, which keeps the field or not. */
let navigate: (pathname: string, page: { keepsField: boolean }) => void;

/** Open the sheet by the keys given, and wait for the focus to be in it. */
async function open(keys: string) {
  await userEvent.keyboard(keys);
  await screen.findByRole("dialog");
  expect(screen.getByRole("button", { name: "Dedans" })).toHaveFocus();
}

/** Wait for the sheet to be closed; Radix gives the focus back in a task of its own. */
async function closed() {
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  expect(screen.queryByRole("dialog")).toBeNull();
}

/** Close the sheet by the keys given. */
async function close(keys: string) {
  await userEvent.keyboard(keys);
  await closed();
}

/** Open the sheet from the field, then follow its link; the field has the focus back. */
async function followLinkFromField(): Promise<HTMLElement> {
  const field = screen.getByRole("textbox", { name: "Champ" });
  await userEvent.click(field);
  await open("{Control>}b{/Control}");
  await userEvent.click(screen.getByRole("link", { name: "Lien" }));
  await closed();
  expect(field).toHaveFocus();
  return field;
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

  it("gives the focus to its button when the field can no longer take it [US-4810]", async () => {
    const trigger = renderNarrow();
    const field = screen.getByRole<HTMLInputElement>("textbox", { name: "Champ" });
    await userEvent.click(field);
    await open("{Control>}b{/Control}");
    field.disabled = true;
    await close("{Escape}");
    expect(trigger).toHaveFocus();
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("gives the focus to its button when nothing had it [US-4810]", async () => {
    const trigger = renderNarrow();
    expect(document.body).toHaveFocus();
    await open("{Control>}b{/Control}");
    await close("{Escape}");
    expect(trigger).toHaveFocus();
  });

  it("gives the focus to its button once the page of the link followed removes the field [US-4810]", async () => {
    const trigger = renderNarrow();
    await followLinkFromField();
    navigate("/autre", { keepsField: false });
    expect(trigger).toHaveFocus();
    // A focus given back, not an arrival of the keyboard: no tooltip over the page.
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("still awaits the page of the link followed, opened again before it arrives [US-4810]", async () => {
    const trigger = renderNarrow();
    await followLinkFromField();
    await open("{Control>}b{/Control}");
    await close("{Escape}");
    navigate("/autre", { keepsField: false });
    expect(trigger).toHaveFocus();
  });

  it("leaves the focus taken elsewhere before the page arrives [US-4810]", async () => {
    renderNarrow();
    await followLinkFromField();
    const elsewhere = screen.getByRole("button", { name: "Ailleurs" });
    await userEvent.click(elsewhere);
    navigate("/autre", { keepsField: false });
    expect(elsewhere).toHaveFocus();
  });

  it.each([
    [
      "a return with no link followed",
      async () => {
        const field = screen.getByRole("textbox", { name: "Champ" });
        await userEvent.click(field);
        await open("{Control>}b{/Control}");
        await close("{Escape}");
        return field;
      },
    ],
    [
      "the link followed",
      async () => {
        const field = await followLinkFromField();
        navigate("/autre", { keepsField: true });
        return field;
      },
    ],
    [
      "an address changed under the open sheet",
      async () => {
        const field = screen.getByRole("textbox", { name: "Champ" });
        await userEvent.click(field);
        await open("{Control>}b{/Control}");
        navigate("/autre", { keepsField: true });
        await closed();
        return field;
      },
    ],
  ])("moves no focus at a later address, after %s [US-4810]", async (_, leave) => {
    renderNarrow();
    const field = await leave();
    expect(field).toHaveFocus();
    act(() => {
      field.blur();
    });
    navigate("/plus-loin", { keepsField: false });
    expect(document.body).toHaveFocus();
  });
});
