// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The names of the controls the paths look for, read from the catalogue of French texts rather
 * than written again in each path (#5051).
 */
import catalogue from "../messages/fr.json" with { type: "json" };

/**
 * A pattern anchored at the start of a text of the catalogue, up to its first placeholder, escaped:
 * what the name of a control begins with, whatever follows (#3969). `rest` is a pattern too. A
 * no-break space of the catalogue (`«\u00a0`) is read by the browser as a plain space in a name:
 * the pattern takes any white space there.
 */
export function beginning(text: string, rest = ""): RegExp {
  const [start = ""] = text.split("{", 1);
  const escaped = start.replaceAll(/[$()*+.?[\\\]^{|}]/g, String.raw`\$&`);
  return new RegExp(`^${escaped.replaceAll(/[\u00a0\u202f]/g, String.raw`\s`)}${rest}`);
}

/**
 * The button of the tracker, once a task is followed: its name goes on with a no-break space and a
 * colon.
 */
export const FOLLOWING = beginning(catalogue.tasks.toggle, String.raw`\s:`);

/**
 * The button of the tracker with exactly one task followed: the text of the plural of the
 * catalogue for one (`one { : # tâche suivie}`), with its number.
 */
const [TOGGLE_START = ""] = catalogue.tasks.toggle.split("{", 1);
const TOGGLE_ONE = /\{count, plural,.*?\bone \{([^}]*)\}/.exec(catalogue.tasks.toggle)?.[1];
if (TOGGLE_ONE === undefined) {
  throw new Error("No `one {…}` in the plural of the toggle of the tracker in the catalogue");
}
export const FOLLOWING_ONE = beginning(`${TOGGLE_START}${TOGGLE_ONE.replace("#", "1")}`);

/** The name of the panel of the tasks and messages, the dialog the tracker opens. */
export const PANEL = catalogue.tasks.panel;

/** What the tracker calls the marking of a revision, before the name of its version. */
export const MARKING_TASK = catalogue.enums.BackgroundTaskRef.kind.revision_mark;

/** What the tracker calls the application of an import, before the name of its file. */
export const APPLYING_TASK = catalogue.enums.BackgroundTaskRef.kind.import_apply;

/** The button that applies an import, on the report of its reading. */
export const APPLY_IMPORT = catalogue.exchanges.report.apply;

/** The button of the tracker, whatever it counts: its name begins with that of the panel. */
export const TRACKER = beginning(catalogue.tasks.panel);

/**
 * A statement of the tracker about a task, as a pattern: a text of the
 * catalogue with its `{task}` told (`started`, `succeeded`), the white space of the text of the
 * browser taken for any. Not anchored: the caller says where it begins and ends.
 */
export function statement(template: string, task: string): RegExp {
  const text = template.replace("{task}", () => task);
  const escaped = text.replaceAll(/[$()*+.?[\\\]^{|}]/g, String.raw`\$&`);
  return new RegExp(escaped.replaceAll(/[\s\u00a0\u202f]+/g, String.raw`\s`));
}
