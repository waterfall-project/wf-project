// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A text that ends in an ellipsis when its box is short, and bears its whole text as a tooltip
 * (US-3780, #3541, #5249).
 */
"use client";

import { type ReactNode, useState } from "react";

import { cn } from "@/components/ui/utils";

/**
 * A label that ends in an ellipsis when its box is short: on the pointer, it gains the whole text
 * as its tooltip. The tooltip is set as the pointer enters, and only when the label really
 * overflows, so that a label read whole bears none and no cell measures its box before. The
 * title is recomputed at each entry only: a box resized under a pointer that stays keeps the last.
 * Not for the text of a button, which tells its whole text by the tooltip of its command, never by a
 * `title` (`button-title-guard.test.ts`). `className` adds to the box (`block`, `min-w-0`…).
 */
export function TruncatedLabel({
  children,
  className,
}: {
  readonly children: ReactNode;
  readonly className?: string;
}) {
  const [title, setTitle] = useState<string | undefined>(undefined);
  return (
    <span
      className={cn("truncate", className)}
      title={title}
      onMouseEnter={(event) => {
        const box = event.currentTarget;
        setTitle(box.scrollWidth > box.clientWidth ? box.textContent : undefined);
      }}
    >
      {children}
    </span>
  );
}
