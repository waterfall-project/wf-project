// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The register of the keys of the front (US-4340): each key declared once, with its group, the key
 * of its name in the catalogue (`shortcuts.names`) and the screens where it holds. Whoever tells a
 * key — the tooltip and the item of a menu of a command (`CommandTooltip`, `MenuCommand`), a cell
 * of a grid (`aria-keyshortcuts`) — reads it here, never writes it; and the panel of the keys lists
 * them from here, those without a button included: moving in a grid, entering a cell, selecting
 * rows, opening the menu of a cell. `shortcuts-guard.test.ts` refuses a key written anywhere else.
 *
 * The keys are written as `aria-keyshortcuts` names them (`shortcut.ts`, which writes them for the
 * eye): each way of pressing apart by a space, each key of a way by a plus. A key that does not
 * name itself the same on every workstation — Ctrl, Cmd on a Mac — is declared in both ways, and
 * the workstation shows its own (`shownWays`).
 *
 * Pure data, neither server nor client: a page, a module without directive and a client component
 * read it alike.
 */
import type { Catalogue } from "@/i18n/catalogues";

/** The groups the keys are listed by, in their order. */
export const SHORTCUT_GROUPS = ["move", "entry", "structure", "selection", "display"] as const;

/** A group of keys: moving, entering, the structure, the selection, the display. */
export type ShortcutGroup = (typeof SHORTCUT_GROUPS)[number];

/**
 * Where a key holds: every screen; every screen of dense grids, where the grid offers what the key
 * does — a tree that folds, rows that are selected or copied, a pane of details —; or a screen by
 * its name, where the key is its own or means something else than elsewhere — Insert inserts a
 * task in the planning, a line in the estimate. A screen that edits a description in Markdown
 * holds the keys of its toolbar (`descriptions`).
 */
export const SHORTCUT_SCREENS = [
  "everywhere",
  "grids",
  "planning",
  "estimate",
  "remaining",
  "timelines",
  "taskTree",
  "breakdown",
  "organisation",
  "descriptions",
] as const;

/** A screen, or the screens of a kind, where a key holds. */
export type ShortcutScreen = (typeof SHORTCUT_SCREENS)[number];

/** The name of a key in the catalogue, below `shortcuts.names`. */
export type ShortcutName = keyof Catalogue["shortcuts"]["names"];

/** A key declared: what it is, as `aria-keyshortcuts` names it, and where it is listed. */
export interface Shortcut {
  /** The keys, as `aria-keyshortcuts` names them: `"Control+Z Meta+Z"`. */
  readonly keys: string;
  readonly group: ShortcutGroup;
  /** The key of its name in the catalogue, below `shortcuts`: what pressing it does. */
  readonly name: `names.${ShortcutName}`;
  readonly screens: readonly ShortcutScreen[];
}

/** The screens that write a structure: their gestures share their keys, but Insert. */
const STRUCTURES = ["planning", "estimate", "remaining"] as const satisfies ShortcutScreen[];

