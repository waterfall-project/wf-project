// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The help of the screens that bear a mark names it (US-3780, #3542): Σ on each screen that shows a
 * computed value, the bolt on the planning and the estimate, the icons of zone where a signal is an
 * icon. The code of each screen is the one the table of the functions gives its address
 * (`helpCodeAt`), never written by hand, and the files that render a mark are listed, so a screen
 * that gains one is a failure until its help names it.
 */
import { existsSync, readdirSync, readFileSync } from "node:fs";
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
  // The cost structure renders Σ here too (`Breakdown`), and its help does not name it: left out
  // until #5325 says whether the help or the screen changes. The pilot health and the workload
  // import this file but render no Σ (`ComputableValue`, not `ComputedAmount`).
  "src/components/portfolio/portfolio-views.tsx": ["/portfolio/performance", "/portfolio/risks"],
  "src/components/remaining/remaining-summary.tsx": [`${IN_REVISION}/remaining`],
  "src/components/risks/provision-totals.tsx": [`${IN_REVISION}/risks`],
  // `RiskCoverageSummary` on the risks and the remaining, `OccurredCost` on the portfolio risks.
  "src/components/risks/risk-coverage.tsx": [
    `${IN_REVISION}/risks`,
    `${IN_REVISION}/remaining`,
    "/portfolio/risks",
  ],
  "src/components/risks/risk-detail.tsx": [`${IN_REVISION}/risks`],
};

/** The page of a screen, by its address: the `page.tsx` of `src/app` whose folders match it. */
function pageOf(address: string): string {
  let directory = path.join(process.cwd(), "src", "app");
  for (const segment of address.split("/").filter((each) => each !== "")) {
    const next = readdirSync(directory, { withFileTypes: true }).find(
      (entry) =>
        entry.isDirectory() &&
        (entry.name === segment || (entry.name.startsWith("[") && !entry.name.includes("..."))),
    );
    if (next === undefined) {
      throw new Error(`no folder for ${segment} of ${address}`);
    }
    directory = path.join(directory, next.name);
  }
  return path.join(directory, "page.tsx");
}

/** The source a module specifier of a file names, when it is one of ours. */
function sourceOf(from: string, specifier: string): string | undefined {
  const base = specifier.startsWith("@/")
    ? path.join(process.cwd(), "src", specifier.slice(2))
    : specifier.startsWith(".")
      ? path.resolve(path.dirname(from), specifier)
      : undefined;
  return base === undefined
    ? undefined
    : [`${base}.tsx`, `${base}.ts`, path.join(base, "index.tsx")].find((file) => existsSync(file));
}

/** Whether a page reaches a source by its imports, however many modules they cross. */
function reaches(page: string, target: string): boolean {
  const seen = new Set<string>();
  const queue = [page];
  while (queue.length > 0) {
    const file = queue.pop();
    if (file === undefined || seen.has(file)) {
      continue;
    }
    seen.add(file);
    if (file === target) {
      return true;
    }
    for (const match of readFileSync(file, "utf-8").matchAll(
      /(?:from|import)\s*["']([^"']+)["']/g,
    )) {
      const next = sourceOf(file, match[1] ?? "");
      if (next !== undefined) {
        queue.push(next);
      }
    }
  }
  return false;
}

/** The screens that show Σ: those of the renderers above, each once. */
const SIGMA_SCREENS = [...new Set(Object.values(SIGMA_RENDERERS).flat())];

describe("the help names the marks of its screen", () => {
  it("lists every component that renders Σ, so that a new one asks for its help [US-3780]", () => {
    const found = sigmaFiles(path.join(process.cwd(), "src", "components"))
      .filter((file) => !/computed-(amount|mark)\.tsx$/.test(file))
      .sort();
    expect(found).toEqual(Object.keys(SIGMA_RENDERERS).sort());
  });

  it.each(
    Object.entries(SIGMA_RENDERERS).flatMap(([file, screens]) =>
      screens.map((screen) => [file, screen] as const),
    ),
  )("%s is imported, through the modules between, by the page of %s [US-3780]", (file, address) => {
    expect(reaches(pageOf(address), path.join(process.cwd(), file))).toBe(true);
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
