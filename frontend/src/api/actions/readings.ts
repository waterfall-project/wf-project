// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The server action that writes in the log of the server of the front a page read whole after a
 * gesture of a grid, for a reason the closed list of these readings does not hold (US-5740,
 * `whole-readings.ts`): whoever runs the platform sees it, the user does not. The API has no part
 * in it.
 *
 * A server action is reachable by any request: what is written is a name of the list of the known
 * ones and an address of a screen in its form, never a text a request says.
 */
"use server";

import { isUnlisted } from "@/components/grid/whole-readings";

/** The path of a screen: its segments, no query, nothing that would break a line of the log. */
const SCREEN = /^\/[\w/-]{0,300}$/;

/** Note a page read whole out of the list, and the screen it was read on. */
export async function noteUnlistedReading(why: string, screen: string): Promise<void> {
  if (isUnlisted(why)) {
    const on = SCREEN.test(screen) ? screen : "an unknown screen";
    console.warn(`A gesture read its page whole, out of the closed list: ${why}, on ${on}`);
  }
  return Promise.resolve();
}
