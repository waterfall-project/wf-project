// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The text of an item of a menu as a screen reader reads it, for the tests that list what a menu
 * offers: the keys the item shows at its end (`Keys`, US-0580), hidden from a screen reader, which
 * reads them from `aria-keyshortcuts`, left out.
 */
import { screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";

/** The text of an item, without what it hides from a screen reader. */
export function spokenText(item: Element): string {
  return [...item.childNodes]
    .filter((node) => !(node instanceof Element && node.getAttribute("aria-hidden") === "true"))
    .map((node) => node.textContent)
    .join("");
}

/**
 * An item of the menu of a cell, found at its level or, where the grid keeps the gestures of the
 * tasks in the submenu « Structure des tâches » (US-3670), in that submenu, which it opens; none
 * where neither holds it.
 */
export async function queryMenuItemIn(
  menu: HTMLElement,
  name: string | RegExp,
): Promise<HTMLElement | null> {
  const direct = within(menu).queryByRole("menuitem", { name });
  const trigger = within(menu).queryByRole("menuitem", { name: "Structure des tâches" });
  if (direct !== null || trigger === null) {
    return direct;
  }
  await userEvent.click(trigger);
  const submenu = await screen.findByRole("menu", { name: "Structure des tâches" });
  return within(submenu).queryByRole("menuitem", { name });
}

/** The same, and it is there: the item, or an error naming it. */
export async function menuItemIn(menu: HTMLElement, name: string | RegExp): Promise<HTMLElement> {
  const found = await queryMenuItemIn(menu, name);
  if (found === null) {
    throw new Error(`no menu item ${String(name)}`);
  }
  return found;
}
