// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PendingAddress } from "@/components/grid/pending-address";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { CATALOGUES } from "@/i18n/catalogues";

import { RiskSheet, type RiskStop } from "./risk-sheet";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
const address = vi.hoisted(() => ({ query: "states=identified&risk=b" }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/risks",
  useSearchParams: () => new URLSearchParams(address.query),
}));

const ORDER: readonly RiskStop[] = [
  { id: "a", label: "Premier" },
  { id: "b", label: "Deuxième" },
  { id: "c", label: "Troisième" },
];

const RISKS = "/projects/p/revisions/r/risks";

/** A command of the detail that opens a dialog, as « Réexaminer » does. */
function Command() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => {
          setOpen(true);
        }}
      >
        Réexaminer
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent aria-describedby={undefined}>
          <DialogTitle>Réexamen</DialogTitle>
          <button type="button">Enregistrer</button>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** The register's cells, a link to each risk. */
function Register() {
  return (
    <table role="grid">
      <tbody>
        <tr>
          {ORDER.map((each, row) => (
            <td key={each.id} data-row={row} data-column="label" tabIndex={-1}>
              <a href={`${RISKS}?states=identified&risk=${each.id}`}>{each.label}</a>
            </td>
          ))}
        </tr>
      </tbody>
    </table>
  );
}

/** The page, the sheet over it when the address names a risk. */
function page(risk: string | undefined, content: ReactNode = <Command />) {
  address.query = risk === undefined ? "states=identified" : `states=identified&risk=${risk}`;
  const place = ORDER.findIndex((each) => each.id === risk);
  const at = ORDER[place];
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <PendingAddress>
        <Register />
        {at === undefined ? null : (
          <RiskSheet risk={at} previous={ORDER[place - 1]} next={ORDER[place + 1]}>
            {content}
          </RiskSheet>
        )}
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

afterEach(() => {
  router.push.mockClear();
});

describe("the sheet of the detail of a risk", () => {
  it("is a dialog named by the risk, from the right edge and wider than the 24 rem of the column it replaces [US-4360]", () => {
    render(page("b"));
    const dialog = screen.getByRole("dialog", { name: "Deuxième" });
    expect(dialog.className).toContain("fixed");
    expect(dialog.className).toContain("right-0");
    expect(dialog.className).toContain("max-w-2xl");
  });

  it("closes by its command, the address without the risk and the rest of its query kept [US-4360]", async () => {
    render(page("b"));
    await userEvent.click(screen.getByRole("button", { name: "Fermer le détail du risque" }));
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    expect(router.push.mock.calls[0]?.[0]).toBe(`${RISKS}?states=identified`);
  });

  it("closes on Escape, and gives the focus back to the row of the risk in the register [US-4360]", async () => {
    const { rerender } = render(page("b"));
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    // The page answers with an address without the risk: the sheet is gone.
    rerender(page(undefined));
    await waitFor(() => {
      expect(document.activeElement).toBe(document.querySelector('td[data-row="1"]'));
    });
  });

  it("gives the focus back to the row of the risk the sheet opened with when a step led to a risk of another page, which the register holds no row of [US-4360]", async () => {
    const { rerender } = render(page("b"));
    // A step to a risk of another page: the sheet shows « z », the register holds no row of it.
    address.query = "states=identified&risk=z";
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <PendingAddress>
          <Register />
          <RiskSheet risk={{ id: "z", label: "Hors page" }}>
            <Command />
          </RiskSheet>
        </PendingAddress>
      </NextIntlClientProvider>,
    );
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    rerender(page(undefined));
    await waitFor(() => {
      expect(document.activeElement).toBe(document.querySelector('td[data-row="1"]'));
    });
  });

  it("gives the focus to the register itself when it holds no row of the risk shown nor of the one the sheet opened with, never to the body [US-4360]", async () => {
    const lone = (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <PendingAddress>
          <Register />
          <RiskSheet risk={{ id: "z", label: "Hors page" }}>
            <Command />
          </RiskSheet>
        </PendingAddress>
      </NextIntlClientProvider>
    );
    const { rerender } = render(lone);
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    rerender(page(undefined));
    await waitFor(() => {
      expect(document.activeElement).toBe(document.querySelector('[role="grid"]'));
    });
  });

  it("goes to the previous and the next risk of the register, without closing [US-4360]", () => {
    render(page("b"));
    expect(screen.getByRole("link", { name: "Risque précédent" }).getAttribute("href")).toBe(
      `${RISKS}?states=identified&risk=a`,
    );
    expect(screen.getByRole("link", { name: "Risque suivant" }).getAttribute("href")).toBe(
      `${RISKS}?states=identified&risk=c`,
    );
    expect(screen.getByRole("dialog", { name: "Deuxième" })).toBeTruthy();
  });

  it("leaves « précédent » unavailable at the first risk and « suivant » at the last [US-4360]", () => {
    const { unmount } = render(page("a"));
    expect(screen.queryByRole("link", { name: "Risque précédent" })).toBeNull();
    expect(
      screen.getByRole("button", { name: "Risque précédent" }).getAttribute("aria-disabled"),
    ).toBe("true");
    expect(screen.getByRole("link", { name: "Risque suivant" })).toBeTruthy();
    unmount();
    render(page("c"));
    expect(screen.queryByRole("link", { name: "Risque suivant" })).toBeNull();
    expect(
      screen.getByRole("button", { name: "Risque suivant" }).getAttribute("aria-disabled"),
    ).toBe("true");
  });

  it("opens the dialog of a command above it, which its focus trap does not block, and Escape closes the dialog before the sheet [US-4360]", async () => {
    render(page("b"));
    await userEvent.click(screen.getByRole("button", { name: "Réexaminer" }));
    const dialog = await screen.findByRole("dialog", { name: "Réexamen" });
    // The dialog follows the sheet in the document: it stacks over it.
    const sheet = document.querySelector('[data-slot="sheet-content"]');
    expect(sheet).not.toBeNull();
    const order = sheet === null ? 0 : sheet.compareDocumentPosition(dialog);
    expect(order & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(dialog.contains(document.activeElement)).toBe(true);
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Réexamen" })).toBeNull();
    });
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog", { name: "Deuxième" })).toBeTruthy();
  });
});
