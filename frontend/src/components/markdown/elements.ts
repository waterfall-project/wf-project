// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The elements a text written in Markdown is rendered in, the same for the pages of the help
 * (`help-markdown.tsx`, US-0580) and for the texts a user writes (`markdown-view.tsx`, US-3740):
 * those of a page of text, without an image, a raw block or anything that runs. Each adds its own
 * headings. Without a directive: a server and a client component read it alike.
 */

/** The elements of a page of text, headings apart; any other is dropped, its text kept. */
export const TEXT_ELEMENTS: readonly string[] = [
  "p",
  "a",
  "strong",
  "em",
  "del",
  "code",
  "ul",
  "ol",
  "li",
  "blockquote",
  "table",
  "thead",
  "tbody",
  "tr",
  "th",
  "td",
  "br",
  "hr",
];
