// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The public account of a demonstration (`WATERFALL_PUBLIC_ACCOUNT`): the address of an account
 * whose identifiers are published, shared by every visitor, which changes nothing of itself. A
 * setting of the installation, read by the server of Next alone; the browser only learns whether
 * the account of its session is that one. Unset or empty, no account is, and nothing changes.
 *
 * The screens grey out what writes on the account, and the server actions do not send it: the API
 * refuses it too (403), which alone guards the account.
 */
import "server-only";

import { decode, type Outcome } from "@/api/problem";
import { serverClient } from "@/api/server";

/** The variable that names the public account by its address. */
export const PUBLIC_ACCOUNT = "WATERFALL_PUBLIC_ACCOUNT";

/** The address of the public account, in lower case; empty when the installation has none. */
function address(): string {
  return (process.env[PUBLIC_ACCOUNT] ?? "").trim().toLowerCase();
}

/** Whether the installation has a public account. */
export function hasPublicAccount(): boolean {
  return address() !== "";
}

/** Whether the account of an address is the public account, whatever the case of its letters. */
export function isPublicAccount(email: string | null): boolean {
  return hasPublicAccount() && email?.trim().toLowerCase() === address();
}

/** Why a write of the account is not sent: the account could not be read. */
export type Unread = Exclude<Outcome<never>, { readonly kind: "done" }>;

/**
 * Who a write on the account of the session would be made by: `public`, the public account, whose
 * write is not sent; `ordinary`, any other; or why the account could not be read, the write then
 * not sent either. Without a public account, nothing is read.
 */
export async function writer(): Promise<"ordinary" | "public" | Unread> {
  if (!hasPublicAccount()) {
    return "ordinary";
  }
  const account = await decode(() => serverClient().GET("/me"));
  if (account.kind !== "done") {
    return account;
  }
  return isPublicAccount(account.data.email) ? "public" : "ordinary";
}

/** What a write of the public account on itself is answered, as the API refuses it. */
export const REFUSED_TO_PUBLIC_ACCOUNT: Unread = {
  kind: "refused",
  problem: { code: "PERMISSION_MISSING", status: 403 },
  conflictingObjectId: null,
};
