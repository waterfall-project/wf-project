// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The guard of the register of the keys (US-4340): a key is declared once, in `shortcuts.ts`, and
 * whoever tells it reads it there; a command shows the keys that press it, in its tooltip or at its
 * entry of a menu (`CommandTooltip`, `MenuCommand`), and the panel of the keys lists them from the
 * register. The sources are read by the parser of TypeScript, as the guard of the tooltips reads
 * them (`button-title-guard.test.ts`), so that a word of a comment is no key. It refuses:
 *
 * - a key written outside the register: a string with a modifier and its key (`"Control+Z"`,
 *   `"Alt+-"`), wherever it is; and any list of keys (`"Insert"`, `"Enter Space"`) given to the
 *   keys of a command or of a cell — a `keys` or `aria-keyshortcuts` attribute or property —,
 *   written in place or through a name bound in the nearest block that binds it;
 * - a control that tells its keys (`aria-keyshortcuts`) itself rather than through its tooltip,
 *   which shows them: only the cells of a grid, which bear no tooltip, and the trigger of a tooltip
 *   set it;
 * - an entry of the register no source reads: a key the panel would list for nothing.
 *
 * What it cannot see stays with the review: a key compared to `event.key` by a handler whose
 * command declares none — a handler is no declaration —, a list of keys built from a function of
 * another module, and keys given through the props a component receives.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import ts from "typescript";
import { describe, expect, it } from "vitest";

import { isNamedKey } from "./shortcut";
import { SHORTCUTS } from "./shortcuts";

const SOURCES = join(import.meta.dirname, "..", "..");

/** The register itself, the one place keys are written. */
const REGISTER = join("components", "commands", "shortcuts.ts");

/** The module that gives the cells of a grid their attributes, keys among them. */
const CELL_ATTRIBUTES = join("components", "grid", "cell-attributes.ts");

/** The elements that tell their keys themselves: the cells of a grid, the trigger of a tooltip. */
const TELLING = new Set(["TableCell", "TableHead", "TooltipTrigger"]);

/** What tells the keys of a command or of a cell. */
const KEY_NAMES = new Set(["keys", "aria-keyshortcuts"]);

/** A modifier and the key it goes with: a way of pressing, whatever else the string says. */
const CHORD = /\b(?:Control|Meta|Alt|Shift)\+/;

/** Whether a text is a list of keys as `aria-keyshortcuts` names them: `"Insert"`, `"Enter F2"`. */
function isKeyList(text: string): boolean {
  const ways = text.split(" ");
  return (
    text !== "" &&
    ways.every(
      (way) =>
        way !== "" &&
        way
          .split("+")
          .every(
            (key) => isNamedKey(key) || /^F([1-9]|1[0-2])$/.test(key) || /^[^\s+]$/u.test(key),
          ),
    )
  );
}

/** The strings written whole in a node: its literals, templates without a substitution included. */
function strings(node: ts.Node): string[] {
  const found: string[] = [];
  const visit = (child: ts.Node) => {
    if (ts.isStringLiteral(child) || ts.isNoSubstitutionTemplateLiteral(child)) {
      found.push(child.text);
    }
    ts.forEachChild(child, visit);
  };
  visit(node);
  return found;
}

/** Whether a node is a text written in a source: a string, or a part of a template. */
function isText(node: ts.Node): node is ts.StringLiteral | ts.TemplateLiteralLikeNode {
  return (
    ts.isStringLiteral(node) ||
    ts.isNoSubstitutionTemplateLiteral(node) ||
    ts.isTemplateHead(node) ||
    ts.isTemplateMiddle(node) ||
    ts.isTemplateTail(node)
  );
}

/** The expression a name is bound to in the nearest block, going up from a node, that binds it. */
function scoped(name: string, from: ts.Node): ts.Expression | undefined {
  for (let node = from.parent; ; node = node.parent) {
    if (ts.isBlock(node) || ts.isSourceFile(node) || ts.isModuleBlock(node)) {
      for (const statement of node.statements) {
        if (!ts.isVariableStatement(statement)) {
          continue;
        }
        const bound = statement.declarationList.declarations.find(
          (declaration) => ts.isIdentifier(declaration.name) && declaration.name.text === name,
        );
        if (bound?.initializer !== undefined) {
          return bound.initializer;
        }
      }
    }
    if (ts.isSourceFile(node)) {
      return undefined;
    }
  }
}

/** The expressions a value reads: itself, and what the names it reads are bound to. */
function reached(value: ts.Node): ts.Node[] {
  const bound: ts.Node[] = [value];
  const visit = (child: ts.Node) => {
    if (ts.isIdentifier(child)) {
      const value = scoped(child.text, child);
      if (value !== undefined && !bound.includes(value)) {
        bound.push(value);
      }
    }
    ts.forEachChild(child, visit);
  };
  visit(value);
  return bound;
}

