// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How a text written in Markdown is drawn (US-3740), the same in the view and in the editor, so that
 * a text reads as it was written: the tokens of the charter, without an ornament. The base styles of
 * Tailwind take the marks of lists and the sizes of headings away; these classes, set on the box of
 * the text, give them back.
 */

/** The classes of the box of a text: its blocks spaced, its lists marked, its links underlined. */
export const MARKDOWN_TEXT =
  "space-y-2 text-sm leading-relaxed break-words " +
  "[&_ul]:list-disc [&_ul]:space-y-1 [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:space-y-1 [&_ol]:pl-5 " +
  "[&_a]:rounded-sm [&_a]:text-primary [&_a]:underline [&_a]:underline-offset-2 [&_a]:outline-none " +
  "[&_a:focus-visible]:ring-2 [&_a:focus-visible]:ring-ring " +
  "[&_blockquote]:border-l-2 [&_blockquote]:pl-3 [&_blockquote]:text-muted-foreground " +
  "[&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:text-xs " +
  "[&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:px-2 [&_th]:py-1 " +
  "[&_th]:text-left [&_th]:font-medium [&_td]:border [&_td]:px-2 [&_td]:py-1 [&_td]:align-top";

/**
 * The classes of a heading, by its level in the Markdown (`#`, `##`, `###`, and the deeper ones
 * alike): the view renders it two levels under the part that shows it, the editor at its own level,
 * and both draw it by the level the text gives it.
 */
export const HEADING_CLASSES = {
  1: "text-lg font-semibold",
  2: "text-base font-semibold",
  3: "text-sm font-semibold",
  4: "text-sm font-medium",
} as const;

/** The same classes, set by the editor on the headings it holds, which keep their own level. */
export const EDITOR_HEADINGS =
  "[&_h1]:text-lg [&_h1]:font-semibold [&_h2]:text-base [&_h2]:font-semibold " +
  "[&_h3]:text-sm [&_h3]:font-semibold";
