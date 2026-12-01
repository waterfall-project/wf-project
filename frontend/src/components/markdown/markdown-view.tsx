// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A text a user wrote in Markdown, shown formatted (US-3740, US-3750): the description of a task,
 * of a revision. The text is whatever was saved, by the editor of the front, an import or any
 * client of the API, so it is rendered as untrusted: never any raw HTML (`skipHtml`), only the
 * elements of a page of text (`TEXT_ELEMENTS`, those of the help) and headings, and a link only to
 * an address of `http`, `https` or `mailto` (`isSafeHref`), opened apart without the page that
 * opened it (`noopener noreferrer`); any other link shows as its text. Without a directive: a
 * server page and a client panel render it alike.
 */
import type { ReactNode } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import { TEXT_ELEMENTS } from "./elements";
import { HEADING_CLASSES, MARKDOWN_TEXT } from "./markdown-classes";
import { isSafeHref } from "./links";

/** The elements a text is rendered in: those of a page of text, and its six levels of headings. */
const ALLOWED = [...TEXT_ELEMENTS, "h1", "h2", "h3", "h4", "h5", "h6"];

/**
 * A heading of the text, two levels under the one of the part that shows it (`HEADING_CLASSES`) —
 * or, for a part that comes before the title of its page, a line of text with the look of one, so
 * that the outline of the page skips no level.
 */
function heading(level: 1 | 2 | 3 | 4, asText: boolean) {
  return function Heading({ children }: { readonly children?: ReactNode }) {
    const className = HEADING_CLASSES[level];
    if (asText) {
      return <p className={className}>{children}</p>;
    }
    switch (level) {
      case 1:
        return <h3 className={className}>{children}</h3>;
      case 2:
        return <h4 className={className}>{children}</h4>;
      case 3:
        return <h5 className={className}>{children}</h5>;
      case 4:
        return <h6 className={className}>{children}</h6>;
    }
  };
}

/** The elements the text is rendered with: its headings as such, or as lines of text. */
function componentsOf(asText: boolean): Components {
  return {
    a: ({ href, children }) =>
      isSafeHref(href) ? (
        <a href={href} target="_blank" rel="noopener noreferrer">
          {children}
        </a>
      ) : (
        <span>{children}</span>
      ),
    h1: heading(1, asText),
    h2: heading(2, asText),
    h3: heading(3, asText),
    h4: heading(4, asText),
    h5: heading(4, asText),
    h6: heading(4, asText),
  };
}

const COMPONENTS = componentsOf(false);
const COMPONENTS_AS_TEXT = componentsOf(true);

/** A text written in Markdown, shown formatted, never with its raw HTML nor an unsafe link. */
export function MarkdownView({
  text,
  headingsAsText = false,
}: {
  readonly text: string;
  /** Show the headings as lines of text, not as elements of heading: for a part above the title. */
  readonly headingsAsText?: boolean;
}) {
  return (
    <div className={MARKDOWN_TEXT}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        allowedElements={ALLOWED}
        unwrapDisallowed
        components={headingsAsText ? COMPONENTS_AS_TEXT : COMPONENTS}
      >
        {text}
      </Markdown>
    </div>
  );
}
