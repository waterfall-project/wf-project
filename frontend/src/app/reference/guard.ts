// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The guard of the screens of the reference data (US-3510, WF-ADM-0110-A): the screen is the
 * consultation of its function (`risk_settings.read`, `indicator_settings.read`,
 * `resource_settings.read`, `cost_settings.read`), and a session that lacks it finds the screen
 * not found, as an address that leads nowhere, as the journal of audit does. The function of a
 * screen is read from its route in the table of the navigation (`functions.json`), which already
 * hides the links of the menu: the menu and the address cannot differ. A session that consults
 * without modifying reads the screen with no command: the commands follow the permission of
 * modification (`platformOffer`).
 */
import { notFound } from "next/navigation";

import { FUNCTION_GROUPS, type NavigationFunction } from "@/navigation/functions";
import type { Account } from "@/session/request";

/** The function of the table, or the leaf of a function, whose screen is at a route. */
function functionAtRoute(route: string): NavigationFunction | undefined {
  return FUNCTION_GROUPS.flatMap((group) => group.functions)
    .flatMap((fn) => [fn, ...(fn.leaves ?? [])])
    .find((fn) => fn.route === route);
}

/**
 * Whether the session may consult the function of the screen at a route; a route the table has
 * not is a defect, thrown, not an address to hide.
 */
export function mayConsult(session: Pick<Account, "permissions"> | undefined, route: string) {
  const fn = functionAtRoute(route);
  if (fn === undefined) {
    throw new Error(`the table of functions has no screen at ${route}`);
  }
  return new Set<string>(session?.permissions).has(`${fn.permission}.read`);
}

/** Let a session that consults the function of a screen read it; not found otherwise. */
export function consultOrNotFound(
  session: Pick<Account, "permissions"> | undefined,
  route: string,
): void {
  if (!mayConsult(session, route)) {
    notFound();
  }
}
