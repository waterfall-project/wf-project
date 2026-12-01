// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the tooltip of the command of a box says the whole text the box cuts (US-3780, #5326).
 * It lives in the page — Playwright serialises it, so it holds no import and no helper — and is
 * tried alone against a document (`tooltip-told.dom.test.tsx`).
 *
 * Only a tooltip that is open counts (`delayed-open` or `instant-open`: one in its exit animation
 * is closed, and still in the document), and only the one the control of the box describes
 * (`aria-describedby`, which Radix sets to the id of its content, or of the hidden copy nested in
 * it, while it is open): another
 * target's tooltip left in the document does not tell this box. The box is told when a line of
 * that tooltip (or one side of its "code — label") is its text, never by a substring of the lot.
 */
export function toldByItsTooltip(el: Element): boolean {
  const norm = (text: string | null) => (text ?? "").replace(/\s+/g, " ").trim();
  const control = el.closest("button, [role=button]");
  if (control === null) {
    // A box of the page: its own `title`, not one of an ancestor.
    return el.getAttribute("title") === el.textContent;
  }
  if (el.closest("[title]") !== null) {
    return false;
  }
  // The tooltip the control describes: Radix gives its id to the content itself (no `aria-label`)
  // or to a hidden copy of the `aria-label` nested in it.
  const said = (control.getAttribute("aria-describedby") ?? "")
    .split(/\s+/)
    .filter(Boolean)
    .flatMap((id) => {
      const tip = document.getElementById(id)?.closest('[data-slot="tooltip-content"]');
      return tip === null || tip === undefined ? [] : [tip];
    })
    .filter((tip) =>
      ["delayed-open", "instant-open"].includes(tip.getAttribute("data-state") ?? ""),
    );
  const whole = norm(el.textContent);
  // The box is told when one line of the open tooltip, or one side of its "code — label", is it.
  return said.some((tip) =>
    [tip, ...Array.from(tip.querySelectorAll("*"))].some((line) => {
      const text = norm(line.textContent);
      return text === whole || text.split(" — ").some((part) => part === whole);
    }),
  );
}
