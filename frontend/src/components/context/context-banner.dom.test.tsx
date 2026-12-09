// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { readContext } from "@/navigation/context";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { ContextBanner } from "./context-banner";
import { availableEdits, isReadOnly, type Revision } from "./read-only";
import type { ContextFilter, Project, ProjectReading, Subproject } from "./reading";

// The server of Next, as far as the links that lift a filter need it: the address they read.
const page = vi.hoisted(() => ({ pathname: "", search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => page.pathname,
  useSearchParams: () => new URLSearchParams(page.search),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const MARKED = "01926f3a-7c00-7000-8000-000000000101";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const REMAINING = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;
// The French catalogue sets a no-break space inside quotes.
const NB = "\u00a0";

/** The reading of an address, as the server hands it to the banner, from the examples. */
function reading(address: string, revisionExample: string | undefined): ProjectReading {
  const [pathname = "", query = ""] = address.split("?");
  page.pathname = pathname;
  page.search = query;
  const context = readContext(pathname, new URLSearchParams(query));
  if (context === undefined) {
    throw new Error(`No context at ${address}`);
  }
  const revision =
    revisionExample === undefined ? undefined : (example(revisionExample) as Revision);
  const subprojects = example("subprojects") as Subproject[];
  const filters: ContextFilter[] = [];
  const subprojectId = context.parameters.get("subproject_id");
  if (subprojectId !== null) {
    const subproject = subprojects.find((one) => one.subproject_id === subprojectId);
    filters.push({ name: "subproject_id", value: subprojectId, subproject });
  }
  const asOf = context.parameters.get("as_of");
  if (asOf !== null) {
    filters.push({ name: "as_of", value: asOf });
  }
  return {
    pathname,
    context,
    project: example("project") as Project,
    revision,
    edits: revision === undefined ? new Set() : availableEdits(revision),
    readOnly: revision !== undefined && isReadOnly(revision),
    filters,
  };
}

/** Render the banner of a reading, in a language. */
function banner(read: ProjectReading, locale: Locale = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <ContextBanner reading={read} />
    </NextIntlClientProvider>,
  );
}

describe("the banner of the reading context", () => {
  it("is a region named for what it holds, which names the revision on its button, and leaves the project to the shell [WF-IHM-0020-A]", async () => {
    // Chaque écran de données de projet nomme le projet et la révision affichée : le projet est
    // nommé par l’en-tête du menu et par le fil d’Ariane (`context-banner.test.tsx` : ce que le
    // bandeau leur passe), la révision par le bouton-sélecteur du bandeau.
    const { container } = banner(reading(REMAINING, "revision"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    const button = within(region).getByRole("button", {
      name: `Changer de révision, «${NB}En cours · issue de Référence${NB}» lue`,
    });
    expect(button).toHaveTextContent(/^En cours · issue de Référence$/);
    expect(within(region).queryByText("Modernisation du poste de commande")).toBeNull();
    expect(within(region).queryByText(/lecture seule/i)).toBeNull();
    expect(within(region).queryByText("référence")).toBeNull();
    await expectAccessible(container);
  });

  it("presents a marked revision on its button: its version name, a padlock, read only, and the reference [WF-IHM-0020-A]", async () => {
    // L'ouverture d'une révision marquée présente cet état — la seconde moitié de la phrase,
    // aucune commande de modification proposée, est prouvée avec les commandes (US-0170/L1).
    const { container } = banner(reading(REMAINING, "revision_marked"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    const button = within(region).getByRole("button", {
      name: `Changer de révision, «${NB}Référence${NB}» lue, en lecture seule, de référence`,
    });
    expect(button).toHaveTextContent(/^Référencelecture seuleréférence$/);
    // The padlock stands before the mention of the reading only.
    const mention = within(button).getByText("lecture seule");
    expect(mention.querySelector("svg.lucide-lock")).not.toBeNull();
    await expectAccessible(container);
  });

  it("names on the button of the revision under way the revision it is a copy of, in clear at every width, and nothing of a source for the first [US-4200]", () => {
    // Pour la révision en cours, le bouton porte en clair sa mention et le nom de version de la
    // révision marquée dont elle est issue, et non à la seule info-bulle.
    banner(reading(REMAINING, "revision"));
    const region = () => screen.getByRole("region");
    const source = within(region()).getByText("En cours · issue de Référence");
    // Neither it nor an ancestor in the banner is `sr-only` or `hidden`, whatever the breakpoint;
    // and no tooltip carries it instead.
    for (let node: Element | null = source; node !== null; node = node.parentElement) {
      expect(node.className).not.toMatch(/(^|\s|:)(sr-only|hidden)(\s|$)/);
      if (node === region()) {
        break;
      }
    }
    expect(within(region()).queryByRole("tooltip")).toBeNull();
    cleanup();
    // A marked revision is named by its version name alone.
    banner(reading(REMAINING, "revision_marked"), "en");
    expect(within(region()).getByRole("button")).toHaveTextContent(/^Référenceread onlyreference$/);
    cleanup();
    // The first revision of a project copies none: the banner names it as the revision under way.
    const first = reading(REMAINING, "revision");
    banner({
      ...first,
      revision: first.revision && {
        ...first.revision,
        source_revision_id: null,
        source_version_name: null,
      },
    });
    expect(within(region()).getByRole("button")).toHaveTextContent(/^Révision en cours$/);
  });

  it("lets the name of a revision under way with a long source wrap on its button rather than cut it with an ellipsis [US-4200]", () => {
    const long = "Référence contractuelle de l’exercice 2027 après avenant n° 12 du client";
    const read = reading(REMAINING, "revision");
    banner({
      ...read,
      revision: read.revision && { ...read.revision, source_version_name: long },
    });
    const source = within(screen.getByRole("region")).getByText(`En cours · issue de ${long}`);
    const button = screen.getByRole("button");
    for (let node: Element | null = source; node !== null; node = node.parentElement) {
      expect(node.className).not.toMatch(/(^|\s)truncate(\s|$)/);
      if (node === button) {
        break;
      }
    }
    expect(button.className).toMatch(/whitespace-normal/);
    expect(button.className).not.toMatch(/(^|\s)h-6(\s|$)/);
  });

  it("names on its button the only revision it reads, without a description, and lists that one alone [US-4200]", async () => {
    // Une seule révision (ou la liste refusée) et pas de description : le bouton nomme la
    // révision, sa liste montre la seule révision lue, cochée, et aucune entrée « Description ».
    banner(reading(REMAINING, "revision_marked"));
    const button = within(screen.getByRole("region")).getByRole("button");
    expect(button).toHaveTextContent("Référence");
    await userEvent.click(button);
    const menu = screen.getByRole("menu");
    const only = within(menu).getAllByRole("menuitemradio");
    expect(only).toHaveLength(1);
    expect(only[0]).toBeChecked();
    expect(only[0]).toHaveTextContent("Référence");
    expect(within(menu).queryByRole("menuitem")).toBeNull();
  });

  it("presents as read only, on its button, a draft the caller may modify nothing of", () => {
    banner(reading(REMAINING, "revision_reader"), "en");
    expect(
      screen.getByRole("button", {
        name: "Change the revision, “Current · from Référence” read, read only",
      }),
    ).toHaveTextContent("read only");
  });

  it("shows each active filter as a chip, visible at once, with a link that lifts it [WF-IHM-0020-A]", async () => {
    // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres.
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}&as_of=2026-05-31`;
    const { container } = banner(reading(address, "revision"), "en");
    const chips = screen.getByRole("list", { name: "Active filters" });
    const items = within(chips).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Subproject: PRJ-001/SP-CMD — Poste de commande",
      "Calculation date: 31 May 2026",
    ]);
    expect(items[0]).toBeVisible();
    expect(
      screen.getByRole("link", { name: "Remove the filter “Calculation date: 31 May 2026”" }),
    ).toHaveAttribute("href", `${REMAINING}?subproject_id=${SUBPROJECT}`);
    expect(
      screen.getByRole("link", {
        name: "Remove the filter “Subproject: PRJ-001/SP-CMD — Poste de commande”",
      }),
    ).toHaveAttribute("href", `${REMAINING}?as_of=2026-05-31`);
    await expectAccessible(container);
  });

  it("says on its chip a filter that restricts the grid of the screen and not its indicators [WF-IHM-0020-A]", () => {
    // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres. Its chip says what
    // it restricts: the sub-project of the remaining to commit restricts its grid, not its
    // indicators, which the API reads for the project whole (#459).
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}&as_of=2026-05-31`;
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        <ContextBanner
          reading={reading(address, "revision")}
          restricts={{ subproject_id: "grid" }}
        />
      </NextIntlClientProvider>,
    );
    const chips = within(screen.getByRole("list", { name: "Active filters" })).getAllByRole(
      "listitem",
    );
    expect(chips.map((chip) => chip.textContent)).toEqual([
      "Subproject: PRJ-001/SP-CMD — Poste de commande, on the grid only",
      "Calculation date: 31 May 2026",
    ]);
    expect(
      screen.getByRole("link", {
        name: "Remove the filter “Subproject: PRJ-001/SP-CMD — Poste de commande, on the grid only”",
      }),
    ).toHaveAttribute("href", `${REMAINING}?as_of=2026-05-31`);
  });

  it("says on its chip a filter that restricts every figure of the indicators but the tracking of the milestones [WF-IHM-0020-A]", () => {
    // The sub-project of the screen of the indicators restricts what the API reads for it, but the
    // time/time diagram, computed for the project alone: it follows milestones, which a sub-project
    // does not have (WF-IND-0020).
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}`;
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        <ContextBanner
          reading={reading(address, "revision")}
          restricts={{ subproject_id: "exceptMilestones" }}
        />
      </NextIntlClientProvider>,
    );
    expect(
      within(screen.getByRole("list", { name: "Active filters" })).getByRole("listitem"),
    ).toHaveTextContent(
      "Subproject: PRJ-001/SP-CMD — Poste de commande, except the milestone tracking",
    );
  });

  it("keeps the revision a function of the project carries when a filter is lifted", () => {
    const lifecycle = `/projects/${PROJECT}/lifecycle`;
    banner(reading(`${lifecycle}?revision_id=${REVISION}&subproject_id=unassigned`, "revision"));
    expect(screen.getByRole("listitem")).toHaveTextContent("Sous-projet : Hors sous-projet", {
      normalizeWhitespace: true,
    });
    expect(screen.getByRole("link")).toHaveAttribute(
      "href",
      `${lifecycle}?revision_id=${REVISION}`,
    );
  });

  it("lifts a filter from the whole query of the address shown, the sort and the search kept [WF-IHM-0020-A]", () => {
    // The href is the one a click goes on from (usePendingLink): the query as the grid reads it,
    // minus the parameters of the filter.
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}&as_of=2026-05-31&sort_by=label&q=pump`;
    banner(reading(address, "revision"), "en");
    expect(
      screen.getByRole("link", { name: /^Remove the filter “Calculation date/ }),
    ).toHaveAttribute("href", `${REMAINING}?subproject_id=${SUBPROJECT}&sort_by=label&q=pump`);
  });

  it("names a sub-project the project lacks, and a date that is none, as the address gives them", () => {
    const unknown = "01926f3a-7c00-7000-8000-000000000899";
    banner(reading(`${REMAINING}?subproject_id=${unknown}&as_of=2026-02-30`, "revision"), "en");
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      `Subproject: ${unknown}`,
      "Calculation date: 2026-02-30",
    ]);
  });

  it("names the revision the figures are computed on when it is not the one shown, unnamed when the API does not find it [US-4200] [WF-IHM-0020-A]", () => {
    // Un indicateur affiché porte sa date de calcul — and the revision of its calculation, when a
    // date `as_of` read another than the one of the address (#363).
    const read = reading(`${REMAINING}?as_of=2026-05-31`, "revision_marked");
    const { rerender } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ContextBanner reading={read} computedOn={{ revisionId: REVISION, versionName: null }} />
      </NextIntlClientProvider>,
    );
    const facts = () =>
      screen
        .getAllByRole("term")
        .map((term) => `${term.textContent}: ${term.nextElementSibling?.textContent ?? ""}`);
    expect(facts()).toContain("Révision du calcul: Révision en cours");
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ContextBanner
          reading={read}
          computedOn={{
            revisionId: "01926f3a-7c00-7000-8000-000000000199",
            versionName: undefined,
          }}
        />
      </NextIntlClientProvider>,
    );
    expect(facts()).toContain("Révision du calcul: sans nom");
    // Computed on the revision shown: nothing more to name.
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <ContextBanner
          reading={read}
          computedOn={{ revisionId: MARKED, versionName: "Référence" }}
        />
      </NextIntlClientProvider>,
    );
    expect(screen.queryByText("Révision du calcul")).not.toBeInTheDocument();
  });

  it("says in words, before the revision, what it qualifies [US-3790] [WF-IHM-0020-A]", () => {
    banner(reading(REMAINING, "revision"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    const [term] = within(region).getAllByRole("term");
    expect(term).toHaveTextContent(/^Révision$/);
    // Seen, not read to a screen reader alone.
    expect(term?.className).not.toMatch(/sr-only/);
  });

  it("names nothing, without chips, on a function of the project without a revision: the shell names the project", () => {
    banner(reading(`/projects/${PROJECT}/lifecycle`, undefined));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    expect(within(region).queryByRole("term")).toBeNull();
    expect(within(region).queryByRole("button")).toBeNull();
    expect(within(region).queryByRole("list")).toBeNull();
  });

  it("keeps the description of the revision read out of the banner, and opens it formatted from the entry « Description » of its list, none without one [US-4200]", async () => {
    // La description de la révision quitte le bandeau : la liste du sélecteur de révision offre,
    // pour la révision lue, un lien « Description » qui l'ouvre mise en forme.
    const read = reading(REMAINING, "revision");
    const written =
      "## Changements\n\n- reprise des **taux**\n- [la note](https://example.com/note)";
    const { container } = banner({
      ...read,
      revision: { ...(example("revision") as Revision), description: written },
    });
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    expect(region).not.toHaveTextContent("Changements");
    const button = within(region).getByRole("button");
    await userEvent.click(button);
    const entry = within(screen.getByRole("menu")).getByRole("menuitem", { name: "Description" });
    expect(entry).toHaveAttribute("aria-haspopup", "dialog");
    await userEvent.click(entry);
    const named = `Description de la révision «${NB}En cours · issue de Référence${NB}»`;
    const dialog = screen.getByRole("dialog", { name: "Description" });
    const shown = within(dialog).getByRole("region", { name: named });
    expect(within(shown).getByText("Changements")).toBeVisible();
    expect(within(shown).getAllByRole("listitem")).toHaveLength(2);
    // Formatted: its titles are lines of text, its link is one, and no mark of Markdown shows.
    expect(within(shown).queryByRole("heading")).toBeNull();
    expect(within(shown).getByRole("link", { name: "la note" })).toHaveAttribute(
      "href",
      "https://example.com/note",
    );
    expect(shown).not.toHaveTextContent("##");
    await expectAccessible(container.ownerDocument.body);
    // Escape closes it, and the focus goes back to the button of the revision.
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
    cleanup();

    banner(reading(REMAINING, "revision"));
    await userEvent.click(screen.getByRole("button"));
    expect(within(screen.getByRole("menu")).queryByRole("menuitem")).toBeNull();
  });
});
