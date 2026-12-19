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
 * - a handler that compares the key pressed to a key of the register written in place — an
 *   `event.key` or `event.code` compared to a string, a case of a `switch` on it, a list or a table
 *   it is looked up in —, rather than asking the register (`pressesKey`), so that the key the
 *   register declares is the key the handler takes; the keys a widget takes of its own, which no
 *   command declares, are listed below with their reason (`WIDGET_KEYS`);
 * - an entry of the register no source reads — as the keys of a control (`shortcutKeys`), as the
 *   keys of a handler (`pressedKeys`, `pressesKey`), as `SHORTCUTS.x`, or as the value of a table
 *   typed by `ShortcutId` —: a key the panel would list for nothing;
 * - an entry a handler takes that no control shows, but those no command bears (`UNBORNE`): a
 *   command mounted without the keys of its handler.
 *
 * What it cannot see stays with the review: the modifiers a handler asks, which it judges itself
 * (Ctrl or Cmd, Shift that a layout asks, AltGr); a key compared to a name bound elsewhere than to
 * a string, a list or a table (a parameter, a function of another module); keys given through the
 * props a component receives; a table typed by `ShortcutId` read by a handler only, which counts as
 * shown.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import ts from "typescript";
import { beforeAll, describe, expect, it } from "vitest";

import { isNamedKey } from "./shortcut";
import { listedShortcuts, screensAt } from "../shell/shortcuts-screens";
import {
  characterOfCode,
  pressedKeys,
  SHORTCUTS,
  type Shortcut,
  type ShortcutId,
  type ShortcutScreen,
} from "./shortcuts";

const SOURCES = join(import.meta.dirname, "..", "..");

/** The register itself, the one place keys are written. */
const REGISTER = join("components", "commands", "shortcuts.ts");

/** The module that gives the cells of a grid their attributes, keys among them. */
const CELL_ATTRIBUTES = join("components", "grid", "cell-attributes.ts");

/** The elements that tell their keys themselves: the cells of a grid, the trigger of a tooltip. */
const TELLING = new Set(["TableCell", "TableHead", "TooltipTrigger"]);

/**
 * The frame of a frieze, the one stop of the keyboard over its items, which has no command of its
 * own to carry a tooltip: it tells the keys it takes itself (Space, Ctrl+A; `timeline-chart.tsx`).
 * The task tree likewise, the one stop over its tasks, which selects them (Space, Shift and an
 * arrow; `task-tree.tsx`, US-4630). Each by its file, its element and the attribute that marks it.
 */
const TELLING_FRAME = join("components", "gantt", "timeline-chart.tsx");
const TELLING_TREE = join("components", "tree", "task-tree.tsx");
const TELLING_FRAMES: ReadonlyMap<string, { readonly tag: string; readonly mark: string }> =
  new Map([
    [TELLING_FRAME, { tag: "div", mark: "data-timeline" }],
    [TELLING_TREE, { tag: "ul", mark: "data-tree" }],
  ]);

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

/**
 * Whether an attribute is on a frame that tells its keys: the element of its file bearing its mark
 * too — `data-timeline` on the frame of a frieze, `data-tree` on the task tree.
 */
function isFrame(attribute: ts.JsxAttribute, path: string): boolean {
  const frame = TELLING_FRAMES.get(path);
  if (tagOf(attribute) !== frame?.tag) {
    return false;
  }
  return attribute.parent.parent.attributes.properties.some(
    (sibling) => ts.isJsxAttribute(sibling) && nameOf(sibling.name) === frame.mark,
  );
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
    return TELLING.has(tag) || isFrame(node, path)
      ? given
      : [...given, `${at} tells its keys on <${tag}> without its tooltip`];
  }
  return path === CELL_ATTRIBUTES
    ? given
    : [...given, `${at} tells keys outside the attributes of a cell`];
}

/**
 * The keys a widget takes of its own, by its source: none is a command, and the register lists
 * none of them as such, though the register names the same key for a command elsewhere.
 */
