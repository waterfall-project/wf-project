// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The guard of the legibility that reads the tooltip of a command counts an open tooltip, the
 * control's own, by equality — never a closed one left in the document, another target's, or one
 * that merely contains the text (US-3780, #5326).
 */
import { describe, expect, it } from "vitest";

import { toldByItsTooltip } from "./tooltip-told";

/** A tooltip as Radix leaves it: the visible content, and the hidden copy that is described. */
function tip(id: string, state: string, text: string): string {
  return `<div data-slot="tooltip-content" data-state="${state}">${text}<span role="tooltip" id="${id}">${text}</span></div>`;
}

/** A page with a control holding a cut box, described by `describedby`, and the tooltips given. */
function page(describedby: string | null, ...tips: string[]): Element {
  const attribute = describedby === null ? "" : ` aria-describedby="${describedby}"`;
  document.body.innerHTML = `<button${attribute}><span class="truncate">Long label of the entry</span></button>${tips.join("")}`;
  const box = document.querySelector(".truncate");
  if (box === null) {
    throw new Error("no box");
  }
  return box;
}

describe("the tooltip that tells a cut box in a button [US-3780]", () => {
  it.each(["delayed-open", "instant-open"])("counts its own tooltip, %s", (state) => {
    expect(toldByItsTooltip(page("a", tip("a", state, "Long label of the entry")))).toBe(true);
  });

  it("does not count a tooltip that is closed, though it is still in the document and described", () => {
    expect(toldByItsTooltip(page("a", tip("a", "closed", "Long label of the entry")))).toBe(false);
  });

  it("does not count the open tooltip of another target, a ghost that says the same text", () => {
    expect(toldByItsTooltip(page(null, tip("b", "delayed-open", "Long label of the entry")))).toBe(
      false,
    );
    expect(
      toldByItsTooltip(
        page(
          "a",
          tip("a", "closed", "Long label of the entry"),
          tip("b", "instant-open", "Long label of the entry"),
        ),
      ),
    ).toBe(false);
  });

  it("does not count an open tooltip that only contains the text", () => {
    expect(
      toldByItsTooltip(page("a", tip("a", "delayed-open", "Long label of the entry, and more"))),
    ).toBe(false);
  });

  it("reads a box of the page by its own title", () => {
    document.body.innerHTML = '<span class="truncate" title="Whole">Whole</span>';
    const box = document.querySelector(".truncate");
    expect(box === null ? undefined : toldByItsTooltip(box)).toBe(true);
  });
});
