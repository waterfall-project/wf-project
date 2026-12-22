// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { startTransition } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { readContext } from "@/navigation/context";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { ContextBanner } from "./context-banner";
import type { Project, ProjectReading, Subproject } from "./reading";
import { listedStructure, type StructureChoices } from "./structure";

// The server of Next, as far as the tabs and the choice need it: the address it reads and the
// navigations it asks.
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PLANNING,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const PLANNING = `/projects/${PROJECT}/revisions/01926f3a-7c00-7000-8000-000000000102/planning`;
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
// The structures of the current revision (`structures`): the main one, the amendment 2, and the
// own estimates of the three risks, the second consumed by the occurrence of its risk.
const MAIN = "01926f3a-7c00-7000-8000-000000000201";
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";
const RISK = "01926f3a-7c00-7000-8000-000000000204";
// The French catalogue sets a no-break space inside quotes.
const NB = "\u00A0";

type CostStructure = components["schemas"]["CostStructure"];
type Listed = "structures" | "structures_without_tasks" | "structures_next_revision";

/** The structures of an example, the one given read. */
function choices(name: Listed, read: string): StructureChoices {
  const listed = (example(name) as CostStructure[]).map(listedStructure);
  const found = listed.find((structure) => structure.structure_id === read);
  if (found === undefined) {
    throw new Error(`No structure ${read} in ${name}`);
  }
  return { read: found, listed };
}

/** The banner of the planning of the witness, in French, at the address `search` gives. */
function banner(structure: StructureChoices, search = "", locale: "fr" | "en" = "fr") {
  page.search = search;
  const context = readContext(PLANNING, new URLSearchParams(search));
  if (context === undefined) {
    throw new Error(`No context at ${PLANNING}`);
  }
  const subproject = (example("subprojects") as Subproject[]).find(
    (one) => one.subproject_id === context.parameters.get("subproject_id"),
  );
  const reading: ProjectReading = {
    pathname: PLANNING,
    context,
    project: example("project") as Project,
    revision: undefined,
    edits: new Set(),
    readOnly: false,
    filters:
      subproject === undefined
        ? []
        : [{ name: "subproject_id", value: subproject.subproject_id, subproject }],
  };
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PendingAddress>
        <ContextBanner reading={reading} structure={structure} />
      </PendingAddress>
    </NextIntlClientProvider>,
  );
}

/** The region of the banner. */
function region() {
  return screen.getByRole("region", { name: "Contexte de lecture" });
}

/** The tabs of the banner. */
function tabs() {
  return within(within(region()).getByRole("tablist", { name: "Ce que l’écran lit" })).getAllByRole(
    "tab",
  );
}

/** A tab of the banner, by its accessible name. */
function tab(name: string | RegExp) {
  return within(region()).getByRole("tab", { name });
}

/** The button beside the tabs, named by the amendment or the own estimate read. */
function choiceOf(kind: "avenant" | "devis de risque", read: string) {
  const verb = kind === "avenant" ? "Changer d’avenant" : "Changer de chiffrage du risque";
  return within(region()).getByRole("button", { name: `${verb}, «${NB}${read}${NB}» lu` });
}

/** Open the menu beside the tabs from its button. */
async function openChoice(kind: "avenant" | "devis de risque", read: string): Promise<HTMLElement> {
  await userEvent.click(choiceOf(kind, read));
  return screen.getByRole("menu");
}

beforeEach(() => {
  router.push.mockClear();
});