const WIDGET_KEYS: ReadonlyMap<string, readonly string[]> = new Map([
  // The Enter that ends a composition validates nothing; Tab tells which way the entry validated
  // by the register's keys (`validateEntry`) goes; Space opens a list, as the browser's does.
  [join("components", "grid", "cell-editor.tsx"), ["Enter", "Tab", " "]],
  // Enter follows the link a cell holds, as a click would; Space does not scroll the page.
  [join("components", "grid", "grid-keyboard.ts"), ["Enter", " "]],
  // The arrows go into a folded run and out of it, as they move the cursor of the grid (`moved`).
  [join("components", "grid", "folded-runs.tsx"), ["ArrowDown", "ArrowUp"]],
  // A field validates by Enter, a popover or a pane closes by Escape, a list moves by Tab.
  [join("components", "grid", "picker-editor.tsx"), ["Enter", "Tab"]],
  [join("components", "grid", "period-filter.tsx"), ["Enter"]],
  [join("components", "grid", "range-filter.tsx"), ["Enter"]],
  [join("components", "grid", "details-pane.tsx"), ["Escape"]],
  [join("components", "grid", "selection-bar.tsx"), ["Escape"]],
  [join("components", "reference", "entry-picker.tsx"), ["Escape", "Enter", "Tab"]],
  [join("components", "markdown", "link-form.tsx"), ["Escape", "Enter"]],
  [join("components", "remaining", "kanban-card.tsx"), ["Escape", "Enter", " "]],
  // Space presses a tab, as the browser's button does.
  [join("components", "ui", "tab-list.tsx"), [" "]],
  // The arrows, Home and End walk the options of a list, the radios of a menu, as the patterns of
  // WAI-ARIA do. The bars of a chronology do the same, in `GESTURE_KEYS`: only where its keys go.
  [join("components", "admin", "user-cells.tsx"), ["ArrowDown", "ArrowUp", "Home", "End"]],
  [
    join("components", "grid", "check-menu.tsx"),
    ["ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft"],
  ],
  [join("components", "projects", "contributor-search.tsx"), ["ArrowDown", "ArrowUp"]],
]);

/**
 * The keys a widget takes of its own only in the functions that handle its gesture, by source: the
 * bars of a chronology walk by the arrows, Home and End, as WAI-ARIA's patterns do, Escape drops a
 * bar dragged, and Alt with Up or Down moves a bar to another lane. The rest of the file takes
 * none.
 */
const GESTURE_KEYS: ReadonlyMap<
  string,
  { readonly keys: readonly string[]; readonly within: readonly string[] }
> = new Map([
  [
    join("components", "gantt", "timeline-chart.tsx"),
    {
      keys: ["Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"],
      within: ["onKeyDown", "moveByKey"],
    },
  ],
]);

/** Whether a node is written in a function or a constant of one of the names. */
function writtenIn(node: ts.Node, names: readonly string[]): boolean {
  let up = node;
  while (!ts.isSourceFile(up)) {
    up = up.parent;
    if (
      (ts.isVariableDeclaration(up) || ts.isFunctionDeclaration(up)) &&
      up.name !== undefined &&
      ts.isIdentifier(up.name) &&
      names.includes(up.name.text)
    ) {
      return true;
    }
  }
  return false;
}

/** A key as a handler compares it: a letter whatever its case, a place by its character. */
function asPressed(text: string): string {
  const placed = characterOfCode(text) ?? text;
  return placed.length === 1 ? placed.toLowerCase() : placed;
}

/** The keys of the register as a handler compares them, the twins of its signs included. */
const REGISTERED: ReadonlySet<string> = new Set(
  (Object.keys(SHORTCUTS) as ShortcutId[])
    .flatMap((id) => pressedKeys(id))
    .flatMap((key) => [key, ...(key === "+" ? ["="] : key === "-" ? ["_"] : [])])
    .map(asPressed),
);

/** Whether a node is the key of an event: `event.key`, `x.code`, `event.key.toLowerCase()`. */
function isEventKey(node: ts.Node): boolean {
  if (ts.isParenthesizedExpression(node)) {
    return isEventKey(node.expression);
  }
  if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)) {
    return (
      ["toLowerCase", "toUpperCase"].includes(node.expression.name.text) &&
      isEventKey(node.expression.expression)
    );
  }
  return ts.isPropertyAccessExpression(node) && ["key", "code"].includes(node.name.text);
}

/** The expression a node stands for: itself, or what the name it is is bound to. */
function boundOf(node: ts.Expression): ts.Expression {
  return ts.isIdentifier(node) ? (scoped(node.text, node) ?? node) : node;
}

