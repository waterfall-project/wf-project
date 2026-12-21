// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The proxy of the front: it writes the path and the query of the screen asked for in a header of
 * the request (`SCREEN_HEADER`), which a layout cannot otherwise read, so that a session lost leads
 * to the sign-in page from the server, which comes back to that screen (`requestSessionState`,
 * #7063). Whatever the browser sent under that name is replaced. It answers nothing itself.
 */
import { type NextRequest, NextResponse } from "next/server";

import { SCREEN_HEADER } from "@/navigation/login";

/**
 * Pass the request on, told which screen it asks for. Next takes its internal `_rsc` parameter off
 * `nextUrl` before the proxy runs (`stripInternalSearchParams`), so the query is the user's.
 */
export function proxy(request: NextRequest): NextResponse {
  const forwarded = new Headers(request.headers);
  forwarded.set(SCREEN_HEADER, `${request.nextUrl.pathname}${request.nextUrl.search}`);
  return NextResponse.next({ request: { headers: forwarded } });
}

/**
 * The screens, not the files of the build nor the images of the application. A path with a dot in
 * it (`/a.b`) is taken for a file: the request goes on without the header, and a session lost
 * there comes back to the home page, not to that path.
 */
export const config = { matcher: ["/((?!_next/|.*\\..*).*)"] };
