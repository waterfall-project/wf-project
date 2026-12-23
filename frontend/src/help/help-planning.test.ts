// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the help of the grid of the planning says of the date of a milestone (US-5340), and of the
 * finish of a task (US-5350).
 */
import { describe, expect, it } from "vitest";

import en from "../../messages/en.json";
import fr from "../../messages/fr.json";
import { readHelpPage } from "./read";

describe("the help of the grid of the planning", () => {
  it.each([
    [
      "fr",
      [
        "passez-le en mode manuel, puis saisissez sa date, au début ou à la fin",
        "au début de la journée travaillée, et reste un jalon",
        "Un jalon n’a qu’une date",
      ],
    ],
    [
      "en",
      [
        "set it to manual mode, then enter its date, at the start or at the finish",
        "at the beginning of the working day, and remains a milestone",
        "A milestone has a single date",
      ],
    ],
  ] as const)("tells, in %s, how a milestone is dated [US-5340]", async (locale, rules) => {
    const page = await readHelpPage({ kind: "screen", code: "FBS-4.3.2" }, locale);
    expect.assert(page.kind === "written", "the page is written");
    const text = page.sections.map((section) => section.body).join(" ");
    for (const rule of rules) {
      expect(text).toContain(rule);
    }
  });

  it.each([
    ["fr", fr, "saisie en mode manuel", "saisie, ou déduite de la durée saisie, en mode manuel"],
    [
      "en",
      en,
      "entered in manual mode",
      "entered, or deduced from the duration entered, in manual mode",
    ],
  ] as const)(
    "defines, in %s, the start as entered in manual mode, and the finish as entered or deduced from the duration entered [US-5340] [US-5350]",
    (_locale, catalogue, start, finish) => {
      expect(catalogue.columns.planning.startDate.help).toContain(start);
      expect(catalogue.columns.planning.finishDate.help).toContain(finish);
    },
  );
});