/** The keys a list or a table a key is looked up in names: its strings, or its properties. */
function namedIn(node: ts.Expression): ts.Node[] {
  const bound = boundOf(node);
  if (ts.isArrayLiteralExpression(bound)) {
    return bound.elements.filter((element) => ts.isStringLiteral(element));
  }
  if (ts.isObjectLiteralExpression(bound)) {
    return bound.properties.flatMap((property) =>
      property.name === undefined ? [] : [property.name],
    );
  }
  return [];
}

/** The operators that compare two values. */
const EQUALITIES: ReadonlySet<ts.SyntaxKind> = new Set([
  ts.SyntaxKind.EqualsEqualsEqualsToken,
  ts.SyntaxKind.ExclamationEqualsEqualsToken,
  ts.SyntaxKind.EqualsEqualsToken,
  ts.SyntaxKind.ExclamationEqualsToken,
]);

/** The keys a comparison or an `in` holds the key of an event to: a string, a table's names. */
function binaryKeys(node: ts.BinaryExpression): ts.Node[] {
  const kind = node.operatorToken.kind;
  if (EQUALITIES.has(kind)) {
    const other = isEventKey(node.left) ? node.right : isEventKey(node.right) ? node.left : null;
    return other !== null && ts.isStringLiteral(other) ? [other] : [];
  }
  return kind === ts.SyntaxKind.InKeyword && isEventKey(node.left) ? namedIn(node.right) : [];
}

/** Whether a node looks the key of an event up in a list: `KEYS.includes(event.key)`. */
function looksUp(node: ts.Node): node is ts.CallExpression & {
  readonly expression: ts.PropertyAccessExpression;
} {
  return (
    ts.isCallExpression(node) &&
    ts.isPropertyAccessExpression(node.expression) &&
    node.expression.name.text === "includes" &&
    node.arguments.some(isEventKey)
  );
}

/** The keys a node compares the key of an event to, written in place: the nodes that write them. */
function comparedKeys(node: ts.Node): ts.Node[] {
  if (ts.isBinaryExpression(node)) {
    return binaryKeys(node);
  }
  if (ts.isCaseClause(node) && ts.isSwitchStatement(node.parent.parent)) {
    return isEventKey(node.parent.parent.expression) && ts.isStringLiteral(node.expression)
      ? [node.expression]
      : [];
  }
  if (ts.isElementAccessExpression(node) && isEventKey(node.argumentExpression)) {
    return namedIn(node.expression);
  }
  return looksUp(node) ? namedIn(node.expression.expression) : [];
}

/** The text of a node that writes a key: a string, or the name of a property. */
function keyText(node: ts.Node): string | undefined {
  return ts.isStringLiteral(node) || ts.isIdentifier(node) ? node.text : undefined;
}

/** What a node of a handler does against the register: the keys of the register it writes. */
function handledFaults(node: ts.Node, path: string, at: (node: ts.Node) => string): string[] {
  const gesture = GESTURE_KEYS.get(path);
  const own = [
    ...(WIDGET_KEYS.get(path) ?? []),
    ...(gesture !== undefined && writtenIn(node, gesture.within) ? gesture.keys : []),
  ];
  return comparedKeys(node).flatMap((written) => {
    const text = keyText(written);
    return text === undefined || own.includes(text) || !REGISTERED.has(asPressed(text))
      ? []
      : [`${at(written)} takes the key « ${text} » outside the register`];
  });
}

/** The syntax trees already parsed, by source text: each source is parsed once for all readings. */
const PARSED = new Map<string, ts.SourceFile>();

/** The syntax tree of a source, parsed the first time it is asked for. */
function parsed(path: string, source: string): ts.SourceFile {
  const key = `${path}\0${source}`;
  let file = PARSED.get(key);
  if (file === undefined) {
    file = ts.createSourceFile(
      path,
      source,
      ts.ScriptTarget.Latest,
      true,
      path.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
    );
    PARSED.set(key, file);
  }
  return file;
}

/**
 * What a source does against the register, by its path below `src/`: each fault, with its line.
 */
