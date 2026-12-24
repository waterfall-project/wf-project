// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a chart wrote in its drawing: the texts of the SVG ECharts drew, which a test of the options
 * alone cannot see — a label asked for is not a label drawn.
 */

/** The texts of the drawing, in the order of the SVG; nothing while the chart is not drawn. */
export function drawnTexts(drawing: Element): readonly string[] {
  return [...drawing.querySelectorAll("text")].map((text) => text.textContent);
}

/**
 * The level totals drawn that say one of `written`: how many, and the pairs of them that cover one
 * another. A level text is centred on its anchor; its width, which happy-dom cannot measure, is
 * taken at 8 px a character, what figures of 12 px take.
 */
export function levelTotals(drawing: Element, written: readonly string[]) {
  const said = new Set(written);
  const boxes = [...drawing.querySelectorAll("text")]
    .filter((text) => said.has(text.textContent))
    .flatMap((text) => {
      const transform = text.getAttribute("transform") ?? "";
      if (!transform.startsWith("translate")) {
        return [];
      }
      const [x = NaN, y = NaN] = (transform.match(/-?[\d.]+/g) ?? []).map(Number);
      return [{ x, y, half: text.textContent.length * 4 }];
    });
  const covering = boxes.flatMap((box, rank) =>
    boxes
      .slice(rank + 1)
      .filter(
        (other) =>
          Math.abs(box.x - other.x) < box.half + other.half && Math.abs(box.y - other.y) < 12,
      ),
  );
  return { drawn: boxes.length, covering: covering.length };
}

/**
 * The upright totals drawn that say one of `written`: how many, and the pairs of them that cover
 * one another. An upright text rises from its anchor, its figures of 10 px some 7 px wide; its
 * length, which happy-dom cannot measure, is taken at 5 px a character.
 */
export function uprightTotals(drawing: Element, written: readonly string[]) {
  const said = new Set(written);
  const boxes = [...drawing.querySelectorAll("text")]
    .filter((text) => said.has(text.textContent))
    .flatMap((text) => {
      const transform = text.getAttribute("transform") ?? "";
      if (!transform.startsWith("matrix")) {
        return [];
      }
      const [x = NaN, y = NaN] = (transform.match(/-?[\d.]+/g) ?? []).map(Number).slice(-2);
      return [{ x, top: y - text.textContent.length * 5, bottom: y }];
    });
  const covering = boxes.flatMap((box, rank) =>
    boxes
      .slice(rank + 1)
      .filter(
        (other) =>
          Math.abs(box.x - other.x) < 7 && box.top < other.bottom && other.top < box.bottom,
      ),
  );
  return { drawn: boxes.length, covering: covering.length };
}