/** The keys of the front, each once. */
export const SHORTCUTS = {
  help: { keys: "F1", group: "display", name: "names.help", screens: ["everywhere"] },
  sidebar: {
    keys: "Control+B Meta+B",
    group: "display",
    name: "names.sidebar",
    screens: ["everywhere"],
  },
  // The panel of the keys, opened where no field takes the character (`shortcuts-panel.tsx`).
  shortcutsPanel: {
    keys: "?",
    group: "display",
    name: "names.shortcutsPanel",
    screens: ["everywhere"],
  },

  // Moving in a grid (`grid-keyboard.ts`): no command bears them.
  moveCell: {
    keys: "ArrowUp ArrowDown ArrowLeft ArrowRight",
    group: "move",
    name: "names.moveCell",
    screens: ["grids"],
  },
  movePage: { keys: "PageUp PageDown", group: "move", name: "names.movePage", screens: ["grids"] },
  moveRowEnds: { keys: "Home End", group: "move", name: "names.moveRowEnds", screens: ["grids"] },
  moveGridEnds: {
    keys: "Control+Home Control+End Meta+Home Meta+End",
    group: "move",
    name: "names.moveGridEnds",
    screens: ["grids"],
  },

  // Entering a cell (`grid-keyboard.ts`, `cell-editor.tsx`), pasting, undoing.
  enterCell: { keys: "Enter F2", group: "entry", name: "names.enterCell", screens: ["grids"] },
  validateEntry: {
    keys: "Enter Tab Shift+Tab",
    group: "entry",
    name: "names.validateEntry",
    screens: ["grids"],
  },
  cancelEntry: { keys: "Escape", group: "entry", name: "names.cancelEntry", screens: ["grids"] },
  paste: { keys: "Control+V Meta+V", group: "entry", name: "names.paste", screens: ["grids"] },
  undo: { keys: "Control+Z Meta+Z", group: "entry", name: "names.undo", screens: ["grids"] },
  redo: {
    keys: "Control+Shift+Z Meta+Shift+Z",
    group: "entry",
    name: "names.redo",
    screens: ["grids"],
  },
  // The cell of the scheduling mode flips rather than opens a list (US-4290): the letters are those
  // its two modes start with, in both languages (`shortcuts.test.ts`).
  flipMode: {
    keys: "Enter F2 Space",
    group: "entry",
    name: "names.flipMode",
    screens: ["planning"],
  },
  automaticMode: { keys: "A", group: "entry", name: "names.automaticMode", screens: ["planning"] },
  manualMode: { keys: "M", group: "entry", name: "names.manualMode", screens: ["planning"] },

  // The gestures of a structure (`structure-rules.ts`): Insert inserts a task where the tasks come
  // first, a line where the lines do (US-3670).
  insertFirstTask: {
    keys: "Insert",
    group: "structure",
    name: "names.insertFirstTask",
    screens: STRUCTURES,
  },
  insertTask: {
    keys: "Insert",
    group: "structure",
    name: "names.insertTask",
    screens: ["planning"],
  },
  // Holds on no screen: the one grid where Insert inserts a task, the planning, offers no line
  // (#6895), so the panel lists it nowhere.
  insertLine: {
    keys: "Control+Insert",
    group: "structure",
    name: "names.insertLine",
    screens: [],
  },
  insertLineFirst: {
    keys: "Insert",
    group: "structure",
    name: "names.insertLineFirst",
    screens: ["estimate", "remaining"],
  },
  insertTaskSecond: {
    keys: "Control+Insert",
    group: "structure",
    name: "names.insertTaskSecond",
    screens: ["estimate", "remaining"],
  },
  insertSubtask: {
    keys: "Alt+Insert",
    group: "structure",
    name: "names.insertSubtask",
    screens: STRUCTURES,
  },
  duplicate: {
    keys: "Control+D Meta+D",
    group: "structure",
    name: "names.duplicate",
    screens: STRUCTURES,
  },
  indent: {
    keys: "Alt+Shift+ArrowRight",
    group: "structure",
    name: "names.indent",
    screens: STRUCTURES,
  },
  outdent: {
    keys: "Alt+Shift+ArrowLeft",
    group: "structure",
    name: "names.outdent",
    screens: STRUCTURES,
  },
  // The ranks of the breakdown of a project are moved by the same keys (`breakdown-gestures.tsx`).
  moveUp: {
    keys: "Alt+Shift+ArrowUp",
    group: "structure",
    name: "names.moveUp",
    screens: [...STRUCTURES, "breakdown"],
  },
  moveDown: {
    keys: "Alt+Shift+ArrowDown",
    group: "structure",
    name: "names.moveDown",
    screens: [...STRUCTURES, "breakdown"],
  },
  deleteRows: {
    keys: "Control+Delete",
    group: "structure",
    name: "names.deleteRows",
    screens: STRUCTURES,
  },
  putUnder: {
    keys: "Alt+Shift+M",
    group: "structure",
    name: "names.putUnder",
    screens: ["organisation"],
  },
  putBefore: {
    keys: "Alt+Shift+B",
    group: "structure",
    name: "names.putBefore",
    screens: ["organisation"],
  },
  putAfter: {
    keys: "Alt+Shift+A",
    group: "structure",
    name: "names.putAfter",
    screens: ["organisation"],
  },
  putAtRoot: {
    keys: "Alt+Shift+R",
    group: "structure",
    name: "names.putAtRoot",
    screens: ["organisation"],
  },

  // Selecting rows by their handles (`row-selection.tsx`), and copying them.
  selectRow: { keys: "Space", group: "selection", name: "names.selectRow", screens: ["grids"] },
  toggleRow: {
    keys: "Control+Space",
    group: "selection",
    name: "names.toggleRow",
    screens: ["grids"],
  },
  selectAllRows: {
    keys: "Control+A Meta+A",
    group: "selection",
    name: "names.selectAllRows",
    screens: ["grids"],
  },
  extendRows: {
    keys: "Shift+ArrowUp Shift+ArrowDown",
    group: "selection",
    name: "names.extendRows",
    screens: ["grids"],
  },
  extendRowsHere: {
    keys: "Shift+Space",
    group: "selection",
    name: "names.extendRowsHere",
    screens: ["grids"],
  },
  liftSelection: {
    keys: "Escape",
    group: "selection",
    name: "names.liftSelection",
    screens: ["grids"],
  },
  selectShown: {
    keys: "Space",
    group: "selection",
    name: "names.selectShown",
    screens: ["grids"],
  },
  // Selecting the tasks and milestones of a timeline, to colour them (`timeline-chart.tsx`).
  selectItem: {
    keys: "Space",
    group: "selection",
    name: "names.selectItem",
    screens: ["timelines"],
  },
  selectAllItems: {
    keys: "Control+A Meta+A",
    group: "selection",
    name: "names.selectAllItems",
    screens: ["timelines"],
  },
  // Selecting the tasks of the task tree, to colour them (`task-tree.tsx`, US-4630).
  selectTreeItem: {
    keys: "Space",
    group: "selection",
    name: "names.selectTreeItem",
    screens: ["taskTree"],
  },
  extendTreeItems: {
    keys: "Shift+ArrowUp Shift+ArrowDown",
    group: "selection",
    name: "names.extendTreeItems",
    screens: ["taskTree"],
  },
  copy: { keys: "Control+C Meta+C", group: "selection", name: "names.copy", screens: ["grids"] },

  // What a grid shows: its sort, its columns, its menu, its pane, its tree (`fold.tsx`).
  sortColumn: {
    keys: "Enter Space",
    group: "display",
    name: "names.sortColumn",
    screens: ["grids"],
  },
  resizeColumn: {
    keys: "Shift+ArrowLeft Shift+ArrowRight",
    group: "display",
    name: "names.resizeColumn",
    screens: ["grids"],
  },
  openMenu: { keys: "Shift+F10", group: "display", name: "names.openMenu", screens: ["grids"] },
  details: { keys: "Shift+F2", group: "display", name: "names.details", screens: ["grids"] },
  collapseRow: { keys: "Alt+-", group: "display", name: "names.collapseRow", screens: ["grids"] },
  expandRow: { keys: "Alt+Plus", group: "display", name: "names.expandRow", screens: ["grids"] },
  expandAll: { keys: "Alt+*", group: "display", name: "names.expandAll", screens: ["grids"] },
  unfoldRun: { keys: "Enter Space", group: "display", name: "names.unfoldRun", screens: ["grids"] },
  zoomIn: {
    keys: "Control+Plus Meta+Plus",
    group: "display",
    name: "names.zoomIn",
    screens: ["planning", "timelines"],
  },
  zoomOut: {
    keys: "Control+- Meta+-",
    group: "display",
    name: "names.zoomOut",
    screens: ["planning", "timelines"],
  },

  // The toolbar of a description in Markdown (`markdown-toolbar.tsx`), whose keys TipTap presses.
  heading1: {
    keys: "Control+Alt+1 Meta+Alt+1",
    group: "entry",
    name: "names.heading1",
    screens: ["descriptions"],
  },
  heading2: {
    keys: "Control+Alt+2 Meta+Alt+2",
    group: "entry",
    name: "names.heading2",
    screens: ["descriptions"],
  },
  heading3: {
    keys: "Control+Alt+3 Meta+Alt+3",
    group: "entry",
    name: "names.heading3",
    screens: ["descriptions"],
  },
  bold: { keys: "Control+B Meta+B", group: "entry", name: "names.bold", screens: ["descriptions"] },
  italic: {
    keys: "Control+I Meta+I",
    group: "entry",
    name: "names.italic",
    screens: ["descriptions"],
  },
  bulletList: {
    keys: "Control+Shift+8 Meta+Shift+8",
    group: "entry",
    name: "names.bulletList",
    screens: ["descriptions"],
  },
  orderedList: {
    keys: "Control+Shift+7 Meta+Shift+7",
    group: "entry",
    name: "names.orderedList",
    screens: ["descriptions"],
  },
} as const satisfies Readonly<Record<string, Shortcut>>;

