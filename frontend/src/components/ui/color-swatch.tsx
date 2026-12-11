// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * One swatch of the colour picker (US-4300): a round of the colour of a hue, which is data and no
 * part of the charter, so it is painted by `style`; the check on the chosen one tells it without
 * its colour (WF-IHM-0070), in the ink `labelInk` gives. The only component of the picker that
 * paints a colour of the user, and so the only one the colour guard lets do it.
 */
"use client";

import { Check } from "lucide-react";
import { RadioGroup as RadioGroupPrimitive } from "radix-ui";

import { labelInk } from "./color-tint";
import { RADIO_FOCUS } from "./radio-group";
import { cn } from "./utils";

/** What a swatch takes: its colour `#rrggbb`, and its name, which never leaves it. */
export interface ColorSwatchProps {
  /** The colour, `#rrggbb`; also the value of the radio. */
  colour: string;
  /** The name of the hue, in the language of the user. */
  name: string;
}

/** A value of the radio group of the picker, painted in its colour. */
export function ColorSwatch({ colour, name }: ColorSwatchProps) {
  return (
    <RadioGroupPrimitive.Item
      value={colour}
      aria-label={name}
      title={name}
      style={{ backgroundColor: colour, color: labelInk(colour) }}
      className={cn(
        "flex size-7 items-center justify-center rounded-full border border-input",
        RADIO_FOCUS,
      )}
    >
      <RadioGroupPrimitive.Indicator>
        <Check aria-hidden="true" className="size-4" />
      </RadioGroupPrimitive.Indicator>
    </RadioGroupPrimitive.Item>
  );
}
