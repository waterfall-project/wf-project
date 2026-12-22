// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The focus of the link to another page of a list, kept when the link leaves with the page it
 * turns from (US-4810, #7121): at an end of the list « Précédent » or « Suivant » turns inert, and
 * the way back to the first page goes with the page past the end. The focus would fall on the
 * document; it goes to the list, or else to the title of the screen. A module without a directive,
 * the ref of a client component.
 */

/** The named lists that hold the link, the nearest first, then the title of the screen. */
function targetsOf(link: HTMLElement): HTMLElement[] {
  const targets: HTMLElement[] = [];
  for (let at = link.parentElement; at !== null; at = at.parentElement) {
    if (at.matches("section[aria-label]")) {
      targets.push(at);
    }
  }
  const title = document.querySelector("h1");
  return title === null ? targets : [...targets, title];
}

/**
 * The `ref` of a link that may leave with its page. It gives the focus on only when the link is
 * removed while it holds it, and nothing else has taken it since: never at the load of a page, nor
 * from someone who moved it while the page was read. The page stays where it was scrolled.
 */
export function keepFocusOnLeave(link: HTMLElement | null): (() => void) | undefined {
  if (link === null) {
    return undefined;
  }
  return () => {
    // Detached before it is removed: it still holds the focus, or never had it.
    if (document.activeElement !== link) {
      return;
    }
    const targets = targetsOf(link);
    // Once the whole commit is made: the link is gone, or was only attached anew.
    queueMicrotask(() => {
      const active = document.activeElement;
      if (link.isConnected || (active !== null && active !== document.body && active !== link)) {
        return;
      }
      const target = targets.find((element) => element.isConnected);
      if (target !== undefined) {
        // Reached by this only, never by Tab.
        if (!target.hasAttribute("tabindex")) {
          target.tabIndex = -1;
        }
        target.focus({ preventScroll: true });
      }
    });
  };
}
