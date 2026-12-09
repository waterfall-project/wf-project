// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The focus a menu or a popover gives back to its trigger as it closes (US-4280). Radix does it
 * on its own, and the tooltip of the trigger opens on that focus as on the focus of the keyboard:
 * it would stay open, under the bar, over the first row of the grid, until the focus leaves the
 * button. The focus given back is no arrival on the button — the user did not go there — and
 * the tooltip of the button waits for the pointer or for a key (`CommandTooltip`).
 */

let giving = false;

/** Tell that the focus is about to be given back: the next `focus` event is that one. */
export function givingFocusBack(): void {
  giving = true;
  // A trigger the focus never reaches (a custom `onCloseAutoFocus`) must not keep the flag.
  window.setTimeout(() => {
    giving = false;
  }, 0);
}

/** Whether the focus event being handled is the one a menu or a popover gives back; read once. */
export function takeFocusBack(): boolean {
  const was = giving;
  giving = false;
  return was;
}
