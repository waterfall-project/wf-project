// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The initials of an account, which its avatar shows when it has no image, or until its image is
 * loaded (WF-ADM-0080): from its first and last names — the menu of the account, the screen of its
 * avatar, the table of the accounts —, or from the name the API gives it where it gives no other —
 * a contributor of a project (`Contributor.display_name`). A technical account is named by its
 * label (WF-ADM-0210). An anonymised account has no name, and
 * no initials (WF-ADM-0060).
 */
import type { components } from "@/api/generated/schema";

/** What the initials are made of: the name of the account. */
export type NamedAccount = Pick<
  components["schemas"]["User"],
  "first_name" | "last_name" | "label"
>;

/**
 * The initials of a name, in the case of the language: a letter of each part; none without one. A
 * technical account has a label in place of a name: the initials of its label (WF-ADM-0210).
 */
export function initials(account: NamedAccount, locale: string): string {
  if (account.label !== null) {
    return nameInitials(account.label, locale);
  }
  const first = (text: string | null) => Array.from(text?.trim() ?? "")[0] ?? "";
  return `${first(account.first_name)}${first(account.last_name)}`.toLocaleUpperCase(locale);
}

/**
 * The initials of the name the API gives an account, its first name followed by its last name: the
 * first letter of its first and of its last word, in the case of the language; none without a name.
 *
 * It assumes `display_name` is written first name then last name, which the contract does not
 * fix (it gives one string). So it can differ from {@link initials}, which has the two names
 * apart: « Anne Marie Le Gall » (first name « Anne Marie », last name « Le Gall ») gives « AG »
 * here and « AL » there. The contributors have no other name to draw from.
 */
export function nameInitials(name: string | null, locale: string): string {
  const words =
    name
      ?.trim()
      .split(/\s+/)
      .filter((word) => word !== "") ?? [];
  const first = (word: string | undefined) => Array.from(word ?? "")[0] ?? "";
  const last = words.length > 1 ? words[words.length - 1] : undefined;
  return `${first(words[0])}${first(last)}`.toLocaleUpperCase(locale);
}
