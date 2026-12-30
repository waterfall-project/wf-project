// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The links of the shell, shown on every screen, prefetch nothing: each page they lead to would
 * ask the API for the account and the project (US-5730). Outside a build of production, the link
 * of Next prefetches nothing whatever it is asked: what each link tells it is what is held here,
 * next/link replaced by an anchor that says it.
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { example, fakeClient } from "@/test/fixtures";

import { Shell } from "./shell";

vi.mock("next/link", async () => import("@/test/next-link"));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient({ "GET /tasks": "tasks_none" }) }));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: vi.fn() }),
  // A page of a revision: the side bar, the breadcrumb and the switcher all lead somewhere.
  usePathname: () => `/projects/${PROJECT}/revisions/${REVISION}/planning`,
  useSearchParams: () => new URLSearchParams(),
}));

const account = example("me") as components["schemas"]["UserSelf"];

/** Every link shown, none of which asks Next to prefetch. */
function expectNoPrefetch(links: readonly HTMLElement[]) {
  expect(links.length).toBeGreaterThan(0);
  for (const link of links) {
    expect(link, link.textContent).toHaveAttribute("data-prefetch", "false");
  }
}

describe("the links of the shell", () => {
  it("prefetch no page: side bar, top bar, breadcrumb, project switcher and account menu [US-5730]", async () => {
    render(
      <Shell
        locale="fr"
        account={account}
        preference="default"
        theme="default"
        permissions={account.permissions}
        remembered={undefined}
        sidebarOpen
      >
        <main />
      </Shell>,
    );
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    expectNoPrefetch(within(nav).getAllByRole("link"));
    const banner = within(screen.getByRole("banner"));
    expectNoPrefetch(within(banner.getByRole("navigation")).getAllByRole("link"));
    expectNoPrefetch(screen.getAllByRole("link"));

    // The menus draw their links only once open.
    // The project open, not named yet by its screen: the two entries of the switcher are links.
    await userEvent.click(screen.getByRole("button", { name: /Projet ouvert/ }));
    const choices = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expect(choices).toHaveLength(2);
    expectNoPrefetch(choices);
    await userEvent.keyboard("{Escape}");
    await userEvent.click(banner.getByRole("button", { name: "Compte de Camille Martin, CM" }));
    const entries = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expectNoPrefetch(entries.filter((entry) => entry.hasAttribute("href")));
  });
});
