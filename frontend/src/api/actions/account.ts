// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The server actions of the account of the user (`putMyAvatar`, `deleteMyAvatar`,
 * `revokeMyClientGrant`): the screens of the account ask the server of Next, which calls the API
 * (§4.3.1), and get back the outcome the one decoder makes of its answer (`src/api/problem.ts`).
 * The API judges the size of the image. The public account of a demonstration sends none
 * (`src/session/public-account.ts`).
 */
"use server";

import { refresh } from "next/cache";

import { decode, type Outcome, type Settled, settled } from "@/api/problem";
import { serverClient } from "@/api/server";
import { isAvatarType } from "@/components/account/avatar-types";
import { REFUSED_TO_PUBLIC_ACCOUNT, writer } from "@/session/public-account";

/**
 * The outcome of a change of the avatar, and the page rendered again once it is done: the next
 * render reads the account anew, with or without its image.
 */
function applied<T>(outcome: Outcome<T>): Settled {
  if (outcome.kind === "done") {
    refresh();
  }
  return settled(outcome);
}

/**
 * Put an image as the avatar of the account, or replace it (WF-ADM-0080). The browser sends it
 * in a form, which a server action receives as multipart; the API receives the image itself,
 * with its media type, as the contract declares it. A form without a PNG or JPEG image is no
 * request of this front — its field accepts nothing else —, and is not sent.
 */
export async function replaceAvatar(form: FormData): Promise<Settled> {
  const image = form.get("avatar");
  if (!(image instanceof Blob) || !isAvatarType(image.type)) {
    throw new TypeError("an avatar is a PNG or JPEG image");
  }
  const type = image.type;
  const by = await writer();
  if (by !== "ordinary") {
    return by === "public" ? REFUSED_TO_PUBLIC_ACCOUNT : by;
  }
  return applied(
    await decode(() =>
      serverClient().PUT("/me/avatar", {
        // The contract types a binary body as a string: the bytes go as they are, untouched by
        // the JSON serialisation of the client.
        body: image as unknown as string,
        bodySerializer: (bytes) => bytes,
        headers: { "Content-Type": type },
      }),
    ),
  );
}

/** Withdraw the avatar: the account shows its default image again (WF-ADM-0080). */
export async function removeAvatar(): Promise<Settled> {
  const by = await writer();
  if (by !== "ordinary") {
    return by === "public" ? REFUSED_TO_PUBLIC_ACCOUNT : by;
  }
  return applied(await decode(() => serverClient().DELETE("/me/avatar")));
}

/**
 * Withdraw the agreement the account gave a client of the contract (WF-SEC-0020), named by its
 * identifier, free text the client of the API encodes in the address. The API withdraws it at the
 * identity provider first, and says nothing done when the provider does not record it (503). The
 * page is rendered again once it is done, and for an agreement already withdrawn elsewhere
 * (`NOT_FOUND`): the list reads it no more.
 */
export async function revokeClientGrant(clientId: string): Promise<Settled> {
  const by = await writer();
  if (by !== "ordinary") {
    return by === "public" ? REFUSED_TO_PUBLIC_ACCOUNT : by;
  }
  const outcome = await decode(() =>
    serverClient().DELETE("/me/client-grants/{client_id}", {
      params: { path: { client_id: clientId } },
    }),
  );
  if (
    outcome.kind === "done" ||
    (outcome.kind === "refused" && outcome.problem.code === "NOT_FOUND")
  ) {
    refresh();
  }
  return settled(outcome);
}
