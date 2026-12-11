// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The palette of the colour picker (US-4300): a few more than thirty hues, each with a name that
 * the catalogue translates (`colorPicker.hues.<key>`), so that a swatch is told by its name and
 * never by its colour alone (WF-IHM-0070). Values are `#rrggbb` in lower case, as the contract
 * wants them.
 */

import type { Catalogue } from "@/i18n/catalogues";

/** The key of the name of a hue in the catalogue: every hue has a name, in both languages. */
export type HueKey = keyof Catalogue["colorPicker"]["hues"];

/** The colour of the browser field when no colour is chosen: its own default, black. */
export const NO_COLOUR = "#000000";

/** The ink of a label on a dark colour. */
export const LIGHT_INK = "#ffffff";
/**
 * The ink of a label on a light colour. A literal of its own: the black of the field of the
 * browser (`NO_COLOUR`) is a fallback that may change, the ink is a contrast that must not (#6156).
 */
export const DARK_INK = "#000000";

/**
 * The backgrounds of the frieze in the charter, light and dark mode (`--background`,
 * `theme/globals.css`; `contrast.test.ts` holds the two together). The line of a milestone is
 * judged against both, as no component asks which mode shows.
 */
export const FRIEZE_BACKGROUNDS: readonly string[] = ["#f3f5f8", "#0b111b"];

/** The least contrast a graphic that carries meaning keeps with its background (WCAG 1.4.11). */
export const GRAPHIC_CONTRAST = 3;

/** One hue of the palette. */
export interface Hue {
  /** The key of its name in the catalogue. */
  readonly key: HueKey;
  /** Its colour, `#rrggbb`. */
  readonly value: string;
}

/** The hues, from the reds to the greys. */
export const PALETTE: readonly Hue[] = [
  { key: "red", value: "#dc2626" },
  { key: "darkRed", value: "#991b1b" },
  { key: "coral", value: "#fb7185" },
  { key: "pink", value: "#ec4899" },
  { key: "lightPink", value: "#f9a8d4" },
  { key: "fuchsia", value: "#c026d3" },
  { key: "purple", value: "#7e22ce" },
  { key: "violet", value: "#8b5cf6" },
  { key: "indigo", value: "#4f46e5" },
  { key: "navy", value: "#1e3a8a" },
  { key: "blue", value: "#2563eb" },
  { key: "lightBlue", value: "#60a5fa" },
  { key: "sky", value: "#0ea5e9" },
  { key: "cyan", value: "#06b6d4" },
  { key: "teal", value: "#14b8a6" },
  { key: "mint", value: "#99f6e4" },
  { key: "darkGreen", value: "#166534" },
  { key: "green", value: "#16a34a" },
  { key: "lightGreen", value: "#86efac" },
  { key: "lime", value: "#84cc16" },
  { key: "yellow", value: "#facc15" },
  { key: "amber", value: "#f59e0b" },
  { key: "orange", value: "#f97316" },
  { key: "burntOrange", value: "#c2410c" },
  { key: "brown", value: "#78350f" },
  { key: "sand", value: "#d6b98c" },
  { key: "beige", value: "#f5e6c8" },
  { key: "lightGrey", value: "#d1d5db" },
  { key: "grey", value: "#6b7280" },
  { key: "charcoal", value: "#374151" },
  { key: "black", value: "#000000" },
];
