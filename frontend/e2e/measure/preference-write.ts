// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The write of the preferences of a grid, as the server action of the screens sends it: its
 * arguments, `[grid, preferences]`, in JSON. Told by what it writes (US-5470), not by the answer
 * of the action, which succeeds whatever the API said.
 */

/** Whether the body of an action records a grid with a column hidden. */
export function writesHidden(body: string | null, grid: string, column: string): boolean {
  if (body === null) {
    return false;
  }
  let sent: unknown;
  try {
    sent = JSON.parse(body);
  } catch {
    return false;
  }
  if (!Array.isArray(sent) || sent[0] !== grid) {
    return false;
  }
  const hidden = (sent[1] as { hidden_columns?: unknown } | null | undefined)?.hidden_columns;
  return Array.isArray(hidden) && hidden.includes(column);
}
