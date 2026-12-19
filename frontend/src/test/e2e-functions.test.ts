// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The functions of WF-INTF-0010-A that the paths against the service play (US-4740, #5072): each
 * of the sixteen — FBS-4.1 to FBS-4.9, FLX-01 to FLX-07 — is cited by a path played against the
 * service. The sources of `e2e/**` are read by the parser of TypeScript (`e2e-sources.ts`), as the
 * guard of the skips reads them; the titles are read, not a list of paths.
 *
 * - A path is played against the service when it is in a file of `e2e/service/`, or tagged
 *   `@shared` — in its title, the title of a group around it, or their `tag` —, and no
 *   `test.skip(inService, …)` of its body, of a group around it or of its file holds it to the fake
 *   back.
 * - A path cites a function by its code between parentheses in its title, several separated by a
 *   comma, with or without a space, `(FLX-01, FLX-02)`, beside `[WF-INTF-0010-A]`: a code written
 *   otherwise in the title, or a title that cites a function without the requirement, cites
 *   nothing.
 */
import ts from "typescript";
import { describe, expect, it } from "vitest";

import { bare, chain, type E2eSource, e2eSources, lineOf, parseSource } from "./e2e-sources";

/** The sixteen functions of the Vérif of WF-INTF-0010-A, in the order of the specification. */
export const FUNCTIONS: readonly string[] = [
  ...Array.from({ length: 9 }, (_, i) => `FBS-4.${String(i + 1)}`),
  ...Array.from({ length: 7 }, (_, i) => `FLX-0${String(i + 1)}`),
];

const REQUIREMENT = "[WF-INTF-0010-A]";
const CODE = String.raw`(?:FBS-4\.[1-9]|FLX-0[1-7])`;
/** A group of codes between parentheses: `(FBS-4.6)`, `(FLX-01, FLX-02)`. */
const CITATION = new RegExp(String.raw`\((${CODE}(?:,\s*${CODE})*)\)`, "g");
/** The files the project `service` of Playwright plays whole (`playwright.config.ts`). */
const SERVICE_FILE = /^e2e\/service\/.+\.spec\.ts$/;

/** A path of a source: where it is, its title, and whether it is played against the service. */
export interface E2ePath {
  readonly path: string;
  readonly line: number;
  readonly title: string;
  readonly inService: boolean;
}

/** The text of a title: a string, the fixed parts of a template, or a concatenation of them. */
function textOf(node: ts.Expression | undefined): string {
  if (node === undefined) {
    return "";
  }
  const title = bare(node);
  if (ts.isStringLiteralLike(title)) {
    return title.text;
  }
  if (ts.isTemplateExpression(title)) {
    return [title.head.text, ...title.templateSpans.map((span) => span.literal.text)].join("");
  }
  if (ts.isBinaryExpression(title) && title.operatorToken.kind === ts.SyntaxKind.PlusToken) {
    return textOf(title.left) + textOf(title.right);
  }
  return "";
}

/** The tags of the details of a path or a group, `{ tag: "@shared" }` or a list of them. */
function tagsOf(details: ts.Expression | undefined): string[] {
  if (details === undefined || !ts.isObjectLiteralExpression(details)) {
    return [];
  }
  return details.properties.flatMap((property) => {
    if (!ts.isPropertyAssignment(property) || property.name.getText() !== "tag") {
      return [];
    }
    const value = property.initializer;
    return ts.isArrayLiteralExpression(value) ? value.elements.map(textOf) : [textOf(value)];
  });
}

/** What a call of `test` declares: a path, a group of paths, or neither. */
function kindOf(node: ts.Node): "path" | "group" | undefined {
  if (!ts.isCallExpression(node)) {
    return undefined;
  }
  const names = chain(node.expression);
  if (names?.length === 1 && names[0] === "test") {
    return "path";
  }
  const group = names?.[0] === "test" && names[1] === "describe";
  return group && textOf(node.arguments[0]) !== "" ? "group" : undefined;
}

