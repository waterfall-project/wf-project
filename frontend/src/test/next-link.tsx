// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The link of Next as a test reads it (US-5730): an anchor that says what it was told of
 * prefetching, `data-prefetch`, `undefined` when nothing was. A test puts it in the place of
 * next/link (`vi.mock`).
 */
import type { ComponentProps } from "react";

/** An anchor in the place of the link of Next. */
export default function Link({
  href,
  prefetch,
  children,
  ...props
}: Omit<ComponentProps<"a">, "href"> & {
  readonly href: string;
  readonly prefetch?: boolean | null;
}) {
  return (
    <a {...props} href={href} data-prefetch={String(prefetch)}>
      {children}
    </a>
  );
}
