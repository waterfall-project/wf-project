// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colour picker (US-4300, decision of the author of 2026-12-08: no library, no component of a
 * third-party registry): the palette of named hues as swatches in a radio group, which the arrows
 * walk and Tab leaves; the colour field of the browser; a hexadecimal field; and « Default
 * colour », which takes the colour away. A colour is `#rrggbb` in lower case, the pattern of the
 * contract; none (`undefined`) is the default colour. The check on the chosen swatch tells it
 * without its colour (WF-IHM-0070), in the ink `labelInk` gives.
 */
"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import { RadioGroup as RadioGroupPrimitive } from "radix-ui";
import { useId, useState } from "react";

import { Button } from "./button";
import { PALETTE } from "./color-palette";
import { labelInk, normalizeHexColor } from "./color-tint";
import { Input } from "./input";
import { cn } from "./utils";

/** What the hexadecimal field holds while typed in: the text, and the colour it started from. */
interface Draft {
  readonly from: string | undefined;
  readonly text: string;
}

/** What the picker takes. */
export interface ColorPickerProps {
  /** The colour, `#rrggbb`; none for the default colour. */
  value: string | undefined;
  /** Called with the colour chosen, `#rrggbb`, or `undefined` for the default colour. */
  onChange: (value: string | undefined) => void;
  className?: string;
}

/** The colour of the browser field when no colour is chosen: its own default. */
const NATIVE_FALLBACK = "#000000";

/** A complete colour, which the hexadecimal field takes without waiting for the blur. */
const COMPLETE = /^#[0-9a-fA-F]{6}$/;

/** Choose a colour: a hue of the palette, a free colour, or the default colour. */
export function ColorPicker({ value, onChange, className }: ColorPickerProps) {
  const t = useTranslations("colorPicker");
  const errorId = useId();
  const [draft, setDraft] = useState<Draft | null>(null);
  const editing = draft !== null && draft.from === value ? draft : null;
  const invalid = editing !== null && normalizeHexColor(editing.text) === undefined;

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
        {PALETTE.map((hue) => {
          const name = t(`hues.${hue.key}`);
          return (
            <RadioGroupPrimitive.Item
              key={hue.key}
              value={hue.value}
              aria-label={name}
              title={name}
              style={{ backgroundColor: hue.value, color: labelInk(hue.value) }}
              className="flex size-7 items-center justify-center rounded-full border border-input outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring"
            >
              <RadioGroupPrimitive.Indicator>
                <Check aria-hidden="true" className="size-4" />
              </RadioGroupPrimitive.Indicator>
            </RadioGroupPrimitive.Item>
          );
        })}
      </RadioGroupPrimitive.Root>
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="color"
          aria-label={t("native")}
          value={value ?? NATIVE_FALLBACK}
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
          placeholder={NATIVE_FALLBACK}
          value={editing === null ? (value ?? "") : editing.text}
          onChange={(event) => {
            const text = event.target.value;
            setDraft({ from: value, text });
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
