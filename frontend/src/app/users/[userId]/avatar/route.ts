// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The image of the avatar of an account (`getUserAvatar`, WF-ADM-0080), which the screens show
 * wherever the account is cited — the menu of the account, the table of the accounts, the
 * contributors of a project, the screen of the avatar (`AccountAvatar`, US-4600). The browser calls
 * no API (§4.3.1): the server of Next reads the image under the session of the request and hands it
 * on as a stream, as it comes, as the result of a task is (`app/tasks/[taskId]/result`). The relay
 * passes one file of one operation of the generated client, and nothing else: no rule, no
 * calculation, no aggregation (WF-ARC-0020).
 *
 * The image goes with its media type, a PNG or a JPEG — the only ones the contract declares for an
 * avatar (`isAvatarType`), never sniffed as another —, kept by the browser alone
 * (`Cache-Control: private`, as the API serves it, #4491), with its version as its validator
 * (`ETag`). The browser asks it again with the version it holds (`If-None-Match`), which the route
 * hands on: when the avatar has not changed, the API answers 304, and so does the route, without
 * the image. A screen names the image by its version too (`?v=`, `avatarAddress`): a replaced or
 * withdrawn avatar changes its address everywhere, and is never read from the cache (#4322).
 *
 * Whatever the route cannot hand on — no session, a refusal of the API (an unknown account, one
 * without an avatar: 404), the API out of reach, or an image of another type — is a 404 nothing
 * keeps: the screen shows the initials of the account, its default image (WF-ADM-0080). An address
 * that names no account asks the API nothing.
 */
import type { components } from "@/api/generated/schema";
import { mediaType, NOT_KEPT, readFile } from "@/api/relay";
import { serverClient } from "@/api/server";
import { isAvatarType } from "@/components/account/avatar-types";
import { isUuid } from "@/navigation/context";

/** Kept by the cache of the reader's browser alone, as the API serves the image. */
const PRIVATE: components["schemas"]["AvatarCacheControl"] = "private";

/**
 * An address that names the version the API gives is never revalidated: another version is another
 * address, so the browser keeps the image for a year (#6576). The API keeps its own, unversioned,
 * revalidation.
 */
const VERSIONED = "private, max-age=31536000, immutable";

/** The version an address names (`?v=`, `avatarAddress`): the number of the avatar. */
const VERSION = /^[0-9]+$/;

/** The validator the API gives an image: its version between double quotes (`AvatarEntityTag`). */
const ENTITY_TAG = /^"[0-9]+"$/;

/** No image to show: the screen shows the initials, and nothing keeps the answer. */
function absent(): Response {
  return new Response(null, { status: 404, headers: { "cache-control": NOT_KEPT } });
}

/**
 * The headers of an image kept by the browser: private, its version as its validator if given, and
 * kept without revalidation only when the address names the very version the API has given: a stale
 * address (another version, or a validator missing) is revalidated, as the API serves it.
 */
function kept(headers: Headers | undefined, version: string | null): Headers {
  const tag = headers?.get("etag");
  const valid = tag != null && ENTITY_TAG.test(tag);
  const named = valid && version !== null && VERSION.test(version) && tag === `"${version}"`;
  const given = new Headers({ "cache-control": named ? VERSIONED : PRIVATE });
  if (valid) {
    given.set("etag", tag);
  }
  return given;
}

/** Hand on the image of the avatar of an account, read from the API, or say there is none. */
export async function GET(
  request: Request,
  { params }: { params: Promise<{ userId: string }> },
): Promise<Response> {
  const { userId } = await params;
  if (!isUuid(userId)) {
    return absent();
  }
  const version = new URL(request.url).searchParams.get("v");
  const held = request.headers.get("if-none-match");
  const { outcome, status, headers } = await readFile(() =>
    serverClient().GET("/users/{user_id}/avatar", {
      params: {
        path: { user_id: userId },
        ...(held === null ? {} : { header: { "If-None-Match": held } }),
      },
      parseAs: "stream",
    }),
  );
  if (status === 304) {
    // The image the browser holds is the avatar as it is: it shows it again.
    return new Response(null, { status: 304, headers: kept(headers, version) });
  }
  if (outcome.kind !== "done") {
    return absent();
  }
  const type = mediaType(headers?.get("content-type") ?? null);
  if (!isAvatarType(type)) {
    await outcome.data?.cancel();
    return absent();
  }
  const given = kept(headers, version);
  given.set("content-type", type);
  given.set("x-content-type-options", "nosniff");
  return new Response(outcome.data ?? null, { status: 200, headers: given });
}
