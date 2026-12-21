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
