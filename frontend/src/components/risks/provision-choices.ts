// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the form of a risk chooses its provision among (`provision-options.ts` reads it on the
 * server), and the rule that says which of the choices the form asks (WF-RIS-0010, EP-14/L42p,
 * #786): the category when the risk has more than one to choose — one alone is retained without
 * being asked —, the sub-project and the task when the project has any. Pure, and neither server
 * nor client: the page reads, the form asks.
 */

/** A choice of the form: what it writes, and what it says. */
export interface ProvisionChoice {
  readonly id: string;
  readonly label: string;
}

/** What the form of a risk chooses its provision among. */
export interface ProvisionOptions {
  /** The active categories of the type provision for risks. */
  readonly categories: readonly ProvisionChoice[];
  readonly subprojects: readonly ProvisionChoice[];
  /** The tasks of the main structure of the revision. */
  readonly tasks: readonly ProvisionChoice[];
  /**
   * What the cost line of a declaration is made of; none when the session may not read the
   * categories, and the form then asks no line (US-4990).
   */
  readonly line?: LineOptions | undefined;
}

/** A role a line of hours is written for, with the category it belongs to. */
export interface LineRole extends ProvisionChoice {
  readonly categoryId: string;
}

/**
 * What the cost line a risk is declared with is chosen among (US-4990): the active categories of
 * cost but the provision for risks — which the declaration alone creates (WF-RIS-0010) — and the
 * active roles, as the grid offers a line of the estimate (`makesLines`).
 */
export interface LineOptions {
  readonly categories: readonly ProvisionChoice[];
  readonly roles: readonly LineRole[];
}

/**
 * The categories the form offers for a risk: the active ones, and the one the risk holds already
 * when it is no longer among them (`held`, with its label) — kept so that a modification which does
 * not change the category can show it, and a risk coming back asks for another.
 */
export function categoryChoices(
  categories: readonly ProvisionChoice[],
  held: ProvisionChoice | undefined,
): readonly ProvisionChoice[] {
  return held === undefined || categories.some(({ id }) => id === held.id)
    ? categories
    : [...categories, held];
}