function faults(path: string, source: string): string[] {
  if (path === REGISTER) {
    return [];
  }
  const file = parsed(path, source);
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
    found.push(...handledFaults(node, path, at));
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

/** How the sources read the entries of the register: those shown, those pressed, all read. */
interface Readings {
  readonly shown: Set<string>;
  readonly pressed: Set<string>;
  readonly read: Set<string>;
}

/** The names of the entries a node writes: the strings in it that are entries of the register. */
function entriesIn(node: ts.Node): string[] {
  return strings(node).filter((text) => Object.hasOwn(SHORTCUTS, text));
}

/**
 * How sources read the entries of the register, by the parser: the arguments of `shortcutKeys`,
 * `SHORTCUTS.x` and the values of a table typed by `ShortcutId` show an entry; the first argument
 * of `pressedKeys` and `pressesKey` presses it. A string elsewhere, the name of a gesture that is
 * also that of an entry, reads nothing.
 */
function readings(all: ReadonlyMap<string, string>): Readings {
  const known = READINGS.get(all);
  if (known !== undefined) {
    return known;
  }
  const found: Readings = { shown: new Set(), pressed: new Set(), read: new Set() };
  const add = (into: Set<string>, ids: readonly string[]) => {
    for (const id of ids) {
      into.add(id);
      found.read.add(id);
    }
  };
  for (const [path, source] of all) {
    if (path === REGISTER) {
      continue;
    }
    const file = parsed(path, source);
    const visit = (node: ts.Node) => {
      if (ts.isCallExpression(node) && ts.isIdentifier(node.expression)) {
        const callee = node.expression.text;
        if (callee === "shortcutKeys") {
          add(found.shown, node.arguments.flatMap(entriesIn));
        } else if (["pressedKeys", "pressesKey"].includes(callee) && node.arguments[0]) {
          add(found.pressed, entriesIn(node.arguments[0]));
        }
      }
      if (
        ts.isPropertyAccessExpression(node) &&
        ts.isIdentifier(node.expression) &&
        node.expression.text === "SHORTCUTS"
      ) {
        add(
          found.shown,
          [node.name.text].filter((id) => Object.hasOwn(SHORTCUTS, id)),
        );
      }
      if (
        ts.isVariableDeclaration(node) &&
        node.initializer !== undefined &&
        node.type?.getText().includes("ShortcutId") === true
      ) {
        add(found.shown, tableValues(node.initializer).flatMap(entriesIn));
      }
      ts.forEachChild(node, visit);
    };
    visit(file);
  }
  READINGS.set(all, found);
  return found;
}

/** The readings already made, by the sources they read. */
const READINGS = new WeakMap<ReadonlyMap<string, string>, Readings>();

/** The values of a table: those of its properties, or the elements of a list, its pairs' too. */
function tableValues(table: ts.Expression): ts.Node[] {
  if (ts.isObjectLiteralExpression(table)) {
    return table.properties.flatMap((property) =>
      ts.isPropertyAssignment(property) ? [property.initializer] : [],
    );
  }
  return ts.isArrayLiteralExpression(table) ? [...table.elements] : [];
}

/**
 * The entries no command bears, which a handler takes and the panel alone tells: moving in a grid,
 * entering a cell, validating or abandoning an entry.
 */
const UNBORNE: ReadonlySet<string> = new Set([
  "moveCell",
  "movePage",
  "moveRowEnds",
  "moveGridEnds",
  "enterCell",
  "validateEntry",
  "cancelEntry",
]);

/** The entries of the register no source reads. */
function unread(all: ReadonlyMap<string, string>): string[] {
  const { read } = readings(all);
  return Object.keys(SHORTCUTS).filter((id) => !read.has(id));
}

/** The entries a handler takes that no control shows, those no command bears aside. */
function unshown(all: ReadonlyMap<string, string>): string[] {
  const { shown, pressed } = readings(all);
  return [...pressed].filter((id) => !shown.has(id) && !UNBORNE.has(id)).sort();
}

/** An address where each screen of the register is shown, which the panel lists the keys of. */
const ADDRESS_OF: Readonly<Record<ShortcutScreen, string>> = {
  everywhere: "/account",
  grids: "/reference/costs",
  planning: "/projects/p/revisions/r/planning",
  estimate: "/projects/p/revisions/r/estimate",
  remaining: "/projects/p/revisions/r/remaining",
  timelines: "/projects/p/revisions/r/timelines",
  taskTree: "/projects/p/revisions/r/task-tree",
  breakdown: "/projects/p/settings",
  organisation: "/reference/resources",
  descriptions: "/projects/p/revisions/r/planning",
};

/**
 * The entries of a register that the panel does not list on a screen where they hold, as
 * `id@screen`: a key a command has, which no one would find at the panel.
 */
function missingFromPanel(register: Readonly<Record<string, Shortcut>>): string[] {
  return Object.entries(register).flatMap(([id, entry]) =>
    entry.screens.flatMap((screen) => {
      const listed = listedShortcuts(screensAt(ADDRESS_OF[screen]))
        .flatMap((section) => section.lines)
        .some((line) => line.keys === entry.keys && line.names.includes(entry.name));
      return listed ? [] : [`${id}@${screen}`];
    }),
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

  it("lets the frame of a frieze tell its keys, and no other div of its file", () => {
    const frame = '<div data-timeline="" aria-keyshortcuts={shortcutKeys("undo")} />';
    const other = '<div aria-keyshortcuts={shortcutKeys("undo")} />';
    expect(faults(TELLING_FRAME, frame)).toEqual([]);
    expect(faults(TELLING_FRAME, other)).toEqual([expect.stringContaining("without its tooltip")]);
  });

  it("lets the task tree tell its keys, and no other element of its file [US-4630]", () => {
    const tree = '<ul data-tree="" aria-keyshortcuts={shortcutKeys("undo")} />';
    const other = '<ul aria-keyshortcuts={shortcutKeys("undo")} />';
    const div = '<div data-tree="" aria-keyshortcuts={shortcutKeys("undo")} />';
    expect(faults(TELLING_TREE, tree)).toEqual([]);
    expect(faults(TELLING_TREE, other)).toEqual([expect.stringContaining("without its tooltip")]);
    expect(faults(TELLING_TREE, div)).toEqual([expect.stringContaining("without its tooltip")]);
    expect(faults(TELLING_FRAME, tree)).toEqual([expect.stringContaining("without its tooltip")]);
  });

  it.each([
    ['if (event.key === "Insert") {}', "« Insert »"],
    ['if (pressed.key.toLowerCase() !== "z") {}', "« z »"],
    ['switch (event.key) {\n  case "Delete":\n}', "« Delete »"],
    ['const ARROWS = { ArrowUp: "up" };\nconst gesture = ARROWS[event.key];', "« ArrowUp »"],
    ['const asked = event.key in { F2: "details" };', "« F2 »"],
    ['const KEYS = ["Enter"];\nif (KEYS.includes(event.key)) {}', "« Enter »"],
    ['const under = event.code === "KeyM";', "« KeyM »"],
  ])("refuses the handler %s", (source, key) => {
    expect(faults(join("components", "x.tsx"), source)).toEqual([
      expect.stringContaining(`takes the key ${key} outside the register`),
    ]);
  });

  it.each([
    '<CommandTooltip label={l} help={h} keys={shortcutKeys("details")}><b /></CommandTooltip>',
    'const keys = [shortcutKeys("unfoldRun")].join(" ");\nconst x = <TableCell aria-keyshortcuts={keys} />;',
    'if (pressesKey("help", event.key) || event.key === "ContextMenu") {}',
    'if (event.key === "Dead") {}',
    'const failed = problem.code === "VALIDATION_FAILED";',
    'const pointer = { keys: "[MouseRight]" };',
  ])("lets %s pass", (source) => {
    expect(faults(join("components", "x.tsx"), source)).toEqual([]);
  });

  it("lets a widget take its own keys, and no other", () => {
    const field = join("components", "markdown", "link-form.tsx");
    expect(faults(field, 'if (event.key === "Escape") {}')).toEqual([]);
    expect(faults(field, 'if (event.key === "Insert") {}')).toEqual([
      expect.stringContaining("« Insert »"),
    ]);
  });

  it("lets a widget take its keys of a gesture in the functions that handle it, and nowhere else in its file", () => {
    const chart = join("components", "gantt", "timeline-chart.tsx");
    const handler = 'const moveByKey = (event) => {\n  if (event.key === "ArrowUp") {}\n};';
    const elsewhere = 'const zoom = (event) => {\n  if (event.key === "ArrowUp") {}\n};';
    expect(faults(chart, handler)).toEqual([]);
    expect(faults(chart, elsewhere)).toEqual([expect.stringContaining("« ArrowUp »")]);
  });

  it("lets the register write its keys, and the attributes of a cell tell them", () => {
    expect(faults(REGISTER, 'const undo = { keys: "Control+Z Meta+Z" };')).toEqual([]);
    expect(
      faults(CELL_ATTRIBUTES, 'const attributes = { "aria-keyshortcuts": shortcutKeys("copy") };'),
    ).toEqual([]);
  });
});

describe("the reading of the entries by the guard of the keys [US-4340]", () => {
  const shown = 'const x = <MenuCommand keys={shortcutKeys("undo")} />;';
  const pressed = 'const undo = pressesKey("undo", event.key);';

  it("counts as read the arguments of the register, its properties and its typed tables", () => {
    const all = new Map([
      [join("components", "a.tsx"), 'shortcutKeys("help", "sidebar");\npressedKeys("details");'],
      [join("components", "b.ts"), "const k = SHORTCUTS.copy.keys;"],
      [
        join("components", "c.ts"),
        'const T: Record<G, ShortcutId> = { a: "indent", b: "outdent" };',
      ],
    ]);
    expect(unread(all)).not.toEqual(expect.arrayContaining(["help", "sidebar", "details"]));
    expect(unread(all)).not.toEqual(expect.arrayContaining(["copy", "indent", "outdent"]));
  });

  it("counts as read no name of an entry written elsewhere: a gesture, a key of a table", () => {
    const all = new Map([
      [join("components", "a.ts"), 'const T: Record<G, string> = { indent: "indent" };'],
      [join("components", "b.ts"), 'shortcutKeys(GESTURE);\nconst g = "undo";'],
    ]);
    expect(unread(all)).toEqual(expect.arrayContaining(["indent", "undo"]));
  });

  it("refuses an entry a handler takes that no control shows", () => {
    expect(unshown(new Map([[join("components", "a.tsx"), pressed]]))).toEqual(["undo"]);
    expect(unshown(new Map([[join("components", "a.tsx"), `${pressed}\n${shown}`]]))).toEqual([]);
  });

  it("lets a handler take an entry no command bears", () => {
    const moves = 'const keys = pressedKeys("moveCell");';
    expect(unshown(new Map([[join("components", "a.ts"), moves]]))).toEqual([]);
  });
});

describe("the panel of the keys, in the guard [US-4340]", () => {
  it("refuses a key that holds on a screen where the panel does not list it", () => {
    expect(missingFromPanel({ help: SHORTCUTS.help })).toEqual([]);
    // Moving in a grid declared on the chronologies, where the panel lists no such key.
    const unlisted = { ...SHORTCUTS.moveCell, screens: ["timelines"] } as const;
    expect(missingFromPanel({ unlisted })).toEqual(["unlisted@timelines"]);
  });

  it("lists each key of the register at the panel, on each screen where it holds", () => {
    expect(missingFromPanel(SHORTCUTS)).toEqual([]);
  });
});

describe("the keys of the front [US-4340]", () => {
  let all: Map<string, string>;

  // The sources are read and parsed once, for the three tests, the register aside, which none of
  // them reads: 0.4 s on a developer's machine, the read 10 ms of it (measured, #6114). The 1.3 s
  // once given here was the whole file, the walk of the first test included. Under coverage in the
  // chain it is 2.5 times that, which the default 5 s of a test did not hold with the walk of the
  // first. Built here, on a budget of its own: no test carries it.
  beforeAll(() => {
    all = sources();
    for (const [path, source] of all) {
      if (path !== REGISTER) {
        parsed(path, source);
      }
    }
  }, 60_000);

  it("are declared in the register alone, and shown by the tooltip or the menu of their command", () => {
    expect([...all].flatMap(([path, source]) => faults(path, source))).toEqual([]);
  });

  it("are each read by a source: the register lists no key for nothing", () => {
    expect(unread(all)).toEqual([]);
  });

  it("are shown by a control wherever a handler takes them, those no command bears aside", () => {
    expect(unshown(all)).toEqual([]);
    const { shown, pressed } = readings(all);
    for (const id of UNBORNE) {
      expect({ id, pressed: pressed.has(id), shown: shown.has(id) }).toEqual({
        id,
        pressed: true,
        shown: false,
      });
    }
  });
});