describe("the tabs of what the grid reads", () => {
  it("are « Projet », « Avenants » and « Risques », each of the last two with its count, each the address of the first of its kind, and no word « structure » [US-4200]", () => {
    banner(choices("structures", MAIN), "search=Revue");
    expect(tabs().map((one) => one.textContent)).toEqual(["Projet", "Avenants 1", "Risques 3"]);
    // Each name says what the tab reads, and how many.
    expect(tabs().map((one) => one.getAttribute("aria-label"))).toEqual([
      "Projet",
      "Avenants 1, 1 avenant",
      "Risques 3, 3 chiffrages de risques",
    ]);
    // The address of the same screen, the rest of the query kept: the main structure by default,
    // the first amendment, the first own estimate.
    expect(tabs().map((one) => one.getAttribute("href"))).toEqual([
      `${PLANNING}?search=Revue`,
      `${PLANNING}?search=Revue&structure=${AMENDMENT}`,
      `${PLANNING}?search=Revue&structure=${RISK}`,
    ]);
    expect(tab("Projet")).toHaveAttribute("aria-selected", "true");
    expect(region().textContent).not.toMatch(/structure/i);
  });

  it.each(["fr", "en"] as const)(
    "have an accessible name that begins with their visible text, in %s (WCAG 2.5.3) [US-4200] [WF-IHM-0100-A]",
    (locale) => {
      banner(choices("structures", MAIN), "", locale);
      for (const one of screen.getAllByRole("tab")) {
        const text = one.textContent;
        expect(text).not.toBe("");
        expect(one.getAttribute("aria-label") ?? text).toMatch(
          new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`),
        );
      }
    },
  );

  it("offer no tab of a kind the revision lacks [US-4200]", () => {
    banner(choices("structures_next_revision", "01926f3a-7c00-7000-8000-000000000210"));
    expect(tabs().map((one) => one.getAttribute("aria-label"))).toEqual([
      "Projet",
      "Risques 1, 1 chiffrage du risque",
    ]);
  });

  it("are none on a revision with neither an amendment nor a risk [US-4200]", () => {
    banner(choices("structures_without_tasks", "01926f3a-7c00-7000-8000-000000000207"));
    expect(within(region()).queryByRole("tablist")).toBeNull();
    expect(within(region()).queryByRole("button")).toBeNull();
  });

  it("hold one stop of the tabulation, on the tab read, and go from one tab to the next by the arrows [US-4200] [WF-IHM-0100-A]", async () => {
    banner(choices("structures", AMENDMENT), `structure=${AMENDMENT}`);
    const [project, amendments, risks] = tabs();
    expect(tabs().map((one) => one.tabIndex)).toEqual([-1, 0, -1]);
    await userEvent.tab();
    expect(amendments).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(risks).toHaveFocus();
    // The arrows wrap around; Home and End lead to the first and the last.
    await userEvent.keyboard("{ArrowRight}");
    expect(project).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(risks).toHaveFocus();
    await userEvent.keyboard("{Home}");
    expect(project).toHaveFocus();
    await userEvent.keyboard("{End}");
    expect(risks).toHaveFocus();
    // The focus alone moves: nothing is asked until a tab is activated.
    expect(router.push).not.toHaveBeenCalled();
    // The next stop is the choice beside the tabs, not another tab.
    await userEvent.tab();
    expect(choiceOf("avenant", "Avenant 2 — reprise des essais")).toHaveFocus();
  });

  it.each([
    { key: "Space", typed: " " },
    { key: "Enter", typed: "{Enter}" },
  ])(
    "are activated at $key, the tab chosen selected until the server reads it [US-4200]",
    async ({ typed }) => {
      let arrive: () => void = () => undefined;
      const navigation = new Promise<void>((resolve) => {
        arrive = resolve;
      });
      // A navigation of Next stays pending until the server has answered for the new address.
      router.push.mockImplementationOnce(() => {
        startTransition(() => navigation);
      });
      banner(choices("structures", MAIN), "search=Revue");
      await userEvent.tab();
      await userEvent.keyboard("{ArrowLeft}");
      await userEvent.keyboard(typed);
      expect(router.push).toHaveBeenCalledTimes(1);
      expect(router.push).toHaveBeenLastCalledWith(`${PLANNING}?search=Revue&structure=${RISK}`, {
        scroll: false,
      });
      expect(tab(/^Risques/)).toHaveAttribute("aria-selected", "true");
      expect(tab("Projet")).toHaveAttribute("aria-selected", "false");
      await act(async () => {
        arrive();
        await navigation;
      });
    },
  );

  it("carry the classes of a 24-point target, the selected one said by its line [US-4200]", () => {
    // Les classes seulement ; la hauteur réelle se mesure (boundingBox) dans e2e/context.spec.ts.
    banner(choices("structures", MAIN));
    for (const one of tabs()) {
      expect(one).toHaveClass("h-6", "aria-selected:border-primary");
    }
  });

  it("lift the comparison on another kind than the project [WF-IHM-0020-A]", () => {
    // Sur une autre structure que la principale, la grille ne se compare pas (US-2330).
    const base = "01926f3a-7c00-7000-8000-000000000101";
    banner(choices("structures", MAIN), `base_revision_id=${base}&search=Revue`);
    expect(tab(/^Avenants/)).toHaveAttribute(
      "href",
      `${PLANNING}?search=Revue&structure=${AMENDMENT}`,
    );
  });

  it("keep the structure asked when a filter is lifted before the address arrives", async () => {
    // A filter lifted from its chip goes on from the address last asked (défaut n° 20 de
    // `typescript.md`, #1221).
    banner(choices("structures", MAIN), `subproject_id=${SUBPROJECT}&search=Revue`);
    await userEvent.click(tab(/^Avenants/));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PLANNING}?subproject_id=${SUBPROJECT}&search=Revue&structure=${AMENDMENT}`,
      { scroll: false },
    );
    // The address shown is still the one before: the chip lifts the filter from the one asked.
    await userEvent.click(within(region()).getByRole("link", { name: /^Lever le filtre/ }));
    expect(router.push).toHaveBeenLastCalledWith(
      `${PLANNING}?search=Revue&structure=${AMENDMENT}`,
      { scroll: false },
    );
  });

  it("leave the grid on the structure it reads when a filter of the context is lifted", () => {
    banner(choices("structures", AMENDMENT), `subproject_id=${SUBPROJECT}&structure=${AMENDMENT}`);
    const lift = within(region()).getByRole("link", { name: /^Lever le filtre/ });
    expect(lift).toHaveAttribute("href", `${PLANNING}?structure=${AMENDMENT}`);
  });

  it("hold the rules of accessibility [WF-IHM-0100-A]", async () => {
    const { container } = banner(choices("structures", AMENDMENT), `structure=${AMENDMENT}`);
    await expectAccessible(container);
  });
});

describe("the choice beside the tabs", () => {
  it("names the differential read beside the active tab, which says its kind [WF-IHM-0020-A]", async () => {
    // Sur un avenant ou sur le chiffrage du risque d'un risque, l'onglet actif dit sa nature et le
    // sélecteur voisin nomme le différentiel ou le chiffrage du risque lu.
    banner(choices("structures", AMENDMENT), `structure=${AMENDMENT}`);
    expect(tab(/^Avenants/)).toHaveAttribute("aria-selected", "true");
    expect(choiceOf("avenant", "Avenant 2 — reprise des essais")).toHaveTextContent(
      "Avenant 2 — reprise des essais",
    );
    const menu = await openChoice("avenant", "Avenant 2 — reprise des essais");
    expect(
      within(menu)
        .getAllByRole("menuitemradio")
        .map((item) => item.textContent),
    ).toEqual(["Avenant 2 — reprise des essais"]);
  });

  it("names the own estimate of a risk read, and lists those of the risks alone, the consumed one said so [WF-IHM-0020-A]", async () => {
    banner(choices("structures", RISK), `structure=${RISK}`);
    expect(tab(/^Risques/)).toHaveAttribute("aria-selected", "true");
    const menu = await openChoice("devis de risque", "Risque de reprise du câblage");
    expect(
      within(menu)
        .getAllByRole("menuitemradio")
        .map((item) => item.textContent),
    ).toEqual([
      "Risque de reprise du câblage",
      "Retard de livraison des armoires (consommé)",
      "Indisponibilité de l'automaticien",
    ]);
    expect(within(menu).getByRole("menuitemradio", { checked: true })).toHaveTextContent(
      "Risque de reprise du câblage",
    );
    await expectAccessible(menu.ownerDocument.body);
  });

  it("is none on the tab of the project", () => {
    banner(choices("structures", MAIN));
    expect(within(region()).queryByRole("button")).toBeNull();
  });

  it("reads the own estimate chosen by the address, the rest of it kept, and shows it checked while the server reads it", async () => {
    let arrive: () => void = () => undefined;
    const navigation = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    router.push.mockImplementationOnce(() => {
      startTransition(() => navigation);
    });
    banner(choices("structures", RISK), `structure=${RISK}&search=Revue`);
    const menu = await openChoice("devis de risque", "Risque de reprise du câblage");
    await userEvent.click(
      within(menu).getByRole("menuitemradio", { name: "Indisponibilité de l'automaticien" }),
    );
    const other = "01926f3a-7c00-7000-8000-000000000206";
    expect(router.push).toHaveBeenLastCalledWith(`${PLANNING}?structure=${other}&search=Revue`, {
      scroll: false,
    });
    // The address has not changed yet: the one chosen shows checked, never the one before.
    const reopened = await openChoice("devis de risque", "Risque de reprise du câblage");
    expect(within(reopened).getByRole("menuitemradio", { checked: true })).toHaveTextContent(
      "Indisponibilité de l'automaticien",
    );
    await act(async () => {
      arrive();
      await navigation;
    });
  });

  it("asks nothing for the one read chosen again", async () => {
    banner(choices("structures", AMENDMENT), `structure=${AMENDMENT}`);
    const menu = await openChoice("avenant", "Avenant 2 — reprise des essais");
    await userEvent.click(
      within(menu).getByRole("menuitemradio", { name: "Avenant 2 — reprise des essais" }),
    );
    expect(router.push).not.toHaveBeenCalled();
  });
});
