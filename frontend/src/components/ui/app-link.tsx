// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The link of the front: the link of Next, its prefetching off by default (US-5730). Left on,
 * every link in view asks for the page it leads to, whose layout reads the account and the project
 * from the API: a page of a grid sent three times the requests its own reading takes. Nothing is
 * gained by it, the router reusing no dynamic page (`staleTimes.dynamic`, `next.config.ts`).
 *
 * ESLint refuses `next/link` everywhere but here (`eslint.config.mjs`). A link that must prefetch
 * asks for it by `prefetch`, and writes its reason beside; none does today.
 */
import Link from "next/link";
import type { ComponentProps } from "react";

/** The properties of the link of Next. */
export type AppLinkProps = ComponentProps<typeof Link>;

/** A link to a page of the front, which prefetches nothing unless asked. */
export function AppLink({ prefetch = false, ...props }: AppLinkProps) {
  return <Link prefetch={prefetch} {...props} />;
}
