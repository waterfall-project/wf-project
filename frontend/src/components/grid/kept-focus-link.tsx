// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The link of the front that keeps the focus of the person who follows it when it leaves with its
 * page (`keepFocusOnLeave`), for a server component, which gives no ref.
 */
"use client";

import type { ComponentProps } from "react";

import { AppLink } from "@/components/ui/app-link";

import { keepFocusOnLeave } from "./focus-kept";

/** A link to another page of a list, which may leave with the page it turns from. */
export function KeptFocusLink(props: Omit<ComponentProps<typeof AppLink>, "ref">) {
  return <AppLink {...props} ref={keepFocusOnLeave} />;
}
