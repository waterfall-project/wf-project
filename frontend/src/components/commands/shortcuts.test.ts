// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { isNamedKey } from "./shortcut";
import {
  characterOfCode,
  pressedKeys,
  pressesKey,
  SHORTCUT_GROUPS,
  SHORTCUTS,
  type ShortcutId,
  shortcutKeys,
} from "./shortcuts";
import en from "../../../messages/en.json";
import fr from "../../../messages/fr.json";

const ENTRIES = Object.entries(SHORTCUTS) as [ShortcutId, (typeof SHORTCUTS)[ShortcutId]][];

/** A key the screen can write: one the catalogue names, a function key, or a character. */
function writable(key: string): boolean {
  return isNamedKey(key) || /^F([1-9]|1[0-2])$/.test(key) || /^\S$/u.test(key);
}

describe("the register of the keys [US-4340]", () => {
  it.each(ENTRIES)(
    "declares %s as aria-keyshortcuts names it, each key one the screen writes",
    (_id, entry) => {
      for (const way of entry.keys.split(" ")) {
        const keys = way.split("+");
        // A way is modifiers, then one key: « Alt+- » and « Alt+* » end with a sign.
        const last = keys.at(-1) ?? "";
        expect(last).not.toBe("");
        expect(
          keys.slice(0, -1).every((key) => ["Control", "Meta", "Alt", "Shift"].includes(key)),
        ).toBe(true);
        expect(keys.every(writable)).toBe(true);
      }
    },
  );

  it.each([
    ["fr", fr],
    ["en", en],
  ] as const)(
    "names every key and every group in %s, and no name for no key",
    (_language, catalogue) => {
      const names = Object.keys(catalogue.shortcuts.names).sort();
      expect(ENTRIES.map(([, entry]) => entry.name.slice("names.".length)).sort()).toEqual(names);
      expect(Object.keys(catalogue.shortcuts.groups).sort()).toEqual([...SHORTCUT_GROUPS].sort());
    },
  );

  it("holds the keys no button bears: moving in a grid, entering a cell, selecting rows, the menu of a cell", () => {
    expect(SHORTCUTS.moveCell).toMatchObject({ group: "move", screens: ["grids"] });
    expect(SHORTCUTS.moveCell.keys).toContain("ArrowDown");
    expect(SHORTCUTS.enterCell).toMatchObject({ keys: "Enter F2", group: "entry" });
    expect(SHORTCUTS.selectRow).toMatchObject({ keys: "Space", group: "selection" });
    expect(SHORTCUTS.extendRowsHere.keys).toBe("Shift+Space");
    expect(SHORTCUTS.extendRows.keys).toBe("Shift+ArrowUp Shift+ArrowDown");
    expect(SHORTCUTS.openMenu).toMatchObject({ keys: "Shift+F10", screens: ["grids"] });
  });

  it("lists every group, and no key outside them", () => {
    expect(new Set(ENTRIES.map(([, entry]) => entry.group))).toEqual(new Set(SHORTCUT_GROUPS));
  });

  it("tells the keys of several entries together, and what event.key names them", () => {
    expect(shortcutKeys("undo", "redo")).toBe("Control+Z Meta+Z Control+Shift+Z Meta+Shift+Z");
    expect(shortcutKeys()).toBe("");
    expect(pressedKeys("enterCell")).toEqual(["Enter", "F2"]);
    expect(pressedKeys("flipMode")).toEqual(["Enter", "F2", " "]);
    expect(pressedKeys("expandRow")).toEqual(["+"]);
  });

  it("tells a handler whether a key is an entry's, its modifiers aside: a letter whatever its case, a sign or its twin", () => {
    expect(pressesKey("undo", "z")).toBe(true);
    expect(pressesKey("redo", "Z")).toBe(true);
    expect(pressesKey("undo", "y")).toBe(false);
    expect(pressesKey("selectRow", " ")).toBe(true);
    expect(pressesKey("expandRow", "=")).toBe(true);
    expect(pressesKey("collapseRow", "_")).toBe(true);
    // The signs of a layout: « = » beside « + », « _ » beside « - » (the zoom of a chronology).
    expect(pressesKey("zoomIn", "+")).toBe(true);
    expect(pressesKey("zoomIn", "=")).toBe(true);
    expect(pressesKey("zoomOut", "-")).toBe(true);
    expect(pressesKey("zoomOut", "_")).toBe(true);
    expect(pressesKey("zoomIn", "_")).toBe(false);
    expect(pressesKey("insertTask", undefined)).toBe(false);
    expect(pressesKey("insertTask", "")).toBe(false);
  });

  it("reads the character a place types where the place says it: a letter, a sign of the keypad", () => {
    expect(characterOfCode("KeyM")).toBe("m");
    expect(characterOfCode("NumpadAdd")).toBe("+");
    expect(characterOfCode("NumpadMultiply")).toBe("*");
    expect(characterOfCode("Digit8")).toBeUndefined();
    expect(characterOfCode(undefined)).toBeUndefined();
  });
});

describe("the keys of the flip of the scheduling mode [US-4290]", () => {
  it("are in the register: Enter and Space flip, A sets automatic, M manual, in the planning", () => {
    expect(SHORTCUTS.flipMode.keys.split(" ")).toEqual(expect.arrayContaining(["Enter", "Space"]));
    expect(SHORTCUTS.automaticMode).toMatchObject({ keys: "A", group: "entry" });
    expect(SHORTCUTS.manualMode).toMatchObject({ keys: "M", group: "entry" });
    for (const id of ["flipMode", "automaticMode", "manualMode"] as const) {
      expect(SHORTCUTS[id].screens).toEqual(["planning"]);
    }
  });

  it.each([
    ["fr", fr],
    ["en", en],
  ] as const)(
    "name by their letter the mode it picks in %s: the cell picks the mode its name starts with",
    (_language, catalogue) => {
      const modes = catalogue.enums.SchedulingMode;
      expect(modes.automatic.toUpperCase().startsWith(SHORTCUTS.automaticMode.keys)).toBe(true);
      expect(modes.manual.toUpperCase().startsWith(SHORTCUTS.manualMode.keys)).toBe(true);
    },
  );
});
