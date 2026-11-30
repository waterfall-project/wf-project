// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the editor of Markdown knows (US-3740): headings of three levels, bold, italic, bulleted and
 * numbered lists, links — and nothing else. Every other node and mark of the starter kit is turned
 * off, so that the schema itself keeps out what the editor does not write: a raw block, an image, a
 * script read from the Markdown find no node to land in and are dropped. A link leads only to an
 * address `isSafeHref` admits, however it comes — read from the Markdown, from pasted HTML, typed or
 * pasted —; any other is kept as its text.
 */
import Link from "@tiptap/extension-link";
import { ListItem } from "@tiptap/extension-list";
import { Markdown } from "@tiptap/markdown";
import StarterKit from "@tiptap/starter-kit";

import { isSafeHref } from "./links";

/**
 * The link of the editor. The extension checks an address on every path but one: a link read from
 * the Markdown keeps its address as written (`parseMarkdown`), so that `[x](javascript:…)` would be
 * written back as it came. Here it comes back as its text alone.
 */
const SafeLink = Link.extend({
  parseMarkdown: (token, helpers) => {
    const content = helpers.parseInline(token.tokens ?? []);
    const href: unknown = token.href;
    const title: unknown = token.title;
    if (typeof href !== "string" || !isSafeHref(href)) {
      return content;
    }
    return helpers.applyMark("link", content, {
      href,
      title: typeof title === "string" ? title : null,
    });
  },
}).configure({
  // The editor edits a link: a click places the caret in it rather than leaving the page.
  openOnClick: false,
  // A typed address stays text until it is made a link by the toolbar: no text changes behind
  // the writer's back.
  autolink: false,
  isAllowedUri: (url) => isSafeHref(url),
  HTMLAttributes: { rel: "noopener noreferrer", target: null },
});

/**
 * The item of a list, without the Tab and Shift-Tab of the extension: they nest and lift an item,
 * which would write a nested list the editor does not announce, and keep Tab in the text. Without
 * them Tab leaves the field, as it does everywhere else.
 */
const FlatListItem = ListItem.extend({
  addKeyboardShortcuts() {
    const shortcuts = { ...this.parent?.() };
    delete shortcuts.Tab;
    delete shortcuts["Shift-Tab"];
    return shortcuts;
  },
});

/** The extensions of the editor: the starter kit, cut down, the safe link, and the Markdown. */
export const EXTENSIONS = [
  StarterKit.configure({
    blockquote: false,
    code: false,
    codeBlock: false,
    hardBreak: false,
    horizontalRule: false,
    strike: false,
    underline: false,
    // A paragraph kept after a final heading would be written as a blank line at the end.
    trailingNode: false,
    link: false,
    listItem: false,
    heading: { levels: [1, 2, 3] },
  }),
  FlatListItem,
  SafeLink,
  Markdown,
];