/** A key of the register. */
export type ShortcutId = keyof typeof SHORTCUTS;

/**
 * The keys of one or several entries of the register, together, as `aria-keyshortcuts` names
 * them: what a control pressed by them tells.
 */
export function shortcutKeys(...ids: readonly ShortcutId[]): string {
  return ids.map((id) => SHORTCUTS[id].keys).join(" ");
}

/** What `event.key` is for a key named otherwise by `aria-keyshortcuts`. */
const EVENT_KEYS: Readonly<Partial<Record<string, string>>> = { Space: " ", Plus: "+" };

/**
 * The keys an entry is pressed by, as `event.key` names them, each way's last: what a handler
 * that takes the key whatever its modifiers compares the key pressed to.
 */
export function pressedKeys(id: ShortcutId): readonly string[] {
  return SHORTCUTS[id].keys.split(" ").map((way) => {
    const key = way.split("+").at(-1) ?? way;
    return EVENT_KEYS[key] ?? key;
  });
}

/**
 * The character the same key types with Shift or without, for a sign whose Shift depends on the
 * layout: "=" beside "+", "_" beside "-" on a QWERTY keyboard. A handler that takes the sign
 * whatever Shift takes its twin too.
 */
const TWINS: Readonly<Partial<Record<string, string>>> = { "+": "=", "-": "_" };

