// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The guard of the commands that open a dialog (WF-IHM-0100-A, US-0710/L1, #1558): the harness of
 * what a gesture opens (`e2e/opened.ts`) finds a dialog by the command that says it opens one,
 * `aria-haspopup="dialog"` — the dialogs of the front open by a state, not by a `DialogTrigger`,
 * which would say it. A command that opens a dialog and does not say so escapes the harness
 * without a sound. So a source that renders a dialog driven by an `open` (a `<Dialog`, an
 * `<AlertDialog`, a wrapped `<…Dialog` or a `<Sheet`) must hold at least as many commands that say
 * `aria-haspopup="dialog"` as it has such dialogs, or be listed below with the reason the dialog
 * is opened otherwise: by a gesture that is no button, or by a command of another file.
 *
 * The reading is of the text: a tag at the head of a line, an `open` among its first lines; the
 * count is of the file, not of the pairing of a command with its dialog. A listed source that no
 * longer needs its entry is reported as well, so that the list stays true.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import { describe, expect, it } from "vitest";

import { uncommented } from "@/test/uncommented";

const SOURCES = join(import.meta.dirname, "..");
const PRIMITIVES = join(SOURCES, "components", "ui");
const SAYS = 'aria-haspopup="dialog"';

/** The sources whose dialog is not opened by a command of their own, each with its reason. */
const OTHERWISE_OPENED: Readonly<Record<string, string>> = {
  "components/grid/structure-gestures.tsx":
    "the dialog that names a timeline is opened by a gesture of the grid, not by a button of this source",
  "components/grid/gesture-dialog.tsx":
    "the dialog of a gesture of structure is opened by the gestures of gesture-engine.tsx — the menu and the keys of a cell —, not by a button of this source",
  "components/projects/breakdown-gestures.tsx":
    "the confirmation of an order item put under another work package is opened by a drop of the handles of the grid, never by a button",
  "components/reference/org-gestures.tsx":
    "the dialog of the node of arrival is opened by the gestures of gesture-engine.tsx — the menu and the keys of a row —, not by a button of this source",
  "components/grid/completion-date.tsx":
    "the date is asked when the service refuses an entry that completes a task, not by a button",
  "components/grid/paste-dialog.tsx":
    "the paste of a block is opened by Ctrl+V and by the entries of the menu of a cell, not by a button",
  "components/reference/reference-form.tsx":
    "the form is mounted by the commands of reference/commands.tsx and settings-forms.tsx, which bear aria-haspopup",
  "components/admin/user-dialogs.tsx":
    "the dialogs are mounted by the commands of user-commands.tsx and user-cells.tsx, which bear aria-haspopup",
  "components/admin/technical-attachment.tsx":
    "the dialog is mounted by the command « Rattacher un compte technique » of user-commands.tsx, which bears aria-haspopup",
  "components/admin/role-creation.tsx":
    "the dialog is mounted by the command « Nouveau rôle » of role-commands.tsx, which bears aria-haspopup",
  "components/risks/risk-sheet.tsx":
    "the sheet is mounted by the page while the address names a risk, which the link of its label in the register, a bubble of the chart or a step of its header write — not by a button",
  "components/admin/restore-dialog.tsx":
    "the dialog is mounted by the command of backup-commands.tsx, which bears aria-haspopup",
};

function sources(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      return path === PRIMITIVES ? [] : sources(path);
    }
    return entry.name.endsWith(".tsx") && !entry.name.includes(".test.") ? [path] : [];
  });
}

/** How many dialogs driven by an `open` the source renders. */
function dialogsOf(text: string): number {
  const lines = text.split("\n");
  return lines.filter(
    (line, index) =>
      /^\s*<(\w*Dialog|Sheet)\b/.test(line) &&
      lines.slice(index, index + 4).some((near) => /^\s*open(=|\s*$)/.test(near)),
  ).length;
}

/** How many commands of the source say they open a dialog, its comments left out. */
function sayings(text: string): number {
  const code = uncommented(text);
  return code.split(SAYS).length - 1;
}

describe("the commands that open a dialog", () => {
  const found = sources(SOURCES)
    .map((path) => ({ name: relative(SOURCES, path), text: readFileSync(path, "utf8") }))
    .map((source) => ({ ...source, dialogs: dialogsOf(source.text), says: sayings(source.text) }))
    .filter(({ dialogs }) => dialogs > 0);

  it("a source that renders a dialog says it opens one, or is listed as opened otherwise", () => {
    const silent = found
      .filter(({ name, dialogs, says }) => says < dialogs && !(name in OTHERWISE_OPENED))
      .map(
        ({ name, dialogs, says }) =>
          `${name}: ${String(dialogs)} dialogs, ${String(says)} commands`,
      );
    expect(silent).toEqual([]);
  });

  it("counts a command that follows a string holding a comment opener [US-2800]", () => {
    expect(sayings('const a = "/*";\n<Button aria-haspopup="dialog" />\n// */')).toBe(1);
    expect(sayings('/* aria-haspopup="dialog" */ // aria-haspopup="dialog"')).toBe(0);
  });

  it("the list holds only sources that render more dialogs than they say", () => {
    const stale = Object.keys(OTHERWISE_OPENED).filter(
      (name) => !found.some((source) => source.name === name && source.says < source.dialogs),
    );
    expect(stale).toEqual([]);
  });
});
