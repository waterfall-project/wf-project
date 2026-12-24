// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { namesOfRole, text } from "./markup";

describe("the reading of a rendering by the helpers of the harness", () => {
  it("reads the text of a page through the reading of the markup, comments and escapes included", () => {
    expect(text("<p>Total<!-- --> <b>l&#x27;an</b></p>\n<p>deux</p>")).toBe("Total l'an deux");
  });

  it("reads the elements of a role by their name, whatever the order of the attributes", () => {
    const markup =
      '<svg role="img" aria-label="Nominal"></svg><svg aria-label="Alert" class="x" role="img"></svg><svg role="presentation" aria-label="Other"></svg>';
    expect(namesOfRole(markup, "img")).toEqual(["Nominal", "Alert"]);
  });

  it("reads a name unescaped and lists only the elements that have one", () => {
    const markup =
      '<svg role="img" aria-label="l&#x27;an"></svg><svg role="img"></svg><svg role="img" aria-label="A &amp; B &quot;c&quot;"></svg>';
    expect(namesOfRole(markup, "img")).toEqual(["l'an", 'A & B "c"']);
  });
});
