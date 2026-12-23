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
