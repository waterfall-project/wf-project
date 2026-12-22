// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The texts that describe a calculation of the server or name a capacity (US-5360): they say what
 * the server computes, in both languages.
 */
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import en from "../../messages/en.json";
import fr from "../../messages/fr.json";

describe("the past cash-out of the portfolio [US-5360]", () => {
  it.each([
    ["fr", fr, "par mois de date de pièce,", /date de pièce décalée/],
    ["en", en, "by month of document date,", /shifted document date/],
  ] as const)(
    "is read, in %s, by month of document date, the actual cost not being shifted [US-5360]",
    (_language, catalogue, said, unsaid) => {
      const { description } = catalogue.portfolio.cashOut;
      expect(description).toContain(said);
      expect(description).not.toMatch(unsaid);
    },
  );
});

describe("the capacity of a contributor who is not a project manager [US-5360]", () => {
  it.each([
    ["fr", fr, /ou participant\.$/, /simple participant/, /comme participant\.$/],
    ["en", en, /or participant\.$/, /plain participant/, /as a participant\.$/],
  ] as const)(
    "is named a participant in %s, by the value and by every text that names it [US-5360]",
    (_language, catalogue, column, form, inscribe) => {
      expect(catalogue.enums.ContributorKind.contributor).toBe("Participant");
      expect(catalogue.columns.contributors.kind.help).toMatch(column);
      expect(catalogue.projectLists.contributors.formHint).toMatch(form);
      expect(catalogue.commands.contributorInscribe.help).toMatch(inscribe);
    },
  );

  it.each([
    ["fr", "**Participant**", "simple participant", "**Contributeur**"],
    ["en", "**Participant**", "plain participant", "**Contributor**"],
  ])(
    "is named a participant by the help of the contributors in %s [US-5360]",
    (language, capacity, plain, former) => {
      const help = readFileSync(`help/${language}/FBS-4.2.4.md`, "utf8");
      expect(help).toContain(capacity);
      expect(help).toContain(plain);
      expect(help).not.toContain(former);
    },
  );
});

describe("the tooltips of the calculated columns of the register of the risks [US-5360]", () => {
  it.each([
    [
      "fr",
      fr,
      [
        "l’écart net que son chiffrage fait au projet",
        "lignes de provision exclues",
        "calculé par le serveur",
      ],
      [
        "la gravité du risque quand il a été déclaré survenu",
        "ni les réestimations ni la terminaison de ses tâches ne changent",
      ],
    ],
    [
      "en",
      en,
      [
        "the net gap its risk estimate makes to the project",
        "provision lines excluded",
        "computed by the server",
      ],
      [
        "the severity of the risk when it was declared occurred",
        "neither reestimates nor the completion of its tasks change",
      ],
    ],
  ] as const)(
    "say in %s what the server computes [US-5360]",
    (_language, catalogue, severity, occurrence) => {
      for (const said of severity) {
        expect(catalogue.columns.risks.severity.help).toContain(said);
      }
      for (const said of occurrence) {
        expect(catalogue.columns.risks.occurrenceCost.help).toContain(said);
      }
    },
  );
});

describe("the English labels of the amendments table and of the attachment column [US-5360]", () => {
  it("name the risk estimates once and the work package or order item [US-5360]", () => {
    expect(en.revisionScreen.dependents.title).toBe("Amendments and risk estimates");
    expect(en.columns.planning.attachment.help).toBe(
      "Work package or order item of the work breakdown the task belongs to.",
    );
  });
});
