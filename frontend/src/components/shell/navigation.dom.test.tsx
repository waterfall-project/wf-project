// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { SidebarProvider } from "@/components/ui/sidebar";
import { CATALOGUES, type Catalogue } from "@/i18n/catalogues";
import { LAST_CONTEXT_COOKIE } from "@/navigation/context";
import { FUNCTION_GROUPS, type NavigationFunction } from "@/navigation/functions";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { Navigation } from "./navigation";
import { ShowProject, ShownProjectProvider } from "./shown-project";

// The address the browser shows, as the router of Next gives it to a client component.
const address = vi.hoisted(() => ({ pathname: "/", search: new URLSearchParams() }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => address.pathname,
  useSearchParams: () => address.search,
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const IN_PROJECT = `/projects/${PROJECT}/revisions/${REVISION}`;
const CONTEXT = `?subproject_id=${SUBPROJECT}&as_of=2026-05-31`;

/** The functions of the platform scope, which the navigation lists: those of the settings, five. */
const PLATFORM_FUNCTIONS = 18;
const SETTINGS_FUNCTIONS = 5;

type Project = components["schemas"]["Project"];

/** The permissions of a session of the contract. */
function permissions(name: string) {
  return (example(name) as components["schemas"]["UserSelf"]).permissions;
}

/** Show an address, as a navigation of the browser would. */
function visit(pathname: string, search = "") {
  address.pathname = pathname;
  address.search = new URLSearchParams(search);
}

/** Render the navigation, in French, for a session and the cookie of the request. */
function navigation(
  session: string | components["schemas"]["PermissionCode"][] = "me",
  remembered?: string,
  project?: Pick<Project, "state" | "reference_revision_id">,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <ShownProjectProvider>
        {project === undefined ? null : (
          <ShowProject project={{ project_id: PROJECT, label: "Projet", code: null, ...project }} />
        )}
        <SidebarProvider>
          <Navigation
            permissions={typeof session === "string" ? permissions(session) : session}
            remembered={remembered}
          />
        </SidebarProvider>
      </ShownProjectProvider>
    </NextIntlClientProvider>
  );
}

/** Open every block of the FBS the navigation shows closed, and give back their names. */
async function openBlocks(): Promise<string[]> {
  const nav = screen.getByRole("navigation", { name: "Fonctions" });
  const closed = within(nav)
    .queryAllByRole("button")
    .filter((button) => button.getAttribute("aria-expanded") === "false");
  for (const block of closed) {
    await userEvent.click(block);
  }
  return closed.map((block) => block.textContent);
}

/** The French name of a function of the table, read in the catalogue from its label. */
function nameOf(fn: NavigationFunction): string {
  const prefix = "functions.";
  if (!fn.label.startsWith(prefix)) {
    throw new Error(
      `the label of the function ${fn.code} is not in the functions of the catalogue`,
    );
  }
  const key = fn.label.slice(prefix.length) as keyof Catalogue["functions"];
  return CATALOGUES.fr.functions[key];
}

/** The link of the navigation named so, within the item of the function it is listed under. */
function linkUnder(parent: string, name: string): HTMLElement {
  const item = screen.getByRole("link", { name: parent }).closest("li");
  return within(item as HTMLElement).getByRole("link", { name });
}

/** The address a link of the navigation leads to, found by its name. */
function href(name: string): string | null {
  return screen.getByRole("link", { name }).getAttribute("href");
}

beforeEach(() => {
  visit("/");
  document.cookie = `${LAST_CONTEXT_COOKIE}=; path=/; max-age=0`;
});

describe("the navigation", () => {
  it("leads a user who opened no project to the portfolio, the reference, the administration and the status screen [WF-IHM-0010-A]", async () => {
    const { container } = render(navigation());

    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    expect(await openBlocks()).toEqual([
      "Administration",
      "Portefeuille",
      "Paramètres applicatifs",
    ]);
    expect(href("Portefeuille de projets")).toBe("/portfolio/projects");
    expect(href("Paramètres de coûts")).toBe("/reference/costs");
    expect(href("Gestion des utilisateurs")).toBe("/admin/users");
    expect(href("Surveillance de l’état du système")).toBe("/system");
    // No project is open: its functions wait for one, and there is none to go back to.
    expect(within(nav).queryByRole("link", { name: "Planification" })).toBeNull();
    expect(within(nav).queryByRole("link", { name: "Retour au projet" })).toBeNull();
    expect(href("Liste des projets")).toBe("/");
    await expectAccessible(container);
  });

  it("still leads to the status screen, alone, when the session cannot be read", async () => {
    const { container } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <SidebarProvider>
          <Navigation permissions="unreadable" remembered={undefined} />
        </SidebarProvider>
      </NextIntlClientProvider>,
    );
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    // Its block is open from the start: there is nothing else to look for.
    expect(await openBlocks()).toEqual([]);
    expect(
      within(nav)
        .getAllByRole("link")
        .map((link) => link.getAttribute("href")),
    ).toEqual(["/system"]);
    expect(href("Surveillance de l’état du système")).toBe("/system");
    await expectAccessible(container);
  });

  it("groups the functions by where they live, the blocks of the FBS closed on theirs, and offers each function the session may read", async () => {
    render(navigation());
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const headings = within(nav)
      .getAllByRole("heading", { level: 2 })
      .map((h) => h.textContent);
    // No project is open: the functions of a revision wait for one, and so does their group.
    expect(headings).toEqual(["Plateforme", "Projet"]);
    // No page of a block is shown: each is closed, and the list of projects alone is a link.
    expect(
      within(nav)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["Liste des projets"]);
    await openBlocks();
    expect(within(nav).getAllByRole("link")).toHaveLength(6 + 7 + SETTINGS_FUNCTIONS + 1);
    for (const block of ["Administration", "Portefeuille", "Paramètres applicatifs"]) {
      expect(within(nav).getByRole("button", { name: block })).toHaveAttribute(
        "aria-expanded",
        "true",
      );
    }
  });

  it("opens the block of the page shown, and closes it at the user's wish", async () => {
    visit("/reference/risks");
    render(navigation());
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const block = within(nav).getByRole("button", { name: "Paramètres applicatifs" });
    expect(block).toHaveAttribute("aria-expanded", "true");
    expect(within(nav).getByRole("link", { name: "Paramètres de risques" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(nav).getByRole("button", { name: "Portefeuille" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    await userEvent.click(block);
    expect(block).toHaveAttribute("aria-expanded", "false");
    expect(within(nav).queryByRole("link", { name: "Paramètres de risques" })).toBeNull();
  });

  it("gives every entry an icon, hidden from a screen reader beside the name it keeps", async () => {
    visit(`${IN_PROJECT}/remaining`);
    render(navigation());
    await openBlocks();
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const headings = within(nav)
      .getAllByRole("heading", { level: 2 })
      .map((h) => h.textContent);
    expect(headings).toEqual(["Plateforme", "Projet", "Révision en cours"]);
    const links = within(nav).getAllByRole("link");
    expect(links).toHaveLength(PLATFORM_FUNCTIONS + 1 + 3 + 6 + 6 + 2);
    for (const link of [...links, ...within(nav).getAllByRole("button")]) {
      expect(link.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
      expect(link.textContent).not.toBe("");
    }
  });

  it("shows the logo in its variant for a dark ground, the bar being midnight blue in both modes", () => {
    // US-2070: la barre latérale porte toujours le logo pour fond sombre — no source for the
    // browser to pick by the mode of the workstation, and no mode handed to the bar.
    render(navigation());
    const logo = screen.getByRole("img", { name: "Waterfall" });
    expect(logo).toHaveAttribute("src", "/waterfall_logo-dark.svg");
    expect(logo.closest("picture")?.querySelector("source")).toBeNull();
    expect(screen.getByRole("link", { name: "Waterfall" })).toHaveAttribute("href", "/");
  });

  it("offers no function whose read permission the session lacks", async () => {
    render(navigation("me_without_administration"));
    expect(await openBlocks()).toEqual(["Portefeuille", "Paramètres applicatifs"]);
    expect(screen.queryByRole("link", { name: "Surveillance de l’état du système" })).toBeNull();
    expect(screen.getByRole("link", { name: "Portefeuille de projets" })).toBeInTheDocument();
  });

  it("hides the entry « Installation » from a session that reads another function of the administration but not the installation", async () => {
    render(navigation("me_auditor"));
    await openBlocks();
    expect(screen.getByRole("link", { name: "Journal d’audit" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Installation" })).toBeNull();
  });

  it("carries the revision, the sub-project and the calculation date from one function of a project to the others", async () => {
    visit(`${IN_PROJECT}/remaining`, `${CONTEXT}&sort_by=label`);
    const { container } = render(navigation());
    await openBlocks();

    expect(href("Gestion des risques")).toBe(`${IN_PROJECT}/risks${CONTEXT}`);
    expect(href("Indicateurs projets")).toBe(`${IN_PROJECT}/indicators${CONTEXT}`);
    const current = screen.getByRole("link", { name: "Estimation du reste à engager" });
    expect(current).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Planification" })).not.toHaveAttribute("aria-current");
    // A function outside the project leaves the context behind.
    expect(href("Portefeuille de projets")).toBe("/portfolio/projects");
    await expectAccessible(container);
  });

  it("shows each leaf with a screen of its own in a list within the item of its function, indented, in the context of the page", async () => {
    visit(`${IN_PROJECT}/remaining`, CONTEXT);
    const { container } = render(navigation());
    await openBlocks();
    const nav = screen.getByRole("navigation", { name: "Fonctions" });
    const lists = [
      ["Planification", ["Chronologies", "Imports et exports", "Arborescence de tâches"]],
      ["Chiffrage et devis", ["Plan de charge", "Projection de dépenses"]],
      [
        "Estimation du reste à engager",
        ["Kanban — démarrage des tâches", "Plan de charge", "Projection de dépenses"],
      ],
    ] as const;
    for (const [parent, leaves] of lists) {
      const item = within(nav).getByRole("link", { name: parent }).closest("li");
      const list = within(item as HTMLElement).getByRole("list");
      expect(
        within(list)
          .getAllByRole("link")
          .map((link) => link.textContent),
      ).toEqual(leaves);
    }
    // The tab order: a function, then its leaves, then the next function — written out, not
    // read from the table that draws the bar, which a permutation would follow.
    const order = [
      "Planification",
      "Chronologies",
      "Imports et exports",
      "Arborescence de tâches",
      "Chiffrage et devis",
      "Plan de charge",
      "Projection de dépenses",
      "Estimation du reste à engager",
      "Kanban — démarrage des tâches",
      "Plan de charge",
      "Projection de dépenses",
    ];
    const names = within(nav)
      .getAllByRole("link")
      .map((link) => link.textContent);
    // The revision is the last group of the bar: its first functions and their leaves open it.
    const revision = names.indexOf("Planification");
    expect(names.slice(revision, revision + order.length)).toEqual(order);
    const asked = (name: string, parent: string) => linkUnder(parent, name).getAttribute("href");
    expect(asked("Plan de charge", "Chiffrage et devis")).toBe(`${IN_PROJECT}/workload${CONTEXT}`);
    expect(asked("Projection de dépenses", "Chiffrage et devis")).toBe(
      `${IN_PROJECT}/spending${CONTEXT}`,
    );
    // Under the remaining to commit, on its basis, the address carrying it [US-4650].
    expect(asked("Plan de charge", "Estimation du reste à engager")).toBe(
      `${IN_PROJECT}/workload${CONTEXT}&basis=current_remaining`,
    );
    expect(asked("Projection de dépenses", "Estimation du reste à engager")).toBe(
      `${IN_PROJECT}/spending${CONTEXT}&basis=current_remaining`,
    );
    expect(href("Chronologies")).toBe(`${IN_PROJECT}/timelines${CONTEXT}`);
    expect(href("Imports et exports")).toBe(`${IN_PROJECT}/exchanges${CONTEXT}`);
    expect(href("Arborescence de tâches")).toBe(`${IN_PROJECT}/task-tree${CONTEXT}`);
    expect(href("Kanban — démarrage des tâches")).toBe(`${IN_PROJECT}/kanban${CONTEXT}`);
    expect(
      screen
        .getByRole("link", { name: "Kanban — démarrage des tâches" })
        .closest("[data-rail-hidden]"),
    ).toBeTruthy();
    await expectAccessible(container);
  });

  it("reaches every leaf of the table from the navigation, by its name and in the context", async () => {
    visit(`${IN_PROJECT}/risks`, CONTEXT);
    render(navigation());
    await openBlocks();
    const leaves = FUNCTION_GROUPS.flatMap((group) => group.functions).flatMap(
      (fn) => fn.leaves ?? [],
    );
    expect(leaves.length).toBeGreaterThan(0);
    for (const fn of FUNCTION_GROUPS.flatMap((group) => group.functions)) {
      for (const leaf of fn.leaves ?? []) {
        const route = leaf.route.replace("[projectId]", PROJECT).replace("[revisionId]", REVISION);
        expect(linkUnder(nameOf(fn), nameOf(leaf)).getAttribute("href"), leaf.code).toBe(
          leaf.scope === "platform" ? route : `${route}${CONTEXT}`,
        );
      }
    }
  });

  it("marks current the leaf the page shows, and its function as the path that leads to it", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=reference_budget`);
    render(navigation());
    await openBlocks();
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).toHaveAttribute(
      "aria-current",
      "page",
    );
    // The same screen on another basis is the other entry's: not this one [US-4650].
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).not.toHaveAttribute(
      "aria-current",
    );
    const estimate = screen.getByRole("link", { name: "Chiffrage et devis" });
    expect(estimate).toHaveAttribute("aria-current", "true");
    expect(estimate).toHaveAttribute("href", `${IN_PROJECT}/estimate${CONTEXT}`);
    expect(screen.getByRole("link", { name: "Planification" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: "Kanban — démarrage des tâches" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("marks the function itself, and none of its leaves, when the page is its own", async () => {
    visit(`${IN_PROJECT}/estimate`, CONTEXT);
    render(navigation());
    await openBlocks();
    expect(screen.getByRole("link", { name: "Chiffrage et devis" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).not.toHaveAttribute("aria-current");
  });

  it("marks current, under the remaining to commit, the workload and the spending projection opened on its basis, and the remaining as the path [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=current_remaining`);
    render(navigation());
    await openBlocks();
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: "Estimation du reste à engager" })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(screen.getByRole("link", { name: "Chiffrage et devis" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("marks current, under the estimate, the spending projection opened on the reference budget, and the estimate as the path [US-4650]", async () => {
    visit(`${IN_PROJECT}/spending`, `${CONTEXT.slice(1)}&basis=reference_budget`);
    render(navigation());
    await openBlocks();
    expect(linkUnder("Chiffrage et devis", "Projection de dépenses")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(
      linkUnder("Estimation du reste à engager", "Projection de dépenses"),
    ).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: "Chiffrage et devis" })).toHaveAttribute(
      "aria-current",
      "true",
    );
  });

  it("opens the workload and the spending projection under the estimate on the basis the estimate gives, the reference budget of a project under way with a reference revision, and marks current the entry whose basis is the screen's [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=reference_budget`);
    render(navigation("me", undefined, { state: "in_progress", reference_revision_id: REVISION }));
    await openBlocks();
    const under = linkUnder("Chiffrage et devis", "Plan de charge");
    expect(under).toHaveAttribute(
      "href",
      `${IN_PROJECT}/workload${CONTEXT}&basis=reference_budget`,
    );
    expect(under).toHaveAttribute("aria-current", "page");
    expect(linkUnder("Chiffrage et devis", "Projection de dépenses")).toHaveAttribute(
      "href",
      `${IN_PROJECT}/spending${CONTEXT}&basis=reference_budget`,
    );
    const remaining = linkUnder("Estimation du reste à engager", "Plan de charge");
    expect(remaining).toHaveAttribute(
      "href",
      `${IN_PROJECT}/workload${CONTEXT}&basis=current_remaining`,
    );
    expect(remaining).not.toHaveAttribute("aria-current");
  });

  it("opens the workload under the estimate on the remaining for a project in pricing, where the two entries lead to the same address and the one under the remaining is the one current [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=current_remaining`);
    render(navigation("me", undefined, { state: "pricing", reference_revision_id: null }));
    await openBlocks();
    const under = linkUnder("Chiffrage et devis", "Plan de charge");
    expect(under).toHaveAttribute(
      "href",
      `${IN_PROJECT}/workload${CONTEXT}&basis=current_remaining`,
    );
    expect(under).not.toHaveAttribute("aria-current");
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("keeps the address without a basis under the estimate until the screen has handed its project on [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=reference_budget`);
    render(navigation());
    await openBlocks();
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).toHaveAttribute(
      "href",
      `${IN_PROJECT}/workload${CONTEXT}`,
    );
  });

  it("marks current, on a project under way, the entry under the estimate for the workload opened on the marked remaining, which is not the basis of the remaining's entry [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=marked_remaining`);
    render(navigation("me", undefined, { state: "in_progress", reference_revision_id: REVISION }));
    await openBlocks();
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("reads an unknown basis of the address as the screen does, the remaining, and marks the remaining's entry current [US-4650]", async () => {
    visit(`${IN_PROJECT}/workload`, `${CONTEXT.slice(1)}&basis=xyz`);
    render(navigation());
    await openBlocks();
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).not.toHaveAttribute("aria-current");
  });

  it("offers the settings of the actual costs among the settings, and the correspondence no more under the cost settings [US-4650]", async () => {
    visit("/reference/costs/actual-cost-mapping");
    render(navigation());
    await openBlocks();
    const settings = screen.getByRole("link", { name: "Paramètres de coûts réels" });
    expect(settings).toHaveAttribute("href", "/reference/costs/actual-cost-mapping");
    expect(settings).toHaveAttribute("aria-current", "page");
    const costs = screen.getByRole("link", { name: "Paramètres de coûts" });
    expect(costs).not.toHaveAttribute("aria-current");
    expect(within(costs.closest("li") as HTMLElement).queryAllByRole("link")).toHaveLength(1);
  });

  it("offers the two entries under the remaining to commit to who reads both the remaining and the estimate, and only so [US-4650]", async () => {
    visit(`${IN_PROJECT}/remaining`, CONTEXT);
    const { unmount } = render(navigation(["remaining.read"]));
    await openBlocks();
    expect(screen.queryByRole("link", { name: "Plan de charge" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Projection de dépenses" })).toBeNull();
    unmount();
    render(navigation(["remaining.read", "estimate.read"]));
    await openBlocks();
    expect(linkUnder("Estimation du reste à engager", "Plan de charge")).toBeInTheDocument();
    expect(linkUnder("Chiffrage et devis", "Plan de charge")).toBeInTheDocument();
  });

  it("guards a leaf as its function: without its permission it is gone with it, and without a revision it waits for one", () => {
    visit(`/projects/${PROJECT}`);
    render(navigation());
    // A project without a revision offers the functions of the project itself, no leaf of a
    // revision.
    expect(screen.queryByRole("link", { name: "Plan de charge" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Kanban — démarrage des tâches" })).toBeNull();
  });

  it("guards a leaf as its function: with the permission of its function, and with it alone", async () => {
    visit(`${IN_PROJECT}/remaining`, CONTEXT);
    const { unmount } = render(navigation(permissions("me").filter((c) => c !== "estimate.read")));
    await openBlocks();
    expect(screen.queryByRole("link", { name: "Chiffrage et devis" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Plan de charge" })).toBeNull();
    expect(screen.getByRole("link", { name: "Chronologies" })).toBeInTheDocument();
    unmount();
    render(navigation(["estimate.read"]));
    await openBlocks();
    expect(screen.getByRole("link", { name: "Plan de charge" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Chronologies" })).toBeNull();
  });

  it("leads back from a function outside any project to the same project context [WF-IHM-0010-A]", () => {
    visit(`${IN_PROJECT}/remaining`, CONTEXT);
    const view = render(navigation());
    expect(screen.queryByRole("link", { name: "Retour au projet" })).toBeNull();

    visit("/portfolio/projects");
    view.rerender(navigation());

    expect(href("Retour au projet")).toBe(`${IN_PROJECT}/remaining${CONTEXT}`);
    expect(screen.getByRole("link", { name: "Portefeuille de projets" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.queryByRole("link", { name: "Planification" })).toBeNull();
  });

  it("keeps the last project context in a cookie, for the next visit", () => {
    visit(`${IN_PROJECT}/risks`, CONTEXT);
    render(navigation());
    expect(document.cookie).toBe(
      `${LAST_CONTEXT_COOKIE}=${encodeURIComponent(`${IN_PROJECT}/risks${CONTEXT}`)}`,
    );
  });

  it("leads back to the project context the cookie of the request kept [WF-IHM-0010-A]", () => {
    visit("/system");
    render(navigation("me", `${IN_PROJECT}/risks${CONTEXT}`));
    expect(href("Retour au projet")).toBe(`${IN_PROJECT}/risks${CONTEXT}`);
    expect(screen.getByRole("link", { name: "Liste des projets" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("offers the functions of the project itself to a project without a revision", async () => {
    visit(`/projects/${PROJECT}`);
    const { container } = render(navigation());
    expect(href("Gestion des révisions")).toBe(`/projects/${PROJECT}/revisions`);
    expect(href("Paramètres de projets")).toBe(`/projects/${PROJECT}/settings`);
    expect(href("Cycle de vie du projet")).toBe(`/projects/${PROJECT}/lifecycle`);
    // The functions of a revision wait for one.
    expect(screen.queryByRole("link", { name: "Planification" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Retour au projet" })).toBeNull();
    await expectAccessible(container);
  });

  it("keeps the revision on a function of the project itself, for the next function of a revision", () => {
    visit(`/projects/${PROJECT}/lifecycle`, `?revision_id=${REVISION}&as_of=2026-05-31`);
    render(navigation());
    expect(screen.getByRole("link", { name: "Cycle de vie du projet" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(href("Planification")).toBe(`${IN_PROJECT}/planning?as_of=2026-05-31`);
    expect(href("Gestion des révisions")).toBe(
      `/projects/${PROJECT}/revisions?revision_id=${REVISION}&as_of=2026-05-31`,
    );
    expect(document.cookie).toContain(
      encodeURIComponent(`/projects/${PROJECT}/lifecycle?revision_id=${REVISION}&as_of=2026-05-31`),
    );
  });

  it("marks the list of projects, the home, as the page shown [US-3790]", () => {
    visit("/");
    render(navigation());
    expect(screen.getByRole("link", { name: "Liste des projets" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });
});
