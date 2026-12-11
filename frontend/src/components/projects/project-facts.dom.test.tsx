// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { ProjectFacts, SettingsFacts } from "./project-facts";

/** The six states of the table of the specification (3.3.2): code, then label in each language. */
const SPEC_STATES = [
  ["created", "Créé", "Created"],
  ["pricing", "Chiffrage", "Pricing"],
  ["in_progress", "En cours", "In progress"],
  ["completed", "Terminé", "Completed"],
  ["lost", "Perdu", "Lost"],
  ["abandoned", "Abandonné", "Abandoned"],
] as const;

describe("the facts at the head of a project", () => {
  it.each(["fr", "en"] as const)(
    "write the label of each of the six states of the table of the specification, in %s [WF-CYC-0010-A]",
    (locale) => {
      const project = example("project") as components["schemas"]["Project"];
      for (const [state, fr, en] of SPEC_STATES) {
        const { unmount } = render(
          <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
            <ProjectFacts project={{ ...project, state }} />
          </NextIntlClientProvider>,
        );
        const term = screen.getByText(locale === "fr" ? "État" : "State");
        expect(within(term.parentElement ?? document.body).getByRole("img")).toHaveAccessibleName(
          locale === "fr" ? fr : en,
        );
        unmount();
      }
    },
  );

  it("show the identity alone of a project served without its settings: no order, no description, never undefined nor NaN [US-3520] [WF-ADM-0110-A]", () => {
    const project = example("project_planning_only") as components["schemas"]["Project"];
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ProjectFacts project={project} />
      </NextIntlClientProvider>,
    );
    const facts = document.body;
    expect(facts).toHaveTextContent("PRJ-001");
    expect(facts).toHaveTextContent("En cours");
    expect(screen.queryByText("Commande reçue le")).toBeNull();
    expect(screen.queryByText("Description")).toBeNull();
    expect(screen.queryByText("Non renseigné")).toBeNull();
    expect(facts.textContent).not.toMatch(/undefined|NaN/);
  });

  it("say « Non renseigné » of each fact a role that only plans does not read, never undefined nor NaN [WF-ADM-0110] [US-3630]", () => {
    const project = example("project_planning_only") as components["schemas"]["Project"];
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <SettingsFacts hasActivities={false} project={project} />
      </NextIntlClientProvider>,
    );
    const facts = document.body;
    for (const term of [
      "Client",
      "Description",
      "Taux d’inflation annuel",
      "Probabilité de gain",
    ]) {
      expect(facts).toHaveTextContent(`${term}Non renseigné`);
    }
    expect(facts.textContent).not.toMatch(/undefined|NaN/);
  });
});
