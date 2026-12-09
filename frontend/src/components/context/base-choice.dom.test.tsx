// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, startTransition } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DifferencesButton } from "@/components/grid/difference-filter-toggle";
import { InFoldSlot } from "@/components/grid/fold-slot";
import { withFoldToggle } from "@/components/grid/folded-runs";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { BASE_PARAMETER, readContext } from "@/navigation/context";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { ContextBanner } from "./context-banner";
import type { Project, ProjectReading } from "./reading";
import type { Revision } from "./read-only";
import { baseOptions, type ListedRevision, listedRevision } from "./revision";

// The server of Next, as far as the choice needs it: the address it reads and the navigations it
// asks.
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => ESTIMATE,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
// The revisions of the witness (`revisions`): the current one, a copy of the reference, the
// reference, and the offer v1.0, the most recent first.
const CURRENT = "01926f3a-7c00-7000-8000-000000000102";
const REFERENCE = "01926f3a-7c00-7000-8000-000000000101";
const OFFER = "01926f3a-7c00-7000-8000-000000000100";
const IN_PROJECT = `/projects/${PROJECT}/revisions`;
const ESTIMATE = `${IN_PROJECT}/${CURRENT}/estimate`;
// The French catalogue sets a no-break space inside quotes.
const NB = "\u00a0";

/** The revisions of the witness, as the reading of the context gives them. */
const REVISIONS = (example("revisions") as { items: Revision[] }).items.map(listedRevision);

/**
 * The banner of the estimate of the current revision of the witness, in French, at the address
 * given, under the address the screen shares, the bases offered as the grid gives them.
 */
function banner(
  search = "",
  listed: readonly ListedRevision[] | "unread" = REVISIONS,
  grid?: ReactNode,
) {
  const revisions = listed === "unread" ? undefined : listed;
  page.search = search;
  const context = readContext(ESTIMATE, new URLSearchParams(search));
  if (context === undefined) {
    throw new Error(`No context at ${ESTIMATE}`);
  }
  const revision = example("revision") as Revision;
  const reading: ProjectReading = {
    pathname: ESTIMATE,
    context,
    project: example("project") as Project,
    revision,
    revisions,
    edits: new Set(),
    readOnly: false,
    filters: [],
  };
  const base = { chosen: context.base, offered: baseOptions(revisions ?? [], revision) };
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ContextBanner reading={reading} base={base} />
        {grid}
      </PendingAddress>
    </NextIntlClientProvider>,
  );
}

/** The region of the banner. */
function region() {
  return screen.getByRole("region", { name: "Contexte de lecture" });
}

/** The facts the banner names, as a screen reader reads them. */
function facts(): (string | null)[] {
  return within(region())
    .getAllByRole("definition")
    .map((fact) => fact.textContent);
}

/** A button of the banner, by its name. */
function button(name: string) {
  return within(region()).getByRole("button", { name });
}

const CHOOSE = "Comparer à…";
const CHANGE_REFERENCE = `Comparée à «${NB}Référence${NB}», changer de base`;

beforeEach(() => {
  router.push.mockClear();
});

