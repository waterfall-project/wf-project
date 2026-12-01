// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent } from "@testing-library/react";

/**
 * Press the decimal key of the numeric pad on an element: `user-event` has no such key in its
 * map, and a keyboard of another language types a point there (#4941). The key is a point, as
 * on a keyboard of the English layout, and its code is the one the handler reads.
 */
export function pressPadDecimal(
  element: Element,
  modifiers: { ctrlKey?: boolean; key?: string; isComposing?: boolean } = {},
): boolean {
  return fireEvent.keyDown(element, { key: ".", code: "NumpadDecimal", ...modifiers });
}
