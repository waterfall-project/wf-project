// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The view of a text written in Markdown (US-3740): the forms the editor writes, shown formatted;
 * what a text saved by any other way may hold — raw HTML, a script, a link that would run —, never
 * rendered.
 */
import { render, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { expectAccessible } from "@/test/axe";

import { MarkdownView } from "./markdown-view";

/** Render a text, and give the box it is shown in. */
function show(text: string): HTMLElement {
  const { container } = render(<MarkdownView text={text} />);
  const box = container.firstElementChild;
  if (!(box instanceof HTMLElement)) {
    throw new Error("the view renders no box");
  }
  return box;
}

describe("the view of a text in Markdown", () => {
  it("shows headings, bold, italic, lists and links formatted [US-3740]", () => {
    const box = show(
      [
        "# Objectif",
        "## Hypothèses",
        "### Interlocuteurs",
        "Un texte **gras** et *italique*.",
        "- un\n- deux",
        "1. premier\n2. second",
        "[La note](https://example.com/note) et [écrire](mailto:pmo@example.com)",
      ].join("\n\n"),
    );
    // Two levels under the part that shows the text: its own title is above it.
    expect(within(box).getByRole("heading", { level: 3, name: "Objectif" })).toBeInTheDocument();
    expect(within(box).getByRole("heading", { level: 4, name: "Hypothèses" })).toBeInTheDocument();
    expect(
      within(box).getByRole("heading", { level: 5, name: "Interlocuteurs" }),
    ).toBeInTheDocument();
    expect(box.querySelector("strong")).toHaveTextContent("gras");
    expect(box.querySelector("em")).toHaveTextContent("italique");
    const lists = within(box).getAllByRole("list");
    expect(lists.map((list) => list.tagName)).toEqual(["UL", "OL"]);
    expect(within(box).getAllByRole("listitem")).toHaveLength(4);
    const note = within(box).getByRole("link", { name: "La note" });
    expect(note).toHaveAttribute("href", "https://example.com/note");
    expect(note).toHaveAttribute("rel", "noopener noreferrer");
    expect(note).toHaveAttribute("target", "_blank");
    expect(within(box).getByRole("link", { name: "écrire" })).toHaveAttribute(
      "href",
      "mailto:pmo@example.com",
    );
    expect(box).not.toHaveTextContent("**");
  });

  it("shows a heading as a line of text where the part is above the title, no heading nor empty paragraph [US-3740] [#5310]", () => {
    const { container } = render(<MarkdownView text="# Titre" headingsAsText />);
    const box = container.firstElementChild;
    expect(box).toHaveTextContent("Titre");
    expect(within(container).queryByRole("heading")).toBeNull();
    const paragraphs = container.querySelectorAll("p");
    expect(paragraphs).toHaveLength(1);
    expect(paragraphs[0]).toHaveTextContent("Titre");
  });

  it.each([
    ["a script", "Avant\n\n<script>alert(1)</script>\n\nAprès"],
    ["an inline script", "Avant <script>alert(1)</script> après"],
    ["an image that runs", 'Avant <img src="x" onerror="alert(1)"> après'],
    ["raw HTML", 'Avant <iframe src="https://example.com"></iframe> <b>après</b>'],
    ["a link to javascript in HTML", 'Avant <a href="javascript:alert(1)">piège</a> après'],
    ["an image of Markdown", "Avant ![x](https://example.com/x.png) après"],
  ])("never renders %s [US-3740]", (_case, text) => {
    const box = show(text);
    expect(box.querySelector("script, img, iframe, a, b")).toBeNull();
    // What is left of it, if anything, is text: no element, no attribute that runs.
    expect(box.innerHTML).not.toMatch(/<script|onerror|javascript:/);
    expect(box).toHaveTextContent("Avant");
  });

  it.each([
    "javascript:alert(1)",
    "JavaScript:alert(1)",
    "java%0Ascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
    "/projects",
    "//example.com",
    "#top",
    "example.com",
  ])("shows a link to %s as its text [US-3740]", (href) => {
    const box = show(`Un [piège](${href}) ici`);
    expect(within(box).queryByRole("link")).toBeNull();
    expect(box).toHaveTextContent("Un piège ici");
  });

  it("shows an autolink to javascript as its text [US-3740]", () => {
    const box = show("Voir <javascript:alert(1)> ici");
    expect(within(box).queryByRole("link")).toBeNull();
    expect(box.querySelector("[href]")).toBeNull();
    expect(box).toHaveTextContent("Voir javascript:alert(1) ici");
  });

  it("shows an address written in full as a link, as GitHub does [US-3740]", () => {
    const box = show("Voir https://example.com/note ici");
    expect(within(box).getByRole("link", { name: "https://example.com/note" })).toHaveAttribute(
      "rel",
      "noopener noreferrer",
    );
  });

  it("passes the rules of axe [US-3740]", async () => {
    await expectAccessible(show("# Objectif\n\n- un\n\n[lien](https://example.com)"));
  });
});
