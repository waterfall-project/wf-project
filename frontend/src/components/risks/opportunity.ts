// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a risk of negative severity is: an opportunity (WF-RIS-0080, WF-RIS-0040). The server gives
 * it a provision of nought and places it at the lowest level of severity of the matrix; the screens
 * only say it, by this one reading of the sign of the severity the risk carries.
 */

/**
 * Whether a severity, as the server gives it, is negative: the sign of the number, read on its text
 * — « -0.00 » is nought, not an opportunity. No amount is computed.
 */
export function isOpportunity(severity: string): boolean {
  // Read on the text, never through a float: a minus sign and one digit that is not nought.
  return /^\s*-/.test(severity) && /[1-9]/.test(severity);
}
