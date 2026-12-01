// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The addresses a link of a text in Markdown may lead to (US-3740), read as a browser reads an
 * `href`, and an address typed for a link, as the Markdown writes it.
 */
import { describe, expect, it } from "vitest";

import { isSafeHref, typedHref } from "./links";

describe("the address of a link", () => {
  it.each([
    "https://example.com",
    "http://example.com/a?b=c#d",
    "HTTPS://EXAMPLE.COM",
    "mailto:pmo@example.com",
    " https://example.com ",
  ])("may be %s [US-3740]", (href) => {
    expect(isSafeHref(href)).toBe(true);
  });

  it.each([
    "javascript:alert(1)",
    "  JavaScript:alert(1)",
    "java\nscript:alert(1)",
    "java\tscript:alert(1)",
    "\u0000javascript:alert(1)",
    "data:text/html,x",
    "vbscript:msgbox(1)",
    "file:///etc/passwd",
    "ftp://example.com",
    "/projects",
    "//example.com",
    "#top",
    "example.com",
    "",
    null,
    undefined,
  ])("may not be %j [US-3740]", (href) => {
    expect(isSafeHref(href)).toBe(false);
  });

  it("is written trimmed, what would end it in Markdown encoded [US-3740]", () => {
    expect(typedHref("  https://example.com/a (b) <c> ")).toBe(
      "https://example.com/a%20%28b%29%20%3Cc%3E",
    );
    expect(typedHref("mailto:pmo@example.com")).toBe("mailto:pmo@example.com");
  });
});