/** Whether a skip is taken whenever the paths are played against the service. */
function alwaysInService(condition: ts.Expression): boolean {
  const expression = bare(condition);
  if (expression.getText() === "inService") {
    return true;
  }
  return (
    ts.isBinaryExpression(expression) &&
    expression.operatorToken.kind === ts.SyntaxKind.BarBarToken &&
    (alwaysInService(expression.left) || alwaysInService(expression.right))
  );
}

/** Whether a scope — a file, a group, a path — skips its paths in service, its inner ones aside. */
function skipsInService(scope: ts.Node): boolean {
  let found = false;
  const look = (node: ts.Node): void => {
    if (found || (node !== scope && kindOf(node) !== undefined)) {
      return;
    }
    if (ts.isCallExpression(node) && chain(node.expression)?.join(".") === "test.skip") {
      const [condition] = node.arguments;
      found = condition !== undefined && alwaysInService(condition);
    }
    ts.forEachChild(node, look);
  };
  look(scope);
  return found;
}

/** The paths of a source, each with whether it is played against the service. */
export function pathsOf(source: E2eSource): E2ePath[] {
  if (!source.path.endsWith(".spec.ts")) {
    return [];
  }
  const paths: E2ePath[] = [];
  const service = SERVICE_FILE.test(source.path);
  const walk = (node: ts.Node, shared: boolean, skipped: boolean): void => {
    const kind = kindOf(node);
    if (kind !== undefined && ts.isCallExpression(node)) {
      const [title, details] = node.arguments;
      const tagged =
        shared || [textOf(title), ...tagsOf(details)].some((t) => t.includes("@shared"));
      const held = skipped || skipsInService(node);
      if (kind === "path") {
        paths.push({
          path: source.path,
          line: lineOf(source, node),
          title: textOf(title),
          inService: (service || tagged) && !held,
        });
        return;
      }
      ts.forEachChild(node, (child) => {
        walk(child, tagged, held);
      });
      return;
    }
    ts.forEachChild(node, (child) => {
      walk(child, shared, skipped);
    });
  };
  walk(source.tree, false, skipsInService(source.tree));
  return paths;
}

/** The functions a title cites between parentheses, whether or not it cites the requirement. */
export function codesOf(title: string): string[] {
  return [...title.matchAll(CITATION)].flatMap((group) => (group[1] ?? "").split(/,\s*/));
}

/** The functions of WF-INTF-0010-A that no path played against the service cites. */
export function uncited(sources: readonly E2eSource[]): string[] {
  const cited = new Set(
    sources
      .flatMap(pathsOf)
      .filter((p) => p.inService && p.title.includes(REQUIREMENT))
      .flatMap((p) => codesOf(p.title)),
  );
  return FUNCTIONS.filter((code) => !cited.has(code));
}

/** The paths whose title cites a function without the requirement: `path:line`. */
export function withoutRequirement(sources: readonly E2eSource[]): string[] {
  return sources
    .flatMap(pathsOf)
    .filter((p) => codesOf(p.title).length > 0 && !p.title.includes(REQUIREMENT))
    .map((p) => `${p.path}:${String(p.line)}`);
}

/** A source written for the trials, `e2e/trial.spec.ts` unless another path is given. */
const trial = (lines: readonly string[], path = "e2e/trial.spec.ts") =>
  parseSource(path, lines.join("\n"));

