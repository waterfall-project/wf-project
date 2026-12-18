// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { plain, textOfMarkup, unescaped } from "./page-stream";

describe("the reading of the markup of a page", () => {
  it("cuts a comment which holds a line break", () => {
    expect(plain("a<!-- one\ntwo -->b")).toBe("ab");
    expect(textOfMarkup("a<!-- one\ntwo -->b")).toBe("ab");
  });

  it("throws on a comment left open rather than lose what follows", () => {
    expect(() => plain("a<!-- never closed <b>b</b>")).toThrow(/never closed/);
    expect(() => textOfMarkup("a<!-- never closed <b>b</b>")).toThrow(/never closed/);
  });

  it("cuts the comments of a Suspense boundary", () => {
    const markup = '<!--$?--><template id="B:0"></template><p>x</p><!--/$-->';
    expect(plain(markup)).toBe('<template id="B:0"></template><p>x</p>');
    expect(textOfMarkup(markup)).toBe("   x ");
  });

  it("joins two texts that a comment separates, as textContent does", () => {
    expect(plain("<p>a<!-- -->b</p>")).toBe("<p>ab</p>");
    expect(textOfMarkup("<p>a<!-- -->b</p>")).toBe(" ab ");
  });

  it("reads the escapes of an attribute", () => {
    expect(unescaped("&amp;lt; &quot;x&quot; l&#x27;a &lt;b&gt;")).toBe('&lt; "x" l\'a <b>');
  });

  it("separates the texts of neighbouring tags by a space", () => {
    expect(textOfMarkup("<p>one</p><p>two</p>")).toBe(" one  two ");
  });

  it("reads the escaped quote as a quote", () => {
    expect(plain("l&#x27;a")).toBe("l'a");
    expect(textOfMarkup("<i>l&#x27;a</i>")).toBe(" l'a ");
  });
});
