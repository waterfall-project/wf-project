// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { useMessages } from "next-intl";
import { type ReactElement, useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { useHeldCommand, useHeldWrites } from "@/components/commands/held";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { SIDEBAR_COOKIE } from "@/components/ui/sidebar-state";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { dismissLeftRefusals, type WriteAnswer } from "@/navigation/held-writes";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { tasksRegion } from "@/test/task-panel";
import { CLIENT_NAMESPACES, clientCatalogue } from "@/i18n/client-namespaces";
import { CATALOGUES } from "@/i18n/catalogues";

import { Shell, type ShellProps } from "./shell";
import { ShowProject } from "./shown-project";

// The server of Next, as far as the shell needs it: the fake back, which the tracker asks, for
// an account, for the tasks of its user that still run.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

// The address the browser shows, as the router of Next gives it to a client component.
const address = vi.hoisted(() => ({ pathname: "/", search: new URLSearchParams() }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  // The router of Next, whose refresh the tracker of the shell calls at the end of a task (#3103).
  useRouter: () => ({ refresh: vi.fn() }),
  usePathname: () => address.pathname,
  useSearchParams: () => address.search,
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const account = example("me") as components["schemas"]["UserSelf"];
const { permissions } = account;
const project = example("project") as components["schemas"]["Project"];

/** A page in the shell, in French, for the account and the session of the contract. */
function inShell(props: Partial<ShellProps> = {}, page = <main />) {
  return (
    <Shell
      locale="fr"
      account={account}
      preference="default"
      theme="default"
      permissions={permissions}
      remembered={undefined}
      sidebarOpen
      {...props}
    >
      {page}
    </Shell>
  );
}

/** Render a page in the shell. */
function shell(props: Partial<ShellProps> = {}, page = <main />) {
  return render(inShell(props, page));
}

/** The bar of the shell. */
function bar() {
  return within(screen.getByRole("banner"));
}

/** Show an address, as a navigation of the browser would. */
function visit(pathname: string, search = "") {
  address.pathname = pathname;
  address.search = new URLSearchParams(search);
}

/** Make the window a narrow screen: every query of its width answers that it is one. */
function narrow() {
  vi.spyOn(window, "matchMedia").mockImplementation(
    (query) =>
      ({
        matches: true,
        media: query,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
      }) as unknown as MediaQueryList,
  );
}

/** Serve the fake back: no task of the user runs. */
function serve(): FakeClient {
  const client = fakeClient({ "GET /tasks": "tasks_none" });
  server.client = client;
  return client;
}

beforeEach(() => {
  visit("/");
  document.cookie = `${SIDEBAR_COOKIE}=; path=/; max-age=0`;
  serve();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the shell", () => {
  it.each([
    ["fr", "Replier la barre latérale", "Compte de Camille Martin, CM"],
    ["en", "Collapse the side bar", "Account of Camille Martin, CM"],
  ] as const)(
    "sets the side bar beside the bar of the page, which folds it, shows where the page sits, follows the tasks and opens the account, in %s",
    async (locale, fold, account) => {
      const { container } = shell({ locale });
      expect(bar().getByRole("button", { name: fold })).toHaveAttribute("aria-expanded", "true");
      expect(bar().getByRole("navigation")).toHaveTextContent(
        locale === "fr" ? "Liste des projets" : "List of projects",
      );
      expect(
        bar().getByRole("button", { name: /^(Tâches et messages|Tasks and messages)$/ }),
      ).toHaveAttribute("aria-expanded", "false");
      expect(bar().getByRole("button", { name: account })).toHaveAttribute("aria-haspopup", "menu");
      expect(
        screen.getByRole("navigation", { name: /^(Fonctions|Functions)$/ }),
      ).toBeInTheDocument();
      await expectAccessible(container);
    },
  );

  it.each([
    ["fr", "Compte de Camille Martin, "],
    ["en", "Account of Camille Martin, "],
  ] as const)(
    "names the button of the account with the initials its avatar shows [US-1170], in %s",
    (locale, start) => {
      shell({ locale });
      const account = bar().getByRole("button", { name: new RegExp(`^${start}`) });
      // The initials are the visible text of the button, and decorative: the name carries them.
      const shown = account.querySelector("[aria-hidden='true']")?.textContent ?? "";
      expect(shown).toBe("CM");
      expect(account).toHaveAccessibleName(`${start}${shown}`);
    },
  );

  it("passes the accented initials of the avatar to the name of the button [US-1170]", () => {
    shell({ account: { ...account, first_name: "Éric", last_name: "Moreau" } });
    const button = bar().getByRole("button", { name: "Compte de Éric Moreau, ÉM" });
    expect(button.querySelector("[aria-hidden='true']")?.textContent).toBe("ÉM");
  });

  it("names the button of an account without initials by the account alone, with no comma left hanging", () => {
    shell({ account: { ...account, first_name: "", last_name: "" } });
    const button = bar().getByRole("button", { name: "Compte de" });
    expect(button.getAttribute("aria-label")).not.toContain(",");
  });

  it("gives every button of the bar an icon, hidden from a screen reader", () => {
    shell();
    for (const button of bar().getAllByRole("button")) {
      expect(button.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    }
  });

  it("folds the side bar into a rail of icons, whose entries keep their names and show them in a tooltip, and keeps it folded", async () => {
    shell();
    const fold = bar().getByRole("button", { name: "Replier la barre latérale" });
    await userEvent.click(fold);

    expect(fold).toHaveAccessibleName("Déplier la barre latérale");
    expect(fold).toHaveAttribute("aria-expanded", "false");
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute(
      "data-state",
      "collapsed",
    );
    expect(document.cookie).toContain(`${SIDEBAR_COOKIE}=false`);
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const link = within(nav).getByRole("link", { name: "Liste des projets" });
    // A key first: after a click, a focus no key preceded opens no tooltip (radix-ui 1.10).
    await userEvent.keyboard("{Shift}");
    act(() => {
      link.focus();
    });
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Liste des projets");
    await userEvent.keyboard("{Escape}");

    // A block of the FBS, pressed in the rail, unfolds the bar on its functions.
    await userEvent.click(within(nav).getByRole("button", { name: "Portefeuille" }));
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute("data-state", "expanded");
    expect(within(nav).getByRole("link", { name: "Portefeuille de projets" })).toBeInTheDocument();
    await userEvent.click(bar().getByRole("button", { name: "Replier la barre latérale" }));

    // The foot of the bar unfolds it again, as the button of the bar of the page does.
    const [, foot] = screen.getAllByRole("button", { name: "Déplier la barre latérale" });
    await userEvent.click(foot ?? fold);
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute("data-state", "expanded");
    expect(document.cookie).toContain(`${SIDEBAR_COOKIE}=true`);
  });

  it("starts folded when the user left it folded, and folds or unfolds with Ctrl+B", async () => {
    shell({ sidebarOpen: false });
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute(
      "data-state",
      "collapsed",
    );
    await userEvent.keyboard("{Control>}b{/Control}");
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute("data-state", "expanded");
    await userEvent.keyboard("{Meta>}b{/Meta}");
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute(
      "data-state",
      "collapsed",
    );
    await userEvent.keyboard("b");
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute(
      "data-state",
      "collapsed",
    );
  });

  // aucune exigence : propre à l'US (US-4340, une commande montre sa touche à son info-bulle).
  it("shows Ctrl+B at the tooltip of the button that folds the bar, its keys read from the register", async () => {
    shell();
    const fold = bar().getByRole("button", { name: "Replier la barre latérale" });
    expect(fold).toHaveAttribute("aria-keyshortcuts", "Control+B Meta+B");
    act(() => {
      fold.focus();
    });
    const tip = await screen.findByRole("tooltip");
    expect(tip).toHaveTextContent(CATALOGUES.fr.commands.sidebar.help);
    expect(document.querySelector("[data-slot=tooltip-content] kbd")?.textContent).toBe("Ctrl+B");
    await userEvent.keyboard("{Escape}");
  });

  it("slides the side bar over the page on a narrow screen, a dialog named for it", async () => {
    narrow();
    shell();
    expect(screen.queryByRole("navigation", { name: "Fonctions" })).toBeNull();
    const open = bar().getByRole("button", { name: "Déplier la barre latérale" });

    await userEvent.click(open);

    const sheet = await screen.findByRole("dialog", { name: "Barre latérale" });
    expect(within(sheet).getByRole("navigation", { name: "Fonctions" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
  });

  it("opens the menu of the account on its name and address, its preferences, its pages, and the way out", async () => {
    shell();
    await userEvent.click(bar().getByRole("button", { name: "Compte de Camille Martin, CM" }));
    const menu = screen.getByRole("menu");
    expect(menu).toHaveTextContent("Camille Martin");
    expect(menu).toHaveTextContent("camille.martin@example.com");
    expect(within(menu).getByRole("menuitem", { name: /^Langue/ })).toBeInTheDocument();
    expect(within(menu).getByRole("menuitem", { name: /^Mode d’affichage/ })).toBeInTheDocument();
    const pages = ["Mon compte", "Changer l’avatar"].map((name) =>
      within(menu).getByRole("menuitem", { name }).getAttribute("href"),
    );
    expect(pages).toEqual(["/account", "/account/avatar"]);
    expect(within(menu).getByRole("menuitem", { name: "Se déconnecter" })).not.toHaveAttribute(
      "aria-disabled",
    );
    for (const item of within(menu).getAllByRole("menuitem")) {
      expect(item.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    }
    await expectAccessible(menu);
  });

  it("offers no preference in the menu of an account whose preferences it was not given", async () => {
    shell({ preference: undefined, theme: undefined });
    await userEvent.click(bar().getByRole("button", { name: "Compte de Camille Martin, CM" }));
    const menu = screen.getByRole("menu");
    expect(menu).not.toHaveTextContent("Préférences");
    expect(within(menu).queryByRole("menuitem", { name: /^Langue/ })).toBeNull();
    expect(within(menu).getByRole("menuitem", { name: "Mon compte" })).toBeInTheDocument();
  });

  it("holds the pieces of the side bar within its provider only", () => {
    expect(() => render(<SidebarTrigger />)).toThrow(
      "a piece of the side bar is rendered within a SidebarProvider only",
    );
  });

  it("offers neither the menu of the account nor the side bar without an account: the logo leads home", () => {
    shell({ account: undefined, preference: undefined, theme: undefined, permissions: undefined });
    expect(bar().queryByRole("button", { name: /^Compte de/ })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "Fonctions" })).toBeNull();
    expect(bar().queryByRole("button", { name: /barre latérale/ })).toBeNull();
    expect(bar().getByRole("link", { name: "Waterfall" })).toHaveAttribute("href", "/");
  });

  it("names a project without a code by its name alone, in the breadcrumb and in the rail [US-3790]", async () => {
    visit(`/projects/${PROJECT}/revisions/${REVISION}/risks`, "as_of=2026-05-31");
    shell(
      {},
      <main>
        <ShowProject project={{ ...project, code: null }} />
      </main>,
    );
    const crumbs = bar().getByRole("navigation", { name: "Fil d’Ariane" });
    expect(
      await within(crumbs).findByRole("link", { name: "Modernisation du poste de commande" }),
    ).toHaveAttribute("href", `/projects/${PROJECT}?revision_id=${REVISION}&as_of=2026-05-31`);
    await userEvent.click(bar().getByRole("button", { name: "Replier la barre latérale" }));
    // A key first: after a click, a focus no key preceded opens no tooltip (radix-ui 1.10).
    await userEvent.keyboard("{Shift}");
    const choice = screen.getByRole("button", { name: /^Modernisation du poste de commande/ });
    act(() => {
      choice.focus();
    });
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      /^Modernisation du poste de commande$/,
    );
  });

  it("says the code and the name of the project open in the tooltip of the rail [US-3790]", async () => {
    visit(`/projects/${PROJECT}/revisions/${REVISION}/risks`, "as_of=2026-05-31");
    shell(
      {},
      <main>
        <ShowProject project={project} />
      </main>,
    );
    await userEvent.click(bar().getByRole("button", { name: "Replier la barre latérale" }));
    // A key first: after a click, a focus no key preceded opens no tooltip (radix-ui 1.10).
    await userEvent.keyboard("{Shift}");
    const choice = await screen.findByRole("button", {
      name: /^Modernisation du poste de commande/,
    });
    act(() => {
      choice.focus();
    });
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "PRJ-001 — Modernisation du poste de commande",
    );
  });

  it("says no project is open outside any project, and leads to the list of projects", async () => {
    visit("/portfolio/projects");
    shell();
    expect(bar().getByRole("navigation", { name: "Fil d’Ariane" })).toHaveTextContent(
      "PortefeuillePortefeuille de projets",
    );
    await userEvent.click(screen.getByRole("button", { name: "Aucun projet ouvert" }));
    const menu = screen.getByRole("menu");
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((item) => item.getAttribute("href")),
    ).toEqual(["/?is_contributor=false"]);
  });

  it("names the project its screen hands on, by its code and its name, in the side bar and in the breadcrumb [US-3790]", async () => {
    visit(`/projects/${PROJECT}/revisions/${REVISION}/risks`, "as_of=2026-05-31");
    shell(
      {},
      <main>
        <ShowProject project={project} />
      </main>,
    );
    const choice = await screen.findByRole("button", {
      name: "Modernisation du poste de commande PRJ-001 En cours",
    });
    // Its state by the one badge of the states (#523), found by its role and its name, not by the
    // classes of its style (#2279).
    expect(within(choice).getByRole("img", { name: "En cours" })).toBeInTheDocument();
    const crumbs = bar().getByRole("navigation", { name: "Fil d’Ariane" });
    expect(within(crumbs).getByRole("link", { name: "Liste des projets" })).toHaveAttribute(
      "href",
      "/",
    );
    expect(
      within(crumbs).getByRole("link", { name: "PRJ-001 — Modernisation du poste de commande" }),
    ).toHaveAttribute("href", `/projects/${PROJECT}?revision_id=${REVISION}&as_of=2026-05-31`);
    expect(within(crumbs).getByText("Gestion des risques")).toHaveAttribute("aria-current", "page");

    await userEvent.click(choice);
    expect(
      within(screen.getByRole("menu"))
        .getAllByRole("menuitem")
        .map((item) => item.getAttribute("href")),
    ).toEqual([
      "/?is_contributor=false",
      `/projects/${PROJECT}?revision_id=${REVISION}&as_of=2026-05-31`,
    ]);
  });

  it("offers the list lifted, from the choice of a project, only to a session that may read every project (#522)", async () => {
    // Without « consulter tous les projets », the list lifted is the list filtered: no link
    // promises it, and the choice leads home.
    visit("/portfolio/projects");
    const estimator = (example("me_estimator") as components["schemas"]["UserSelf"]).permissions;
    shell({ permissions: estimator });
    await userEvent.click(screen.getByRole("button", { name: "Aucun projet ouvert" }));
    const items = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expect(items.map((item) => [item.textContent, item.getAttribute("href")])).toEqual([
      ["Mes projets", "/"],
    ]);
    expect(document.querySelector('a[href*="is_contributor=false"]')).toBeNull();
  });

  it("names the planning without a link in the breadcrumb of a costing engineer on the imports and exports, and with one for a session that reads it (#521)", () => {
    const exchanges = `/projects/${PROJECT}/revisions/${REVISION}/exchanges`;
    visit(exchanges);
    const estimator = (example("me_estimator") as components["schemas"]["UserSelf"]).permissions;
    const { unmount } = shell({ permissions: estimator });
    const crumbs = () => bar().getByRole("navigation", { name: "Fil d’Ariane" });
    expect(within(crumbs()).getByText("Planification").closest("a")).toBeNull();
    unmount();
    shell();
    expect(within(crumbs()).getByRole("link", { name: "Planification" })).toHaveAttribute(
      "href",
      `/projects/${PROJECT}/revisions/${REVISION}/planning`,
    );
  });

  it("says a project is open without naming it while its screen has not handed it on", () => {
    visit(`/projects/${PROJECT}/lifecycle`);
    shell();
    expect(screen.getByRole("button", { name: "Projet ouvert" })).toBeInTheDocument();
    expect(bar().getByRole("link", { name: "Projet ouvert" })).toHaveAttribute(
      "href",
      `/projects/${PROJECT}`,
    );
  });

  it("closes the sheet of the side bar once the address changes, as the browser goes back, which the sheet no longer hides", async () => {
    narrow();
    const view = shell();
    await userEvent.click(bar().getByRole("button", { name: "Déplier la barre latérale" }));
    await screen.findByRole("dialog", { name: "Barre latérale" });

    visit("/system");
    view.rerender(inShell());

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(screen.getByRole("banner")).not.toHaveAttribute("aria-hidden");
  });

  it("folds nothing with Ctrl+B when no side bar is rendered", async () => {
    shell({ account: undefined, preference: undefined, theme: undefined, permissions: undefined });
    await userEvent.keyboard("{Control>}b{/Control}");
    expect(document.cookie).not.toContain(SIDEBAR_COOKIE);
  });

  it("gives the focus of what the rail hides to the block, or to the button that folds the bar", async () => {
    visit("/portfolio/projects");
    shell();
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    act(() => {
      within(nav).getByRole("link", { name: "Portefeuille de projets" }).focus();
    });
    await userEvent.keyboard("{Control>}b{/Control}");
    expect(within(nav).getByRole("button", { name: "Portefeuille" })).toHaveFocus();

    await userEvent.keyboard("{Control>}b{/Control}");
    act(() => {
      screen.getByRole("link", { name: "Waterfall" }).focus();
    });
    await userEvent.keyboard("{Control>}b{/Control}");
    expect(bar().getByRole("button", { name: "Déplier la barre latérale" })).toHaveFocus();
  });

  it("says in the rail that a block is closed on its functions, and marks the block of the page shown", () => {
    visit("/portfolio/projects");
    shell({ sidebarOpen: false });
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const block = within(nav).getByRole("button", { name: "Portefeuille" });
    expect(block).toHaveAttribute("aria-expanded", "false");
    expect(block).toHaveAttribute("aria-current", "true");
    expect(within(nav).getByRole("button", { name: "Administration" })).not.toHaveAttribute(
      "aria-current",
    );
    expect(within(nav).queryByRole("link", { name: "Portefeuille de projets" })).toBeNull();
  });

  it("shows, in the rail, the function alone, marked current when the page is one of its leaves, and hides the list of its leaves", () => {
    visit(`/projects/${PROJECT}/revisions/${REVISION}/workload`, "basis=reference_budget");
    shell({ sidebarOpen: false });
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const estimate = within(nav).getByRole("link", { name: "Chiffrage et devis" });
    expect(estimate).toHaveAttribute("aria-current", "true");
    expect(document.querySelector("[data-slot=sidebar]")).toHaveAttribute(
      "data-state",
      "collapsed",
    );
    // Offered under the estimate and under the remaining to commit (US-4650): the first is the
    // estimate's.
    const leaves = within(nav).getAllByRole("link", { name: "Plan de charge" })[0]?.closest("ul");
    expect(leaves).toHaveAttribute("data-rail-hidden");
    expect(leaves?.parentElement).toBe(estimate.closest("li"));
  });

  it("shows no breadcrumb where the address leads nowhere, nor its separator alone", () => {
    visit("/admin/nobody");
    shell();
    expect(bar().queryByRole("navigation", { name: "Fil d’Ariane" })).toBeNull();
    const header = screen.getByRole("banner");
    expect(header.querySelector("[data-slot=separator]")).toBeNull();
    // The space the breadcrumb would take stays, before the tasks button.
    expect(
      bar().getByRole("button", { name: "Tâches et messages" }).previousElementSibling,
    ).toHaveClass("flex-1");
  });

  it("closes the sheet of the side bar on a link followed to the page shown, whose address does not change", async () => {
    narrow();
    visit("/");
    shell();
    await userEvent.click(bar().getByRole("button", { name: "Déplier la barre latérale" }));
    const sheet = await screen.findByRole("dialog", { name: "Barre latérale" });
    const keep = (event: Event) => {
      event.preventDefault();
    };
    document.addEventListener("click", keep, { capture: true });
    await userEvent.click(within(sheet).getByRole("link", { name: "Liste des projets" }));
    document.removeEventListener("click", keep, { capture: true });

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
  });

  it("names the group of the preferences in the menu of the account", async () => {
    shell();
    await userEvent.click(bar().getByRole("button", { name: "Compte de Camille Martin, CM" }));
    const group = screen.getByRole("group", { name: "Préférences" });
    expect(within(group).getByRole("menuitem", { name: /^Langue/ })).toBeInTheDocument();
    expect(within(group).getByRole("menuitem", { name: /^Mode d’affichage/ })).toBeInTheDocument();
  });

  it("follows the tasks of the user the layout streams, and reads them again, for an account, as the tab shows", async () => {
    const signedIn = serve();
    const { items } = example("tasks_running") as {
      items: components["schemas"]["BackgroundTaskRef"][];
    };
    // React retries what waited for the tasks within an `act` given the time of it.
    const view = await act(async () => {
      const rendered = shell({ running: Promise.resolve(items) });
      await Promise.resolve();
      return rendered;
    });
    expect(tasksRegion()).toHaveTextContent("Marquage d’une révision");
    // Nothing is asked as the shell mounts: the layout streamed the tasks.
    expect(signedIn.calls).toEqual([]);
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await waitFor(() => {
      expect(signedIn.calls.map((call) => call.route)).toEqual(["GET /tasks"]);
    });
    view.unmount();
    const signedOut = serve();
    shell({ account: undefined, permissions: undefined });
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await act(() => Promise.resolve());
    expect(signedOut.calls).toEqual([]);
  });

  it("has no search field in the bar of the page, which would do nothing [US-3850]", () => {
    shell();
    expect(bar().queryByRole("search")).toBeNull();
    expect(bar().queryByRole("searchbox")).toBeNull();
  });

  it("sets the side bar in a landmark named for it", () => {
    shell();
    const aside = screen.getByRole("complementary", { name: "Barre latérale" });
    expect(within(aside).getByRole("navigation", { name: "Fonctions" })).toBeInTheDocument();
  });
});

/**
 * A screen that makes a write, answered when the test says: whether it was applied, or its outcome;
 * `told`, given with the write, says whether what asked it tells its refusal still.
 */
function writing(told?: () => boolean): {
  Screen: () => ReactElement;
  answer: (answer: WriteAnswer) => void;
} {
  let answer: (answer: WriteAnswer) => void = () => undefined;
  const write = new Promise<WriteAnswer>((resolve) => {
    answer = resolve;
  });
  /** The screen, its write made once mounted. */
  function Screen() {
    const hold = useHeldWrites();
    const made = useRef(false);
    useEffect(() => {
      if (!made.current) {
        made.current = true;
        hold(write, told);
      }
    }, [hold]);
    return <main />;
  }
  return { Screen, answer };
}

/**
 * A screen whose writes the test makes when it says, each answered when it says; `told`, given
 * with a write, says whether what asked it tells its refusal still.
 */
function writer(): {
  Screen: () => ReactElement;
  make: (told?: () => boolean) => (answer: WriteAnswer) => void;
} {
  const hold: { current?: (write: Promise<WriteAnswer>, told?: () => boolean) => void } = {};
  /** The screen, which gives the test the way to make its writes. */
  function Screen() {
    const held = useHeldWrites();
    useEffect(() => {
      hold.current = held;
    }, [held]);
    return <main />;
  }
  const make = (told?: () => boolean) => {
    let answer: (answer: WriteAnswer) => void = () => undefined;
    const write = new Promise<WriteAnswer>((resolve) => {
      answer = resolve;
    });
    hold.current?.(write, told);
    return answer;
  };
  return { Screen, make };
}

/**
 * A screen whose command is answered when the test says, awaited as a modal dialog awaits it, its
 * refusal told on the screen once answered (`OutcomeNotice`).
 */
function commanding(): {
  Screen: () => ReactElement;
  answer: (outcome: Outcome<unknown>) => void;
} {
  let answer: (outcome: Outcome<unknown>) => void = () => undefined;
  const command = new Promise<Outcome<unknown>>((resolve) => {
    answer = resolve;
  });
  /** The screen, its command made once mounted. */
  function Screen() {
    const held = useHeldCommand();
    const [outcome, setOutcome] = useState<Outcome<unknown>>();
    const made = useRef(false);
    useEffect(() => {
      if (!made.current) {
        made.current = true;
        void held(command).then(setOutcome);
      }
    }, [held]);
    return (
      <main>
        {outcome === undefined ? null : (
          <OutcomeNotice
            outcome={outcome}
            onClear={() => {
              setOutcome(undefined);
            }}
          />
        )}
      </main>
    );
  }
  return { Screen, answer };
}

/**
 * « Précédent » or « Suivant » of the browser, towards `path`: the address changes, the screen
 * stays.
 */
function traverse(path: string): void {
  window.history.replaceState(null, "", path);
  act(() => {
    window.dispatchEvent(new PopStateEvent("popstate"));
  });
}

describe("the writes refused once their screen is gone (#863)", () => {
  beforeEach(dismissLeftRefusals);

  it("are told in the bar of the shell, which outlives the screen, until dismissed", async () => {
    const { Screen, answer } = writing();
    const view = shell({}, <Screen />);
    // The screen left — « Précédent », the router — while its write is under way.
    visit("/system");
    view.rerender(inShell({}, <main />));
    expect(bar().queryByRole("alert")).toBeNull();

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const alert = bar().getByRole("alert");
    expect(alert).toHaveTextContent(
      "Une modification qui n’est plus affichée a été refusée : elle n’est pas enregistrée.",
    );
    await expectAccessible(view.container);
    await userEvent.click(within(alert).getByRole("button", { name: "Fermer l’avis" }));
    expect(bar().queryByRole("alert")).toBeNull();
  });

  it("are signalled to a user who changed screens meanwhile, each noted in the history of the messages in the sentence of its refusal, with the object it names and the screen the write was made on [WF-IHM-0080-A]", async () => {
    // Son aboutissement comme son échec sont signalés même si l'utilisateur a changé d'écran
    // entre-temps : the screen is left before the write answers, and the refusal arrives on
    // another.
    forgetMessages();
    const made = `/projects/${PROJECT}/settings`;
    window.history.replaceState(null, "", made);
    const { Screen, answer } = writing();
    const view = shell({}, <Screen />);
    window.history.replaceState(null, "", "/system");
    visit("/system");
    view.rerender(inShell({}, <main />));
    expect(readMessages().messages).toEqual([]);

    await act(async () => {
      answer({
        kind: "refused",
        problem: {
          code: "ALREADY_EXISTS",
          status: 409,
          params: { conflicting_object_id: REVISION, conflicting_object_label: "Lot A" },
        },
        conflictingObjectId: REVISION,
      });
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().getByRole("alert")).toBeInTheDocument();
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Cet élément existe déjà.",
        object: "Lot A",
        screen: { href: made, project: undefined },
      }),
    ]);
    // Rendered again, the bar notes nothing more.
    view.rerender(inShell({}, <main />));
    expect(readMessages().messages).toHaveLength(1);
    window.history.replaceState(null, "", "/");
  });

  it("note a write refused without an outcome in the sentence of the bar, for one write, with the screen it was made on", async () => {
    forgetMessages();
    const made = `/projects/${PROJECT}/settings`;
    window.history.replaceState(null, "", made);
    const { Screen, answer } = writing();
    const view = shell({}, <Screen />);
    window.history.replaceState(null, "", "/system");
    visit("/system");
    view.rerender(inShell({}, <main />));

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().getByRole("alert")).toBeInTheDocument();
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence:
          "Une modification qui n’est plus affichée a été refusée : elle n’est pas enregistrée.",
        object: undefined,
        screen: { href: made, project: undefined },
      }),
    ]);
    view.rerender(inShell({}, <main />));
    expect(readMessages().messages).toHaveLength(1);
    window.history.replaceState(null, "", "/");
  });

  it("are signalled when « Précédent » left their screen for another path, though the screen is shown until the write answers, whatever it says it tells [WF-IHM-0080-A]", async () => {
    // Son aboutissement comme son échec sont signalés même si l'utilisateur a changé d'écran
    // entre-temps : the router of Next 16.4 shows the entry traversed to only once the action under
    // way has answered, and the screen that would tell the refusal goes with it.
    window.history.replaceState(null, "", "/account");
    const { Screen, answer } = writing(() => true);
    shell({}, <Screen />);
    traverse("/");

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().getByRole("alert")).toHaveTextContent(
      "Une modification qui n’est plus affichée a été refusée : elle n’est pas enregistrée.",
    );
  });

  it("are signalled when made on a screen « Précédent » left already, refused once it is gone, whatever it says it tells [WF-IHM-0080-A]", async () => {
    // Son aboutissement comme son échec sont signalés même si l'utilisateur a changé d'écran
    // entre-temps : a write made on the screen left, before the router shows the entry traversed
    // to.
    window.history.replaceState(null, "", "/account");
    const { Screen, make } = writer();
    const view = shell({}, <Screen />);
    traverse("/");
    const answer = make(() => true);
    visit("/");
    view.rerender(inShell({}, <main />));

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().getAllByRole("alert")).toHaveLength(1);
  });

  it("say nothing of a write whose screen « Suivant » brought back before the refusal, which tells it", async () => {
    window.history.replaceState(null, "", "/account");
    const { Screen, answer } = writing(() => true);
    shell({}, <Screen />);
    traverse("/");
    traverse("/account");

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().queryByRole("alert")).toBeNull();
    window.history.replaceState(null, "", "/");
  });

  it("leave a refusal the bar told while « Précédent » left the screen, which « Suivant » brought back before it went: the screen tells it, the bar takes it back, the history keeps a single entry (#1476)", async () => {
    // The router of Next 16.4 shows the entry traversed to once the action under way has answered,
    // and reads it first: « Suivant » pressed meanwhile brings the screen back, never unmounted.
    forgetMessages();
    window.history.replaceState(null, "", "/account");
    const { Screen, answer } = commanding();
    shell({}, <Screen />);
    traverse("/");

    await act(async () => {
      answer({
        kind: "refused",
        problem: { code: "ALREADY_EXISTS", status: 409 },
        conflictingObjectId: null,
      });
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().getByRole("alert")).toHaveTextContent(
      "Une modification qui n’est plus affichée a été refusée : elle n’est pas enregistrée.",
    );
    traverse("/account");

    expect(bar().queryByRole("alert")).toBeNull();
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Cet élément existe déjà.");
    expect(readMessages().messages).toHaveLength(1);
    window.history.replaceState(null, "", "/");
  });

  it("say nothing of a write that « Précédent » keeps on its screen, read with other parameters, which tells it", async () => {
    window.history.replaceState(null, "", "/account?tab=1");
    const { Screen, answer } = writing(() => true);
    shell({}, <Screen />);
    traverse("/account");

    await act(async () => {
      answer(false);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().queryByRole("alert")).toBeNull();
    window.history.replaceState(null, "", "/");
  });

  it("say nothing of a write applied once its screen was gone", async () => {
    const { Screen, answer } = writing();
    const view = shell({}, <Screen />);
    view.rerender(inShell({}, <main />));
    await act(async () => {
      answer(true);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(bar().queryByRole("alert")).toBeNull();
  });
});

describe("the catalogue the shell hands to the client components [US-3850]", () => {
  /** The namespaces of the catalogue a client component sees under the shell. */
  function seen(): string[] {
    let namespaces: string[] = [];
    function Reader() {
      namespaces = Object.keys(useMessages());
      return null;
    }
    shell({}, <Reader />);
    return namespaces;
  }

  it("holds the namespaces the client components read, and none a server component alone reads", () => {
    const serverOnly = Object.keys(CATALOGUES.fr).find(
      (namespace) => !(CLIENT_NAMESPACES as readonly string[]).includes(namespace),
    );
    expect(serverOnly).toBeDefined();
    const namespaces = seen();
    expect(namespaces).toContain("grid");
    expect(namespaces).not.toContain(serverOnly);
    expect(namespaces).toEqual([...CLIENT_NAMESPACES]);
  });

  it("cuts a catalogue to the listed namespaces, their texts untouched", () => {
    const cut = clientCatalogue(CATALOGUES.fr);
    expect(Object.keys(cut)).toEqual([...CLIENT_NAMESPACES]);
    expect(cut.grid).toBe(CATALOGUES.fr.grid);
  });
});
