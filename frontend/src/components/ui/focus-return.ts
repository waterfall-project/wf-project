// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The focus a surface gives back as it closes (US-4280, US-4810): a menu, a popover, a dialog, an
 * alert dialog, a sheet, a context menu. Radix gives it back on its own, or the caller does in its
 * `onCloseAutoFocus`, and the tooltip of the control that takes it opens on that focus as on the
 * focus of the keyboard: it would stay open, under the bar, over the first row of the grid, until
 * the focus leaves the button. The focus given back is no arrival on the button — the user did not
 * go there — and the tooltip of the button waits for the pointer or for a key (`TooltipTrigger`).
 *
 * Every surface of `ui/` that gives the focus back passes its `onCloseAutoFocus` through
 * `givingFocusBack`; a caller has nothing to tell.
 */

let giving = false;

/**
 * The `onCloseAutoFocus` of a surface, which tells the focus given back before the caller's own
 * runs: the caller may give it back itself, and prevent the return of Radix.
 *
 * Both returns are made at once, in the task that closes the surface. What is told is forgotten as
 * that task ends, before any key or press is handled: a surface that gives nothing back — left by a
 * press outside, or for another surface — never silences the next arrival of the keyboard.
 */
export function givingFocusBack(
  onCloseAutoFocus: ((event: Event) => void) | undefined,
): (event: Event) => void {
  return (event) => {
    giving = true;
    queueMicrotask(() => {
      giving = false;
    });
    onCloseAutoFocus?.(event);
  };
}

/** Whether the focus event being handled is one a surface gives back as it closes. */
export function isFocusGivenBack(): boolean {
  return giving;
}
