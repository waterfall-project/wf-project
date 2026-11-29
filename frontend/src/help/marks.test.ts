// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The help of the screens that bear a mark names it (US-3780, #3542): Σ on each grid that
 * computes, the bolt on the planning and the estimate, the icons of zone on the risks.
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

/** The text of the page of a code of the help, in a language. */
function page(lang: "fr" | "en", code: string): string {
  return readFileSync(path.join(process.cwd(), "help", lang, `${code}.md`), "utf-8");
}

describe("the help names the marks of its screen", () => {
  it.each(["FBS-4.3", "FBS-4.4", "FBS-4.5", "FBS-4.6", "FBS-4.7"])(
    "says what Σ marks on %s, in both languages [US-3780]",
    (code) => {
      expect(page("fr", code)).toContain("Σ marque une valeur calculée par le serveur");
      expect(page("en", code)).toContain("Σ marks a value computed by the server");
    },
  );

  it.each(["FBS-4.3", "FBS-4.4"])("says what the bolt marks on %s [US-3780]", (code) => {
    expect(page("fr", code)).toContain("éclair");
    expect(page("en", code)).toContain("bolt");
  });

  it("names the icons of the zone of a risk on the risks [US-3780]", () => {
    expect(page("fr", "FBS-4.6")).toContain(
      "un rond coché pour nominal, un triangle pour vigilance",
    );
    expect(page("en", "FBS-4.6")).toContain("a ticked circle for nominal, a triangle for watch");
  });
});
