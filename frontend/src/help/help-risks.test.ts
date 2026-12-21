// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the help of the screens of the risks and of the review says since the own estimate is
 * prepared on the project (US-3140/L3): the own estimate and its update, the opportunity, the task
 * of the provision, the order of the review.
 */
import { describe, expect, it } from "vitest";

import type { Locale } from "@/i18n/locale";

import { readHelpPage } from "./read";

describe("the help of the screens of the risks and of the review [US-3140]", () => {
  /** The text of a page of the help, sections and all. */
  async function textOf(target: Parameters<typeof readHelpPage>[0], locale: Locale) {
    const page = await readHelpPage(target, locale);
    expect(page.kind).toBe("written");
    return page.kind === "written" ? page.sections.map((section) => section.body).join(" ") : "";
  }

  it.each([
    [
      "fr",
      [
        "chiffrage du risque",
        "est préparé sur le projet",
        "opportunité",
        "ne désigne plus que l’endroit où la provision pèse",
      ],
    ],
    [
      "en",
      [
        "risk estimate",
        "is prepared on the project",
        "opportunity",
        "now only names where the provision weighs",
      ],
    ],
  ] as const)(
    "tells, in %s, the own estimate prepared on the project, its update, the opportunity and what the task of the provision is now",
    async (locale, words) => {
      const text = (await textOf({ kind: "screen", code: "FBS-4.6" }, locale)).toLowerCase();
      for (const word of words) {
        expect(text).toContain(word.toLowerCase());
      }
    },
  );

  it.each([
    ["fr", "l’ordre est le projet, les risques, puis le marquage"],
    ["en", "the order is the project, the risks, then the marking"],
  ] as const)(
    "tells the order of the review in %s: the project, the risks, the marking",
    async (locale, order) => {
      expect(await textOf({ kind: "screen", code: "FBS-4.1" }, locale)).toContain(order);
    },
  );
});
