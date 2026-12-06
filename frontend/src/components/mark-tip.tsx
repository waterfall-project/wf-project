// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The tooltip of a mark that no one presses — Σ of a computed value, the bolt of a row a risk came
 * of, the trend of a risk (WF-IHM-0030, WF-IHM-0070, US-3780, #5561): the text it says in a tooltip
 * the pointer over the mark opens, and the keyboard too, by the focus of the cell that bears the
 * mark — the grid is one stop, the mark never takes the focus itself. The text a native `title`
 * said before was reached by the pointer alone (WCAG 1.4.13, 2.1.1). Escape dismisses it until the
 * cell is left and reached again. The mark keeps its own accessible name, which says the same to a
 * reader of the screen; the tooltip, open, describes it.
 *
 * A tooltip is a Radix root, and a grid bears marks by the hundred: it mounts while it is shown
 * alone, as the tooltip of the mark of a difference to a base does (`BaseMark`).
 */
"use client";

import { type ReactElement, useRef } from "react";

import { useMarkShown } from "@/components/mark-shown";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/** The mark given, its text in a tooltip on the pointer and on the focus of its cell. */
export function MarkTip({
  text,
  children,
}: {
  /** What the tooltip says, translated. */
  readonly text: string;
  /** The mark: one image that names itself, which the tooltip describes while it is shown. */
  readonly children: ReactElement;
}) {
  // The span the listeners are on stays whether the tooltip is shown or not: the tooltip mounts
  // inside it.
  const mark = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useMarkShown(mark);
  return (
    <span ref={mark} className="inline-flex shrink-0">
      {open ? (
        // Shown by `open` alone, dismissed by Escape alone: Radix would also close it on the scroll
        // that bringing the cell into view makes, as soon as the focus has opened it.
        <Tooltip open>
          <TooltipTrigger asChild>{children}</TooltipTrigger>
          <TooltipContent
            onEscapeKeyDown={() => {
              setOpen(false);
            }}
          >
            {text}
          </TooltipContent>
        </Tooltip>
      ) : (
        children
      )}
    </span>
  );
}
