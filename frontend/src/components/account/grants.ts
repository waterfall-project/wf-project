// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The clients of the contract the account has let act in its name (`listMyClientGrants`,
 * US-5280), read by the server for the screen of the account. The identity provider holds these
 * agreements: when it does not answer (503 `COMPONENT_UNAVAILABLE`), the screen shows the rest and
 * says the list unread, never empty.
 */
import "server-only";

import type { components } from "@/api/generated/schema";
import { type Problem, readOrRefused } from "@/api/problem";
import { serverClient } from "@/api/server";

/** A client the account accepted, its name null when the provider gives none. */
export type ClientGrant = components["schemas"]["ClientGrant"];

/** The clients accepted, or the refusal that says why they are not read. */
export type ClientGrantsRead =
  | { readonly kind: "read"; readonly grants: readonly ClientGrant[] }
  | { readonly kind: "unread"; readonly problem: Problem };

/** Read the clients the account accepted; anything but the expected refusal throws. */
export async function readClientGrants(): Promise<ClientGrantsRead> {
  const read = await readOrRefused(
    "listMyClientGrants",
    [{ status: 503, code: "COMPONENT_UNAVAILABLE" }],
    () => serverClient().GET("/me/client-grants"),
  );
  return read.kind === "read"
    ? { kind: "read", grants: read.data }
    : { kind: "unread", problem: read.problem };
}
