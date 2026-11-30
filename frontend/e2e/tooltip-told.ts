// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the tooltip of the command of a box says the whole text the box cuts (US-3780, #5326).
 * It lives in the page — Playwright serialises it, so it holds no import and no helper — and is
 * tried alone against a document (`tooltip-told.dom.test.ts`).
 *
 * Only a tooltip that is open counts (`delayed-open` or `instant-open`: one in its exit animation
 * is closed, and still in the document), and only the one the control of the box describes
 * (`aria-describedby`, which Radix sets to its hidden `role="tooltip"` while it is open): another
 * target's tooltip left in the document does not tell this box. Its text is compared by equality,
 * on the one copy Radix keeps for assistive technologies, never by a substring.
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
  const described = (control.getAttribute("aria-describedby") ?? "").split(/\s+/).filter(Boolean);
  return Array.from(
    document.querySelectorAll(
      '[data-slot="tooltip-content"][data-state="delayed-open"], [data-slot="tooltip-content"][data-state="instant-open"]',
    ),
  ).some((tip) =>
    Array.from(tip.querySelectorAll('[role="tooltip"]')).some(
      (said) => described.includes(said.id) && norm(said.textContent) === norm(el.textContent),
    ),
  );
}
