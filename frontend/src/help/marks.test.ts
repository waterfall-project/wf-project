// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The help of the screens that bear a mark names it (US-3780, #3542): Σ on each screen that shows a
 * computed value, the bolt on the planning and the estimate, the icons of zone where a signal is an
 * icon. The code of each screen is the one the table of the functions gives its address
 * (`helpCodeAt`), never written by hand, and the files that render a mark are listed, so a screen
 * that gains one is a failure until its help names it.
 */
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { helpCodeAt } from "./help";

/** The text of the page of a code of the help, in a language. */
function page(lang: "fr" | "en", code: string): string {
  return readFileSync(path.join(process.cwd(), "help", lang, `${code}.md`), "utf-8");
}

const IN_REVISION = "/projects/p1/revisions/r1";

/** The screens whose signals are icons of zone. */
const ZONE_SCREENS = [
  "/portfolio/projects",
  "/portfolio/workload",
  `${IN_REVISION}/remaining`,
  `${IN_REVISION}/risks`,
] as const;

/** The screens that show the bolt of an origin risk. */
const BOLT_SCREENS = [`${IN_REVISION}/planning`, `${IN_REVISION}/estimate`] as const;

/** The code of the help of an address. */
function codeAt(address: string): string {
  const code = helpCodeAt(address);
  if (code === undefined) {
    throw new Error(`no help at ${address}`);
  }
  return code;
}

/** The files of the components that render Σ: each is a screen the list above must cover. */
function sigmaFiles(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      return sigmaFiles(file);
    }
    return entry.name.endsWith(".tsx") &&
      !entry.name.includes("test.") &&
      /<(ComputedAmount|ComputedTotal|ComputedMark)\b/.test(readFileSync(file, "utf-8"))
      ? [path.relative(process.cwd(), file)]
      : [];
  });
}

const GRIDS = [
  `${IN_REVISION}/planning`,
  `${IN_REVISION}/estimate`,
  `${IN_REVISION}/remaining`,
  `${IN_REVISION}/risks`,
  `${IN_REVISION}/actual-costs`,
  "/reference/resources",
];

/**
 * What renders Σ — the component, and the screens it lives on, by their address. One table, so
 * that a component has its screens and a screen has its renderer: the list of the screens is
 * derived from it (#5253).
 */
const SIGMA_RENDERERS: Readonly<Record<string, readonly string[]>> = {
  "src/components/costs/cost-totals.tsx": [`${IN_REVISION}/actual-costs`],
  "src/components/grid/computed-cell.tsx": GRIDS,
  "src/components/grid/header-cell.tsx": GRIDS,
  "src/components/portfolio/portfolio-value.tsx": ["/portfolio/projects", "/portfolio/cost-curve"],
  "src/components/portfolio/portfolio-views.tsx": ["/portfolio/performance", "/portfolio/risks"],
  "src/components/remaining/remaining-summary.tsx": [`${IN_REVISION}/remaining`],
  "src/components/risks/provision-totals.tsx": [`${IN_REVISION}/risks`],
  "src/components/risks/risk-coverage.tsx": [`${IN_REVISION}/risks`],
  "src/components/risks/risk-detail.tsx": [`${IN_REVISION}/risks`],
};

/** The screens that show Σ: those of the renderers above, each once. */
const SIGMA_SCREENS = [...new Set(Object.values(SIGMA_RENDERERS).flat())];

describe("the help names the marks of its screen", () => {
  it("lists every component that renders Σ, so that a new one asks for its help [US-3780]", () => {
    const found = sigmaFiles(path.join(process.cwd(), "src", "components"))
      .filter((file) => !/computed-(amount|mark)\.tsx$/.test(file))
      .sort();
    expect(found).toEqual(Object.keys(SIGMA_RENDERERS).sort());
  });

  it.each(SIGMA_SCREENS)("says what Σ marks at %s, in both languages [US-3780]", (address) => {
    const code = codeAt(address);
    expect(page("fr", code)).toContain("Σ marque une valeur calculée par le serveur");
    expect(page("en", code)).toContain("Σ marks a value computed by the server");
  });

  it.each(BOLT_SCREENS)("says what the bolt marks at %s [US-3780]", (address) => {
    const code = codeAt(address);
    expect(page("fr", code)).toContain("éclair");
    expect(page("en", code)).toContain("bolt");
  });

  it.each(ZONE_SCREENS)("names the icons of the zone at %s [US-3780]", (address) => {
    const code = codeAt(address);
    expect(page("fr", code)).toContain("un rond coché pour nominal, un triangle pour vigilance");
    expect(page("en", code)).toContain("a ticked circle for nominal, a triangle for watch");
  });
});