describe("the functions of WF-INTF-0010-A played against the service [US-4740]", () => {
  it("has each of the sixteen functions cited by a path played against the service [WF-INTF-0010-A]", () => {
    const sources = e2eSources();
    expect(sources.length).toBeGreaterThan(50);
    expect(uncited(sources), "the functions no path against the service cites").toEqual([]);
    expect(withoutRequirement(sources), "cites a function without [WF-INTF-0010-A]").toEqual([]);
  });

  it("names each function no path cites [US-4740]", () => {
    const source = trial(
      ['test("plays two (FBS-4.1, FLX-02) [WF-INTF-0010-A]", () => {});'],
      "e2e/service/trial.spec.ts",
    );
    const absent = uncited([source]);
    expect(absent).toHaveLength(14);
    expect(absent).not.toContain("FBS-4.1");
    expect(absent).not.toContain("FLX-02");
    expect(absent).toContain("FBS-4.2");
    expect(absent).toContain("FLX-07");
  });

  it("counts a path of `e2e/service/` and one tagged `@shared` — in its title, its group or its tag —, never one of the fake back alone [US-4740]", () => {
    const counted = (lines: readonly string[], path?: string) =>
      !uncited([trial(lines, path)]).includes("FBS-4.3");
    const cites = "(FBS-4.3) [WF-INTF-0010-A]";
    expect(counted([`test("plans ${cites}", () => {});`], "e2e/service/trial.spec.ts")).toBe(true);
    expect(counted([`test("plans @shared ${cites}", () => {});`])).toBe(true);
    expect(
      counted([`test.describe("@shared", () => { test("plans ${cites}", () => {}); });`]),
    ).toBe(true);
    expect(counted([`test("plans ${cites}", { tag: ["@shared"] }, () => {});`])).toBe(true);
    // The fake back alone: no tag, outside `e2e/service/`, or a skip in service.
    expect(counted([`test("plans ${cites}", () => {});`])).toBe(false);
    expect(
      counted(
        [`test("plans ${cites}", () => { test.skip(inService, "fake back"); });`],
        "e2e/service/trial.spec.ts",
      ),
    ).toBe(false);
    // A file that is not a `.spec.ts` is not read, even in `e2e/service/` and tagged.
    expect(counted([`test("plans @shared ${cites}", () => {});`], "e2e/service/trial.ts")).toBe(
      false,
    );
    expect(
      counted([`test("plans @shared ${cites}", () => { test.skip(inService, "fake back"); });`]),
    ).toBe(false);
    expect(
      counted([
        `test.describe("@shared", () => { test.skip(inService || x, "a"); test("plans ${cites}", () => {}); });`,
      ]),
    ).toBe(false);
    expect(
      counted([`test.skip(inService, "a");`, `test("plans @shared ${cites}", () => {});`]),
    ).toBe(false);
    // Held to the service only, or skipped in another path: played against the service.
    expect(
      counted([
        `test("plans @shared ${cites}", () => { test.skip(!inService, "service"); });`,
        `test("other @shared", () => { test.skip(inService, "fake back"); });`,
      ]),
    ).toBe(true);
  });

  it("reads a citation between parentheses beside the requirement, and nothing else [US-4740]", () => {
    const service = "e2e/service/trial.spec.ts";
    expect(
      uncited([trial(['test("FBS-4.4 and FLX-03 [WF-INTF-0010-A]", () => {});'], service)]),
    ).toEqual(FUNCTIONS);
    expect(
      uncited([trial(['test("prices (FBS-4.4) [WF-QUA-0050-A]", () => {});'], service)]),
    ).toContain("FBS-4.4");
    expect(
      uncited([trial(['test("prices (FBS-4.40) [WF-INTF-0010-A]", () => {});'], service)]),
    ).toContain("FBS-4.4");
    expect(
      uncited([trial(['test("plans (FBS-4.1,FBS-4.2) [WF-INTF-0010-A]", () => {});'], service)]),
    ).not.toEqual(expect.arrayContaining(["FBS-4.1", "FBS-4.2"]));
    expect(codesOf("(FBS-4.1,FBS-4.2) and (FLX-01,  FLX-02)")).toEqual([
      "FBS-4.1",
      "FBS-4.2",
      "FLX-01",
      "FLX-02",
    ]);
    const unrequired = trial(['test("a", () => {});', 'test("prices (FBS-4.4)", () => {});']);
    expect(withoutRequirement([unrequired])).toEqual(["e2e/trial.spec.ts:2"]);
  });
});
