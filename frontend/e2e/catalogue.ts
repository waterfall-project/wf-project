// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reference catalogue, the French one, whole, as the paths read it: its two files assembled
 * as `src/i18n/catalogues.ts` assembles them. That module imports the JSON without the attribute
 * Node asks for, and cannot be loaded here; the two are held equal by
 * `src/i18n/catalogues.test.ts`.
 */
import enums from "../messages/enums.fr.json" with { type: "json" };
import texts from "../messages/fr.json" with { type: "json" };

const catalogue = { ...texts, ...enums };

export default catalogue;
