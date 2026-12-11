// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colour of a label on a colour the user chose (US-4300, WF-PLA-0140-A): light or dark, by the
 * relative luminance of WCAG 2. Of white and black, the one that contrasts the more with the
 * colour is taken; whatever the colour, that contrast is at least 4.58:1, above the 4.5:1 of the
 * level AA. A dark ink short of black would not keep it on the mid tones (a `#0a0a0a` gives 4.45:1
 * where the two inks meet), so the inks are the two ends.
 */

import { DARK_INK, FRIEZE_BACKGROUNDS, GRAPHIC_CONTRAST, LIGHT_INK } from "./color-palette";

/** A colour the contract accepts: `#rrggbb`, in lower case (`^#[0-9a-f]{6}$`). */
export const HEX_COLOR = /^#[0-9a-f]{6}$/;

/** The tint of a label: the ink is light on a dark colour, dark on a light one. */
export type LabelTint = "light" | "dark";

/** Whether a text is a colour of the contract. */
export function isHexColor(text: string): boolean {
  return HEX_COLOR.test(text);
}

/**
 * The colour a text types, in the form of the contract: `#rrggbb` or `rrggbb` or the short
 * `#rgb`, in any case; `undefined` when it is none of them.
 */
export function normalizeHexColor(text: string): string | undefined {
  const bare = text.trim().replace(/^#/, "").toLowerCase();
  const full = /^[0-9a-f]{3}$/.test(bare) ? bare.replace(/./g, "$&$&") : bare;
  const hex = `#${full}`;
  return isHexColor(hex) ? hex : undefined;
}

/** The linear value of one channel of the sRGB, from 0 to 255 (WCAG 2, relative luminance). */
function linear(channel: number): number {
  const unit = channel / 255;
  return unit <= 0.03928 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4;
}

/** The relative luminance of a `#rrggbb` colour, from 0 (black) to 1 (white). */
export function relativeLuminance(hex: string): number {
  if (!isHexColor(hex)) {
    throw new Error(`not a colour of the contract: ${hex}`);
  }
  const red = Number.parseInt(hex.slice(1, 3), 16);
  const green = Number.parseInt(hex.slice(3, 5), 16);
  const blue = Number.parseInt(hex.slice(5, 7), 16);
  return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue);
}

/** The contrast ratio of two `#rrggbb` colours, from 1 to 21 (WCAG 2). */
export function contrastRatio(first: string, second: string): number {
  const a = relativeLuminance(first);
  const b = relativeLuminance(second);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

/** The tint of a label on a `#rrggbb` colour: the ink that contrasts the more with it. */
export function labelTint(background: string): LabelTint {
  return contrastRatio(background, LIGHT_INK) >= contrastRatio(background, DARK_INK)
    ? "light"
    : "dark";
}

/**
 * Whether a line of a `#rrggbb` colour needs a rim of the ink of the charter: its contrast with
 * the background of the frieze, in either mode, is under 3:1 (WCAG 1.4.11).
 */
export function needsRim(colour: string): boolean {
  return FRIEZE_BACKGROUNDS.some(
    (background) => contrastRatio(colour, background) < GRAPHIC_CONTRAST,
  );
}

/** The ink of a label on a `#rrggbb` colour. */
export function labelInk(background: string): string {
  return labelTint(background) === "light" ? LIGHT_INK : DARK_INK;
}
