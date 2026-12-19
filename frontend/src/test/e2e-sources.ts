// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The sources of the paths of `e2e/`, read by the parser of TypeScript for the guards that judge
 * what the paths declare (US-3440: the skips; US-4740: the functions they cite). A source is
 * parsed, never matched by an expression: a `test.skip` in a comment or in a string is none.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import ts from "typescript";

const FRONT = join(import.meta.dirname, "..", "..");

/** A source of `e2e/`: its path from the front, and its parsed tree. */
export interface E2eSource {
  readonly path: string;
  readonly tree: ts.SourceFile;
}

/** Parse the text of a source as the path `path` would be. */
export function parseSource(path: string, text: string): E2eSource {
  return { path, tree: ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true) };
}

/** Every source of `e2e/**` (`.ts` and `.tsx`), the unit tests of its tools left out. */
export function e2eSources(): E2eSource[] {
  const root = join(FRONT, "e2e");
  return readdirSync(root, { recursive: true, withFileTypes: true })
    .filter(
      (entry) =>
        entry.isFile() &&
        /\.tsx?$/.test(entry.name) &&
        !entry.name.includes(".test.") &&
        !entry.parentPath.includes("node_modules"),
    )
    .map((entry) => join(entry.parentPath, entry.name))
    .sort()
    .map((file) => parseSource(relative(FRONT, file), readFileSync(file, "utf8")));
}

/** Visit a node and everything under it, depth first. */
export function visit(node: ts.Node, each: (node: ts.Node) => void): void {
  each(node);
  ts.forEachChild(node, (child) => {
    visit(child, each);
  });
}

/** The line, from 1, a node starts on. */
export function lineOf(source: E2eSource, node: ts.Node): number {
  return source.tree.getLineAndCharacterOfPosition(node.getStart(source.tree)).line + 1;
}

/** An expression without the parentheses around it. */
export function bare(node: ts.Expression): ts.Expression {
  return ts.isParenthesizedExpression(node) ? bare(node.expression) : node;
}

/** The names of an access chain, `test.describe.skip` as ["test", "describe", "skip"], or none. */
export function chain(node: ts.Expression): string[] | undefined {
  if (ts.isIdentifier(node)) {
    return [node.text];
  }
  if (ts.isPropertyAccessExpression(node)) {
    const head = chain(node.expression);
    return head === undefined ? undefined : [...head, node.name.text];
  }
  return undefined;
}