/** The name of an attribute or of a property, as written. */
function nameOf(name: ts.Node | undefined): string | undefined {
  if (name === undefined) {
    return undefined;
  }
  return ts.isIdentifier(name) || ts.isStringLiteral(name) || ts.isJsxNamespacedName(name)
    ? name.getText().replace(/^["']|["']$/g, "")
    : undefined;
}

/** The tag of the element an attribute is written on. */
function tagOf(attribute: ts.JsxAttribute): string {
  const element = attribute.parent.parent;
  return element.tagName.getText();
}

/**
 * What an attribute or a property that tells keys does against the register: the keys it gives
 * written in place or through a name, and where it tells them.
 */
function toldFaults(
  node: ts.JsxAttribute | ts.PropertyAssignment,
  path: string,
  at: string,
): string[] {
  const told = nameOf(node.name);
  if (told === undefined || !KEY_NAMES.has(told) || node.initializer === undefined) {
    return [];
  }
  const given = reached(node.initializer)
    .flatMap(strings)
    .filter((text) => isKeyList(text) && !CHORD.test(text))
    .map((text) => `${at} gives the keys « ${text} » outside the register`);
  if (told !== "aria-keyshortcuts") {
    return given;
  }
  if (ts.isJsxAttribute(node)) {
    const tag = tagOf(node);
    return TELLING.has(tag)
      ? given
      : [...given, `${at} tells its keys on <${tag}> without its tooltip`];
  }
  return path === CELL_ATTRIBUTES
    ? given
    : [...given, `${at} tells keys outside the attributes of a cell`];
}

/**
 * What a source does against the register, by its path below `src/`: each fault, with its line.
 */
function faults(path: string, source: string): string[] {
  if (path === REGISTER) {
    return [];
  }
  const file = ts.createSourceFile(
    path,
    source,
    ts.ScriptTarget.Latest,
    true,
    path.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );
  const found: string[] = [];
  const at = (node: ts.Node) =>
    `${path}:${(file.getLineAndCharacterOfPosition(node.getStart()).line + 1).toString()}`;
  const visit = (node: ts.Node) => {
    if (isText(node) && CHORD.test(node.text)) {
      found.push(`${at(node)} writes the keys « ${node.text} » outside the register`);
    }
    if (ts.isJsxAttribute(node) || ts.isPropertyAssignment(node)) {
      found.push(...toldFaults(node, path, at(node)));
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return found;
}

/** The sources of the front that run, by their path below `src/`: tests and generated aside. */
function sources(): Map<string, string> {
  return new Map(
    readdirSync(SOURCES, { recursive: true, withFileTypes: true })
      .filter(
        (entry) =>
          entry.isFile() &&
          /\.tsx?$/.test(entry.name) &&
          !entry.name.includes(".test.") &&
          !entry.parentPath.includes(join("src", "api", "generated")) &&
          !entry.parentPath.includes(join("src", "test")),
      )
      .map((entry) => {
        const path = join(entry.parentPath, entry.name);
        return [relative(SOURCES, path), readFileSync(path, "utf8")] as const;
      }),
  );
}

/**
 * Whether a source reads an entry of the register: it imports the register and names the entry, as
 * a string (`shortcutKeys("undo")`, a table of the entries) or a property (`SHORTCUTS.undo`).
 */
function reads(id: string, source: string): boolean {
  return (
    /from "(?:@\/components\/commands|\.)\/shortcuts"/.test(source) &&
    new RegExp(`["']${id}["']|SHORTCUTS\\.${id}\\b`).test(source)
  );
}

describe("the reading of the sources by the guard of the keys [US-4340]", () => {
  it.each([
    ['<CommandTooltip label={l} help={h} keys="Shift+F2"><b /></CommandTooltip>', "writes"],
    ['<CommandTooltip label={l} help={h} keys="F1"><b /></CommandTooltip>', "gives"],
    ['const KEYS = "Insert";\nconst x = <MenuCommand keys={KEYS} />;', "gives"],
    ['const look = { keys: gesture === "up" ? "Insert" : undefined };', "gives"],
    [
      'const shortcuts = ["Enter Space"];\nconst x = <TableHead aria-keyshortcuts={shortcuts.join(" ")} />;',
      "gives",
    ],
    ['const x = <Button aria-keyshortcuts={shortcutKeys("undo")} />;', "without its tooltip"],
    ['const attributes = { "aria-keyshortcuts": shortcutKeys("copy") };', "outside the attributes"],
    ["const way = `Control+${key}`;", "writes"],
  ])("refuses %s", (source, fault) => {
    expect(faults(join("components", "x.tsx"), source)).toEqual([expect.stringContaining(fault)]);
  });

  it.each([
    '<CommandTooltip label={l} help={h} keys={shortcutKeys("details")}><b /></CommandTooltip>',
    'const keys = [shortcutKeys("unfoldRun")].join(" ");\nconst x = <TableCell aria-keyshortcuts={keys} />;',
    'if (event.key === "Insert" || event.key === "F2") {}',
    'const pointer = { keys: "[MouseRight]" };',
  ])("lets %s pass", (source) => {
    expect(faults(join("components", "x.tsx"), source)).toEqual([]);
  });

  it("lets the register write its keys, and the attributes of a cell tell them", () => {
    expect(faults(REGISTER, 'const undo = { keys: "Control+Z Meta+Z" };')).toEqual([]);
    expect(
      faults(CELL_ATTRIBUTES, 'const attributes = { "aria-keyshortcuts": shortcutKeys("copy") };'),
    ).toEqual([]);
  });
});

describe("the keys of the front [US-4340]", () => {
  const all = sources();

  it("are declared in the register alone, and shown by the tooltip or the menu of their command", () => {
    expect([...all].flatMap(([path, source]) => faults(path, source))).toEqual([]);
  });

  it("are each read by a source: the register lists no key for nothing", () => {
    const unread = Object.keys(SHORTCUTS).filter(
      (id) => ![...all].some(([path, source]) => path !== REGISTER && reads(id, source)),
    );
    expect(unread).toEqual([]);
  });
});
