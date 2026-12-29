// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The guard of the buttons of the header of a screen (US-4320, #5681): the header links to another
 * view by its declared list alone (`PageHeader.views`, `HEADER_VIEWS`), each an icon and a short
 * label of two words at most, in one order — the views linked, the Kanban, the workload and the
 * spending, then the imports and exports, last —; the commands of the object of the screen stay in
 * `actions`, where no link goes, nor a filter of the grid, which is in the bar of the grid. The
 * rule
 * is in `docs/dev/typescript.md`, « Les boutons de l'en-tête d'un écran ».
 *
 * The sources are read by the parser of TypeScript, as the guard of the tooltips of the commands
 * reads them (`button-title-guard.test.ts`): the `actions` given to `PageHeader`, or to a header of
 * a screen that hands them on (a component whose name ends in `Header`), written in place or bound
 * to a name in the block nearest the header, hold no link — `Link`, `<a>`, nor an element with an
 * `href`. What it cannot tell stays with the review: a link drawn by a component imported from
 * another module (the choice of the timelines, which are the screen itself).
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import ts from "typescript";
import { beforeAll, describe, expect, it } from "vitest";

import en from "../../../messages/en.json";
import fr from "../../../messages/fr.json";

import { HEADER_VIEWS, type HeaderViewKind, viewKeys } from "./header-views";

const SOURCES = join(import.meta.dirname, "..", "..");

/** Every component of the front: the `.tsx` files of `src/`, tests left out. */
function components(): string[] {
  return readdirSync(SOURCES, { recursive: true, withFileTypes: true })
    .filter(
      (entry) => entry.isFile() && entry.name.endsWith(".tsx") && !entry.name.includes(".test."),
    )
    .map((entry) => join(entry.parentPath, entry.name));
}

/** The expression a name is bound to by the nearest block above a node that binds it, if any. */
function bound(name: string, from: ts.Node): ts.Expression | undefined {
  for (let node: ts.Node = from.parent; ; node = node.parent) {
    if (ts.isBlock(node) || ts.isSourceFile(node)) {
      for (const statement of node.statements) {
        if (!ts.isVariableStatement(statement)) {
          continue;
        }
        for (const declaration of statement.declarationList.declarations) {
          if (ts.isIdentifier(declaration.name) && declaration.name.text === name) {
            return declaration.initializer;
          }
        }
      }
    }
    if (ts.isSourceFile(node)) {
      return undefined;
    }
  }
}

/** Whether a node holds a link: `Link`, `<a>`, or an element with an `href`. */
function holdsLink(node: ts.Node, file: ts.SourceFile): boolean {
  if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
    const tag = node.tagName.getText(file);
    if (
      tag === "Link" ||
      tag === "a" ||
      node.attributes.properties.some(
        (property) => ts.isJsxAttribute(property) && property.name.getText(file) === "href",
      )
    ) {
      return true;
    }
  }
  return ts.forEachChild(node, (child) => (holdsLink(child, file) ? true : undefined)) ?? false;
}

/** A source as the parser of TypeScript reads it, each node with its parent. */
function parsed(source: string, name = "source.tsx"): ts.SourceFile {
  return ts.createSourceFile(name, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
}

/** The headers of a source whose `actions` hold a link, each by its tag and its line. */
function linkedActions(file: ts.SourceFile): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const tag = node.tagName.getText(file);
      const actions = node.attributes.properties.find(
        (property): property is ts.JsxAttribute =>
          ts.isJsxAttribute(property) && property.name.getText(file) === "actions",
      )?.initializer;
      if (tag.endsWith("Header") && actions !== undefined) {
        const expression =
          ts.isJsxExpression(actions) && actions.expression !== undefined
            ? actions.expression
            : actions;
        const named = ts.isIdentifier(expression) ? bound(expression.text, node) : undefined;
        if (holdsLink(expression, file) || (named !== undefined && holdsLink(named, file))) {
          const line = file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1;
          found.push(`${tag}:${line.toString()}`);
        }
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return found;
}

/** The words of a label: a slash between two verbs is no word (« Importer / Exporter »). */
function words(label: string): string[] {
  return label.split(/\s+/).filter((word) => word !== "" && word !== "/");
}

const KINDS = Object.keys(HEADER_VIEWS) as HeaderViewKind[];

describe("the buttons of the header of a screen (US-4320)", () => {
  let files: ts.SourceFile[];

  // Every component is read and parsed once, on a budget of its own (#6942, the remedy of #6111 in
  // `shortcuts-guard.test.ts`): a single test did all of it within the default 5 s, exceeded under
  // coverage in the merge queue (run 52572087861). Measured on a developer's machine, the file
  // alone, 421 components: the read 5 ms, the parse 285 to 305 ms, the walk left to the test 111 to
  // 118 ms. Under coverage, in the full tier: 1.3 s for the file, hook and tests, imports left out.
  beforeAll(() => {
    files = components().map((path) => parsed(readFileSync(path, "utf-8"), path));
  }, 60_000);

  it("link to another view by the views of the header alone, never by a link among its commands [US-4320] [US-5830]", () => {
    const linked = files
      .map((file): [string, string[]] => [relative(SOURCES, file.fileName), linkedActions(file)])
      .filter(([, headers]) => headers.length > 0);
    expect(linked).toEqual([]);
  });

  it.each([
    ["fr", fr],
    ["en", en],
  ] as const)("bear in %s a short label of two words at most [US-4320]", (_, catalogue) => {
    for (const kind of KINDS) {
      const { short } = viewKeys(kind);
      const [command] = short.split(".") as [keyof typeof catalogue.commands];
      const label = (catalogue.commands[command] as { readonly short?: string }).short ?? "";
      expect(words(label).length, kind).toBeGreaterThan(0);
      expect(words(label).length, `${kind}: ${label}`).toBeLessThanOrEqual(2);
    }
  });

  it("are in one order: the Kanban, the workload, the spending, and the imports and exports last [US-4320]", () => {
    expect(KINDS.slice(0, 3)).toEqual(["kanban", "workload", "spending"]);
    expect(KINDS.at(-1)).toBe("exchanges");
  });

  it("finds a link among the commands of a header, whatever draws it", () => {
    for (const header of [
      "<PageHeader title={x} actions={<Link href={y}>z</Link>} />",
      "<PageHeader title={x} actions={<><Button /><a href={y}>z</a></>} />",
      "<RemainingHeader actions={<CommandTooltip label={x} help={y}><Link href={y} /></CommandTooltip>} />",
      "<PageHeader title={x} actions={<Item href={y} />} />",
      "function H() { const commands = <Link href={y} />; return <PageHeader title={x} actions={commands} />; }",
    ]) {
      expect(linkedActions(parsed(header)), header).toHaveLength(1);
    }
  });

  it("finds none among commands that act, in the views, or in another block", () => {
    for (const header of [
      "<PageHeader title={x} actions={<Button onClick={go}>z</Button>} />",
      "<PageHeader title={x} views={{ kanban: y }} />",
      "<PageHeader title={x} actions={<RevisionCommands revision={r} />} />",
      "<Card actions={<Link href={y} />} />",
      "function a() { const commands = <Link href={y} />; return commands; }\nfunction b() { const commands = <Button />; return <PageHeader title={x} actions={commands} />; }",
      "// <PageHeader actions={<Link href={y} />} />\nconst a = 1;",
    ]) {
      expect(linkedActions(parsed(header)), header).toEqual([]);
    }
  });
});
