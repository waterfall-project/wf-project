// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The link of Next that keeps the focus of the person who follows it when it leaves with its page
 * (`keepFocusOnLeave`), for a server component, which gives no ref.
 */
"use client";

import Link from "next/link";
import type { ComponentProps } from "react";

import { keepFocusOnLeave } from "./focus-kept";

/** A link to another page of a list, which may leave with the page it turns from. */
export function KeptFocusLink(props: Omit<ComponentProps<typeof Link>, "ref">) {
  return <Link {...props} ref={keepFocusOnLeave} />;
}
