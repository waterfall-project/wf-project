// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { SCREEN_HEADER } from "@/navigation/login";

import { config, proxy } from "./proxy";

/** The headers the request carries on once the proxy has seen it. */
function forwardedTo(address: string, headers: Record<string, string> = {}): Headers {
  const response = proxy(new NextRequest(address, { headers }));
  const prefix = "x-middleware-request-";
  const forwarded = new Headers();
  for (const [name, value] of response.headers) {
    if (name.startsWith(prefix)) {
      forwarded.set(name.slice(prefix.length), value);
    }
  }
  return forwarded;
}

describe("the proxy of the front", () => {
  it("tells the request which screen it asks for, its path and its query (#7063, WF-SEC-0020-A)", () => {
    expect(forwardedTo("http://front.test/projects?tab=a&page=2").get(SCREEN_HEADER)).toBe(
      "/projects?tab=a&page=2",
    );
    expect(forwardedTo("http://front.test/").get(SCREEN_HEADER)).toBe("/");
  });

  it("replaces what the browser sent under that name, and keeps the other headers (WF-SEC-0020-A)", () => {
    const forwarded = forwardedTo("http://front.test/account", {
      [SCREEN_HEADER]: "//evil.test/",
      cookie: "a=b",
    });
    expect(forwarded.get(SCREEN_HEADER)).toBe("/account");
    expect(forwarded.get("cookie")).toBe("a=b");
  });

  it("keeps to the screens: the files of the build and the images are not its", () => {
    const [pattern = ""] = config.matcher;
    const matches = (path: string) => new RegExp(`^${pattern}$`).test(path);
    expect(matches("/account")).toBe(true);
    expect(matches("/projects/01926f3a-7c00-7000-8000-000000000001/revisions")).toBe(true);
    expect(matches("/_next/static/chunks/a.js")).toBe(false);
    expect(matches("/icon.svg")).toBe(false);
  });
});
