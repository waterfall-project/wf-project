// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The popover of shadcn/ui, copied into the repository: why a cell of a grid is not entered, told
 * beside it (WF-IHM-0030). Radix gives it the role of a dialog, takes the focus into it as it
 * opens, closes it on Escape or on a click outside, and gives the focus back to its trigger. The
 * surface of the popover token, a border and the one shadow of the charter, which sets a layer
 * over the page apart from it; no animation.
 */
"use client";

import { Popover as PopoverPrimitive } from "radix-ui";
import type { ComponentProps } from "react";

import { givingFocusBack } from "./focus-return";
import { cn } from "./utils";

/** A popover: its trigger and its content. */
export function Popover(props: ComponentProps<typeof PopoverPrimitive.Root>) {
  return <PopoverPrimitive.Root data-slot="popover" {...props} />;
}

/** The control that opens a popover. */
export function PopoverTrigger(props: ComponentProps<typeof PopoverPrimitive.Trigger>) {
  return <PopoverPrimitive.Trigger data-slot="popover-trigger" {...props} />;
}

/**
 * What a popover stands beside when no trigger opens it: the cell of a grid whose refusal the
 * keyboard opens.
 */
export function PopoverAnchor(props: ComponentProps<typeof PopoverPrimitive.Anchor>) {
  return <PopoverPrimitive.Anchor data-slot="popover-anchor" {...props} />;
}

/**
 * What a popover says, over the page, beside its trigger; drawn at the end of the body, or in the
 * `container` given — an element inside a modal dialog, whose lock of the scroll lets only it
 * scroll.
 */
export function PopoverContent({
  className,
  align = "center",
  sideOffset = 4,
  container,
  onCloseAutoFocus,
  ...props
}: ComponentProps<typeof PopoverPrimitive.Content> & {
  readonly container?: ComponentProps<typeof PopoverPrimitive.Portal>["container"] | undefined;
}) {
  return (
    <PopoverPrimitive.Portal container={container}>
      <PopoverPrimitive.Content
        data-slot="popover-content"
        align={align}
        sideOffset={sideOffset}
        onCloseAutoFocus={(event) => {
          onCloseAutoFocus?.(event);
          if (!event.defaultPrevented) {
            givingFocusBack();
          }
        }}
        className={cn(
          "z-50 w-72 rounded-md border bg-popover p-3 text-popover-foreground shadow-md outline-hidden",
          className,
        )}
        {...props}
      />
    </PopoverPrimitive.Portal>
  );
}
