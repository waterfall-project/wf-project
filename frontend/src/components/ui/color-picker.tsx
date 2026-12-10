// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colour picker (US-4300, decision of the author of 2026-12-08: no library, no component of a
 * third-party registry): the palette of named hues as swatches in a radio group, which the arrows
 * walk and Tab leaves; the colour field of the browser; a hexadecimal field; and « Default
 * colour », which takes the colour away. A colour is `#rrggbb` in lower case, the pattern of the
 * contract; none (`undefined`) is the default colour. The swatches are `ColorSwatch`, the one
 * component here that paints a colour of the user.
 */
"use client";

import { useTranslations } from "next-intl";
import { RadioGroup as RadioGroupPrimitive } from "radix-ui";
import { useId, useState } from "react";

import { Button } from "./button";
import { NO_COLOUR, PALETTE } from "./color-palette";
import { ColorSwatch } from "./color-swatch";
import { normalizeHexColor } from "./color-tint";
import { Input } from "./input";
import { cn } from "./utils";

/** What the picker takes. */
export interface ColorPickerProps {
  /** The colour, `#rrggbb`; none for the default colour. */
  value: string | undefined;
  /** Called with the colour chosen, `#rrggbb`, or `undefined` for the default colour. */
  onChange: (value: string | undefined) => void;
  className?: string;
}

/** A complete colour, which the hexadecimal field takes without waiting for the blur. */
const COMPLETE = /^#[0-9a-fA-F]{6}$/;

/** Choose a colour: a hue of the palette, a free colour, or the default colour. */
export function ColorPicker({ value, onChange, className }: ColorPickerProps) {
  const t = useTranslations("colorPicker");
  const errorId = useId();
  const [draft, setDraft] = useState<string | null>(null);
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    // The colour changed, by a swatch, the browser field or the caller: the draft is no longer its.
    setSeen(value);
    setDraft(null);
  }
  const invalid = draft !== null && draft !== "" && normalizeHexColor(draft) === undefined;

  function commit(text: string): void {
    const colour = normalizeHexColor(text);
    if (colour === undefined) {
      return;
    }
    setDraft(null);
    if (colour !== value) {
      onChange(colour);
    }
  }

  return (
    <div data-slot="color-picker" className={cn("grid gap-3", className)}>
      <RadioGroupPrimitive.Root
        aria-label={t("palette")}
        value={value ?? ""}
        onValueChange={onChange}
        className="flex flex-wrap gap-1.5"
      >
        {PALETTE.map((hue) => (
          <ColorSwatch key={hue.key} colour={hue.value} name={t(`hues.${hue.key}`)} />
        ))}
      </RadioGroupPrimitive.Root>
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="color"
          aria-label={t("native")}
          value={value ?? NO_COLOUR}
          title={value === undefined ? t("noColour") : undefined}
          onChange={(event) => {
            onChange(event.target.value.toLowerCase());
          }}
          className="h-8 w-10 shrink-0 cursor-pointer rounded-md border border-input bg-background p-0.5 outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring"
        />
        <Input
          aria-label={t("hex")}
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? errorId : undefined}
          spellCheck={false}
          autoComplete="off"
          maxLength={7}
          placeholder={NO_COLOUR}
          value={draft ?? value ?? ""}
          onChange={(event) => {
            const text = event.target.value;
            setDraft(text);
            if (COMPLETE.test(text)) {
              commit(text);
            }
          }}
          onBlur={(event) => {
            if (normalizeHexColor(event.target.value) === undefined) {
              setDraft(null);
            } else {
              commit(event.target.value);
            }
          }}
          className="w-28 font-mono"
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={value === undefined}
          onClick={() => {
            setDraft(null);
            onChange(undefined);
          }}
        >
          {t("default")}
        </Button>
      </div>
      {invalid ? (
        <p id={errorId} role="alert" className="text-sm text-destructive">
          {t("invalid")}
        </p>
      ) : null}
    </div>
  );
}