describe("the base the banner offers", () => {
  it("is chosen among the marked revisions from the estimate of the revision under way, without leaving the screen, which names it and lifts it without opening any panel [WF-IHM-0020-A]", async () => {
    // Depuis la grille de devis de la révision en cours, l'utilisateur choisit une révision marquée
    // pour base sans quitter l'écran ; l'écran la nomme, et la comparaison se lève sans ouvrir
    // aucun panneau.
    const unchosen = banner();
    await userEvent.click(button(CHOOSE));
    const menu = screen.getByRole("menu");
    // The revision read is a copy of the reference, offered first; the revision under way never.
    expect(
      within(menu)
        .getAllByRole("menuitemradio")
        .map((item) => item.textContent),
    ).toEqual(["Référence (référence)", "Offre v1.0"]);
    expect(within(menu).queryByRole("menuitemradio", { checked: true })).toBeNull();
    await userEvent.click(within(menu).getByRole("menuitemradio", { name: "Offre v1.0" }));
    expect(router.push).toHaveBeenLastCalledWith(`${ESTIMATE}?${BASE_PARAMETER}=${OFFER}`, {
      scroll: false,
    });

    // The address read anew names the base: the banner names it, and lifts it by a link of its own.
    unchosen.unmount();
    const { container } = banner(`${BASE_PARAMETER}=${OFFER}`);
    expect(facts()).toContain(`Comparée à «${NB}Offre v1.0${NB}»`);
    const lift = within(region()).getByRole("link", {
      name: `Lever la comparaison avec «${NB}Offre v1.0${NB}»`,
    });
    expect(lift).toHaveAttribute("href", ESTIMATE);
    await expectAccessible(container);
    await userEvent.click(lift);
    expect(router.push).toHaveBeenLastCalledWith(ESTIMATE, { scroll: false });
  });

  it("is said to a screen reader, its menu accessible once open [WF-IHM-0020-A]", async () => {
    // Les deux choix se font au clavier comme au pointeur, et la révision lue comme la base se
    // disent à un lecteur d'écran (US-2330).
    const { baseElement } = banner(`${BASE_PARAMETER}=${REFERENCE}`);
    // The base is a fact of the banner, named to a screen reader by its term.
    expect(within(region()).getByText("Base de comparaison").closest("dt")).not.toBeNull();
    expect(button(CHANGE_REFERENCE)).toHaveAttribute("aria-haspopup", "menu");
    await userEvent.click(button(CHANGE_REFERENCE));
    expect(screen.getByRole("menuitemradio", { checked: true })).toHaveTextContent(
      "Référence (référence)",
    );
    await expectAccessible(baseElement);
  });

  it("is chosen at the keyboard: the button opens the menu, the arrows go from one base to the next, Enter chooses [WF-IHM-0020-A]", async () => {
    banner("search=Revue");
    button(CHOOSE).focus();
    await userEvent.keyboard("{Enter}");
    const menu = screen.getByRole("menu");
    await userEvent.keyboard("{ArrowDown}");
    const offer = within(menu).getByRole("menuitemradio", { name: "Offre v1.0" });
    expect(offer).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      `${ESTIMATE}?search=Revue&${BASE_PARAMETER}=${OFFER}`,
      { scroll: false },
    );
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("shows the base chosen checked while the server reads it", async () => {
    let arrive: () => void = () => undefined;
    const navigation = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    // A navigation of Next stays pending until the server has answered for the new address.
    router.push.mockImplementationOnce(() => {
      startTransition(() => navigation);
    });
    banner(`${BASE_PARAMETER}=${REFERENCE}`);
    await userEvent.click(button(CHANGE_REFERENCE));
    await userEvent.click(screen.getByRole("menuitemradio", { name: "Offre v1.0" }));
    await userEvent.click(button(CHANGE_REFERENCE));
    expect(screen.getByRole("menuitemradio", { checked: true })).toHaveTextContent("Offre v1.0");
    await act(async () => {
      arrive();
      await navigation;
    });
  });

  it("names a base the project does not list as unnamed, and still lifts it", () => {
    banner(`${BASE_PARAMETER}=${OFFER}`, "unread");
    expect(facts()).toContain(`Comparée à «${NB}sans nom${NB}»`);
    const lift = `Lever la comparaison avec «${NB}sans nom${NB}»`;
    expect(within(region()).getByRole("link", { name: lift })).toHaveAttribute("href", ESTIMATE);
    expect(within(region()).queryByRole("button", { name: CHOOSE })).toBeNull();
  });

  it("is not offered when the project has no marked revision but the one read", () => {
    const alone = REVISIONS.filter((listed) => listed.revision_id === CURRENT);
    banner("", alone);
    expect(within(region()).queryByRole("button", { name: CHOOSE })).toBeNull();
    expect(within(region()).queryByText("Base de comparaison")).toBeNull();
  });
});

describe("the button « Comparer à… »", () => {
  it("says « Comparer à… » on the right of the banner, and names the base with its cross once one is chosen, « Écarts seulement » beside it [US-4200] [WF-IHM-0020-A]", () => {
    const unchosen = banner("", REVISIONS, <InFoldSlot>Écarts seulement</InFoldSlot>);
    expect(button(CHOOSE)).toHaveTextContent("Comparer à…");
    expect(button(CHOOSE).closest("div.ml-auto")).not.toBeNull();
    // No comparison: nothing to fold, the grid keeps its own place for it.
    expect(within(region()).queryByText("Écarts seulement")).toBeNull();
    unchosen.unmount();
    banner(`${BASE_PARAMETER}=${REFERENCE}`, REVISIONS, <InFoldSlot>Écarts seulement</InFoldSlot>);
    expect(button(CHANGE_REFERENCE)).toHaveTextContent(/^Comparée à .+Référence.+$/);
    // The name accessible begins with the text shown (WCAG 2.5.3).
    expect(button(CHANGE_REFERENCE).getAttribute("aria-label")).toMatch(
      new RegExp(`^Comparée à «${NB}Référence${NB}»`),
    );
    expect(
      within(region()).getByRole("link", {
        name: `Lever la comparaison avec «${NB}Référence${NB}»`,
      }),
    ).toBeVisible();
    expect(within(region()).getByText("Écarts seulement")).toBeVisible();
  });
});

describe("the revision read chosen in a comparison", () => {
  it("keeps the base for any other revision, and lifts the comparison for the base itself [WF-IHM-0020-A]", async () => {
    // Choisir pour révision lue la base d'une comparaison active lève la comparaison ; toute autre
    // révision choisie garde la base (décision de l'auteur du 2026-11-15).
    const readCurrent = `Changer de révision, «${NB}En cours · issue de Référence${NB}» lue`;
    banner(`${BASE_PARAMETER}=${REFERENCE}`);
    await userEvent.click(button(readCurrent));
    await userEvent.click(screen.getByRole("menuitemradio", { name: /^Offre v1.0/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${IN_PROJECT}/${OFFER}/estimate?${BASE_PARAMETER}=${REFERENCE}`,
      { scroll: false },
    );
  });

  it("lifts the comparison when the base is chosen for revision read [WF-IHM-0020-A]", async () => {
    banner(`${BASE_PARAMETER}=${REFERENCE}`);
    await userEvent.click(
      button(`Changer de révision, «${NB}En cours · issue de Référence${NB}» lue`),
    );
    await userEvent.click(screen.getByRole("menuitemradio", { name: /^Référence Marquée/ }));
    expect(router.push).toHaveBeenLastCalledWith(`${IN_PROJECT}/${REFERENCE}/estimate`, {
      scroll: false,
    });
  });
});

describe("« Écarts seulement » of the grid that reads a comparison", () => {
  /** The bar of a grid, with the button as the grid draws it, whatever the banner. */
  const grid = (
    <div role="group" aria-label="Barre de la grille">
      {withFoldToggle(null, { pressed: false, press: vi.fn() })}
    </div>
  );
  const FOLD = { name: "Écarts seulement" };

  it("stands in the banner after « Comparer à… », and no longer in the bar of the grid [US-4200] [WF-IHM-0020-A]", () => {
    banner(`${BASE_PARAMETER}=${REFERENCE}`, REVISIONS, grid);
    const fold = within(region()).getByRole("button", FOLD);
    expect(fold).toBeVisible();
    const choose = button(CHANGE_REFERENCE);
    expect(choose.compareDocumentPosition(fold) & Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
    const bar = screen.getByRole("group", { name: "Barre de la grille" });
    expect(within(bar).queryByRole("button", FOLD)).toBeNull();
    // Its box is a fact of the banner, not an empty one left behind: the block of the base holds
    // the chosen base and the button, two facts, none empty.
    const block = within(region()).getByText("Base de comparaison").parentElement;
    const boxes = block === null ? [] : Array.from(block.querySelectorAll("dd"));
    expect(boxes).toHaveLength(2);
    expect(boxes.every((box) => box.childElementCount > 0)).toBe(true);
    expect(boxes[1]).toContainElement(fold);
    // The banner sizes the button by its own prop, not by selectors on its box.
    expect(fold).toHaveClass("h-6");
  });

  it("keeps the box of the banner empty and hidden by `empty:hidden` when the grid offers no button [US-4200] [WF-IHM-0020-A]", () => {
    banner(`${BASE_PARAMETER}=${REFERENCE}`, REVISIONS);
    const block = within(region()).getByText("Base de comparaison").parentElement;
    const boxes = block === null ? [] : Array.from(block.querySelectorAll("dd"));
    // The box is the target of the portal, so it exists; it holds nothing and `empty:hidden` hides it.
    expect(boxes).toHaveLength(2);
    expect(boxes[1]).toBeEmptyDOMElement();
    expect(boxes[1]).toHaveClass("empty:hidden");
  });

  it("keeps the size of the bar of the grid without a base [US-4200] [WF-IHM-0020-A]", () => {
    banner("", REVISIONS, grid);
    expect(screen.getByRole("button", FOLD)).toHaveClass("h-7");
  });

  it("sizes the button and its box by the prop `size` [US-4200] [WF-IHM-0020-A]", () => {
    const props = { label: "Écarts seulement", help: "Aide", pressed: false, onPress: vi.fn() };
    const { rerender } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <DifferencesButton {...props} />
      </NextIntlClientProvider>,
    );
    const bar = screen.getByRole("button", FOLD);
    expect(bar).toHaveClass("h-7");
    expect(bar.parentElement).toHaveClass("basis-36");
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <DifferencesButton {...props} size="banner" />
      </NextIntlClientProvider>,
    );
    const inBanner = screen.getByRole("button", FOLD);
    expect(inBanner).toHaveClass("h-6");
    expect(inBanner.parentElement).toHaveClass("basis-auto");
  });

  // The branching of `DenseGrid` to `withFoldToggle` is proved by the e2e at 1366 px of
  // `frontend/e2e/context.spec.ts`, which reads the real grid.

  it("stays in the bar of the grid without a base, so without a place in the banner [US-4200] [WF-IHM-0020-A]", () => {
    banner("", REVISIONS, grid);
    const bar = screen.getByRole("group", { name: "Barre de la grille" });
    expect(within(bar).getByRole("button", FOLD)).toBeVisible();
    expect(within(region()).queryByRole("button", FOLD)).toBeNull();
  });

  it("stays in the bar of the grid when the screen has no banner [US-4200] [WF-IHM-0020-A]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>{grid}</PendingAddress>
      </NextIntlClientProvider>,
    );
    const bar = screen.getByRole("group", { name: "Barre de la grille" });
    expect(within(bar).getByRole("button", FOLD)).toBeVisible();
  });
});
