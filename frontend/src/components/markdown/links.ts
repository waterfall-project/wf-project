// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The addresses a link of a text written in Markdown may lead to (US-3740): `http`, `https` or
 * `mailto`, written in full. Read by the view, which renders any other link as its text, and by the
 * editor, which neither reads nor writes any other as a link. Without a directive: both sides of the
 * front read it.
 */

/** The schemes a link may have, as `URL.protocol` writes them. */
const SCHEMES: ReadonlySet<string> = new Set(["http:", "https:", "mailto:"]);

/**
 * Whether a link may lead to this address: an absolute address of `http`, `https` or `mailto`.
 * The address is read as a browser reads an `href` — spaces and controls at its ends dropped, a tab
 * or a line break within it ignored —, so that `java\nscript:` is read as the browser would run it,
 * and refused. A relative address is refused too: in a text that a page or a form shows, its target
 * depends on where it is shown, and `//host` leaves the application.
 */
export function isSafeHref(href: string | null | undefined): href is string {
  if (href === null || href === undefined) {
    return false;
  }
  try {
    return SCHEMES.has(new URL(href).protocol);
  } catch {
    return false;
  }
}

/** The characters that would end the address of a link in Markdown, and how they are encoded. */
const BREAKING: Readonly<Record<string, string>> = {
  " ": "%20",
  "(": "%28",
  ")": "%29",
  "<": "%3C",
  ">": "%3E",
};

/**
 * An address typed for a link, as the Markdown writes it: trimmed, a space or a parenthesis encoded
 * — `[text](https://a.b/c d)` would end the link at the space and show the rest as text. The browser
 * reads the encoded address as the typed one.
 */
export function typedHref(address: string): string {
  return address.trim().replace(/[ ()<>]/g, (character) => BREAKING[character] ?? character);
}
