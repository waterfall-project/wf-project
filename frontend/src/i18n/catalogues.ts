// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The catalogues of texts, one per offered language: French, the reference, and English, its
 * twin. Each is written in two files of `messages/`, assembled here: `<language>.json`, and
 * `enums.<language>.json`, which holds the namespace `enums` alone, the labels of the values the
 * contract enumerates; the tests of the back read that file and not the other (US-5580). A reader
 * of a whole catalogue takes it from here, or, in the paths of `e2e/`, from `e2e/catalogue.ts`:
 * one file read alone lacks a part of the texts.
 *
 * next-intl is typed by the reference (`next-intl.d.ts`): a key the code uses and the French
 * catalogue lacks fails `make typecheck-front`, and the English one must have every key of the
 * French one to be assigned here.
 */
import en from "../../messages/en.json";
import enEnums from "../../messages/enums.en.json";
import frEnums from "../../messages/enums.fr.json";
import fr from "../../messages/fr.json";

import type { Locale } from "./locale";

const FRENCH = { ...fr, ...frEnums };

/** The texts of the interface, shaped as the reference catalogue. */
export type Catalogue = typeof FRENCH;

/** The catalogue of each offered language. */
export const CATALOGUES: Readonly<Record<Locale, Catalogue>> = {
  fr: FRENCH,
  en: { ...en, ...enEnums },
};