/** The signs of the numeric keypad, which type the same character whatever the layout. */
const KEYPAD: Readonly<Partial<Record<string, string>>> = {
  NumpadAdd: "+",
  NumpadSubtract: "-",
  NumpadMultiply: "*",
};

/**
 * The character a key types by its place, as `event.code` names it, where the place says it: the
 * letter a QWERTY keyboard bears there (`KeyM`), the sign of the numeric keypad (`NumpadAdd`). What
 * a handler reads when Alt or Option changes the character the key types.
 */
export function characterOfCode(code: string | undefined): string | undefined {
  const letter = /^Key([A-Z])$/.exec(code ?? "")?.[1];
  if (letter !== undefined) {
    return letter.toLowerCase();
  }
  return code === undefined ? undefined : KEYPAD[code];
}

/**
 * Whether a key, as `event.key` names it, is one an entry is pressed by, its modifiers aside: a
 * letter whatever its case, a sign or its twin (`TWINS`). What a handler compares the key pressed
 * to, its modifiers judged by itself — Ctrl or Cmd, Shift that a layout asks to type a sign, AltGr
 * that types a character —, so that the key the register declares is the key the handler takes.
 */
export function pressesKey(id: ShortcutId, key: string | undefined): boolean {
  if (key === undefined || key === "") {
    return false;
  }
  const pressed = key.length === 1 ? key.toLowerCase() : key;
  return pressedKeys(id).some((each) => {
    const declared = each.length === 1 ? each.toLowerCase() : each;
    return declared === pressed || TWINS[declared] === pressed;
  });
}
