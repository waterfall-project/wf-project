// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen, within } from "@testing-library/react";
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
  it("is a region named for what it holds, which names the project and the revision [WF-IHM-0020-A]", async () => {
    // Chaque écran de données de projet nomme le projet et la révision affichée.
    const { container } = banner(reading(REMAINING, "revision"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    expect(within(region).getByText("Modernisation du poste de commande")).toBeInTheDocument();
    expect(within(region).getByText("Révision en cours")).toBeInTheDocument();
    expect(within(region).getByText("En cours d’élaboration")).toBeInTheDocument();
    expect(within(region).queryByText("Révision de référence")).toBeNull();
    expect(within(region).queryByText(/Lecture seule/)).toBeNull();
    await expectAccessible(container);
  });

  it("presents a marked revision, its version name, that it is the reference, and that it is read only [WF-IHM-0020-A]", async () => {
    // L'ouverture d'une révision marquée présente cet état — la seconde moitié de la phrase,
    // aucune commande de modification proposée, est prouvée avec les commandes (US-0170/L1).
    const { container } = banner(reading(REMAINING, "revision_marked"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    expect(within(region).getByText("Référence")).toBeInTheDocument();
    expect(within(region).getByText("Marquée")).toBeInTheDocument();
    expect(within(region).getByText("Révision de référence")).toBeInTheDocument();
    expect(
      within(region).getByText("Lecture seule : aucune saisie n’est proposée sur cette révision.", {
        normalizer: (text) => text.replace(/\s+/g, " "),
      }),
    ).toBeInTheDocument();
    await expectAccessible(container);
  });

  it("names the revision the current revision is a copy of, and that of a revision marked, none for the first [WF-IHM-0020-A]", () => {
    // Tout écran nomme la révision source avec la révision en cours.
    const { unmount } = banner(reading(REMAINING, "revision"));
    const region = () => screen.getByRole("region");
    const source = within(region()).getByText("Copie de « Référence »");
    expect(source).toBeInTheDocument();
    // The source is shown at every width: neither it nor an ancestor in the banner is `sr-only` or
    // `hidden`, whatever the breakpoint variant.
    for (let node: Element | null = source; node !== null; node = node.parentElement) {
      expect(node.className).not.toMatch(/(^|\s|:)(sr-only|hidden)(\s|$)/);
      if (node === region()) {
        break;
      }
    }
    unmount();
    banner(reading(REMAINING, "revision_marked"), "en");
    expect(within(region()).getByText("Copy of “Offre v1.0”")).toBeInTheDocument();
    cleanup();
    // The first revision of a project copies none: the banner says nothing of a source.
    const first = reading(REMAINING, "revision");
    banner({
      ...first,
      revision: first.revision && {
        ...first.revision,
        source_revision_id: null,
        source_version_name: null,
      },
    });
    expect(within(region()).queryByText(/^Copie de/)).toBeNull();
  });

  it("presents as read only a draft the caller may modify nothing of", () => {
    banner(reading(REMAINING, "revision_reader"), "en");
    expect(
      screen.getByText("Read only: no entry is offered on this revision."),
    ).toBeInTheDocument();
    expect(screen.getByText("Draft")).toBeInTheDocument();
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

  it("names the revision the figures are computed on when it is not the one shown, unnamed when the API does not find it [WF-IHM-0020-A]", () => {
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

  it("says in words, before each state, what it qualifies: the project and the revision [US-3790] [WF-IHM-0020-A]", () => {
    banner(reading(REMAINING, "revision"));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    const terms = within(region).getAllByRole("term");
    expect(terms.slice(0, 2).map((term) => term.textContent)).toEqual(["Projet", "Révision"]);
    // Seen, not read to a screen reader alone.
    for (const term of terms.slice(0, 2)) {
      expect(term.querySelector(".sr-only")).toBeNull();
    }
  });

  it("shows the project alone, without chips, on a function of the project without a revision", () => {
    banner(reading(`/projects/${PROJECT}/lifecycle`, undefined));
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    expect(within(region).getByRole("term")).toHaveTextContent("Projet");
    expect(within(region).getByRole("definition")).toHaveTextContent(
      "Modernisation du poste de commande",
    );
    expect(within(region).queryByText("Révision")).toBeNull();
    expect(within(region).queryByRole("list")).toBeNull();
  });

  it("shows the description of the revision read formatted, at the head of the revision, and none without one [US-3750] [WF-REV-0090-A]", async () => {
    const read = reading(REMAINING, "revision");
    const written =
      "## Changements\n\n- reprise des **taux**\n- [la note](https://example.com/note)";
    const { container } = banner({
      ...read,
      revision: { ...(example("revision") as Revision), description: written },
    });
    const region = screen.getByRole("region", { name: "Contexte de lecture" });
    // Shown flat, at the head of the revision: no fold to open, the text is visible as it is.
    expect(container.querySelector("details")).toBeNull();
    const shown = within(region).getByRole("region", { name: "Description de la révision" });
    expect(within(shown).getByText("Changements")).toBeVisible();
    expect(within(shown).getAllByRole("listitem")[0]).toBeVisible();
    // Above the title of the page, its titles are no headings: the outline skips no level.
    expect(within(region).queryByRole("heading")).toBeNull();
    expect(within(region).getAllByRole("listitem")).toHaveLength(2);
    expect(within(region).getByRole("link", { name: "la note" })).toHaveAttribute(
      "href",
      "https://example.com/note",
    );
    expect(region).not.toHaveTextContent("##");
    await expectAccessible(container);
    cleanup();

    banner(reading(REMAINING, "revision"));
    expect(screen.queryByText("Description de la révision")).toBeNull();
  });
});
