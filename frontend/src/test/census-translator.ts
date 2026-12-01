// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A type of translator without namespace that lives in another module than the one that uses it:
 * `client-namespaces.test.ts` imports it in a sample, to check that the census follows the alias.
 */
import type { useTranslations } from "next-intl";

/** A translator without namespace. */
export type Translator = ReturnType<typeof useTranslations>;
