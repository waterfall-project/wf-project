// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the tooltip of a mark is shown (`MarkTip`): the pointer is over the mark, or the cell
 * that bears it has the focus of the keyboard. It listens to the elements, never to what React
 * renders for the mark: the cell is the one the keyboard reaches, and the tooltip mounts only once
 * shown.
 */
"use client";

import { type RefObject, useEffect, useState } from "react";

/** The cell of a grid, or its header, that holds a mark. */
const CELL = "td, th";

/**
 * Whether the tooltip of the mark is shown, and a way to dismiss it (Escape, WCAG 1.4.13): the
 * pointer over the mark opens it, the focus of its cell too — a mark outside a cell has the
 * pointer alone. The tooltip is shown until the pointer leaves the mark and the focus leaves the
 * cell.
 */
export function useMarkShown(mark: RefObject<HTMLElement | null>) {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const element = mark.current;
    if (element === null) {
      return undefined;
    }
    const cell = element.closest(CELL);
    // The two reasons to show it: what keeps it shown stays until neither holds.
    let pointer = false;
    let focus = false;
    const update = () => {
      setShown(pointer || focus);
    };
    const listeners: readonly (readonly [Element, string, () => void])[] = [
      [
        element,
        "pointerenter",
        () => {
          pointer = true;
          update();
        },
      ],
      [
        element,
        "pointerleave",
        () => {
          pointer = false;
          update();
        },
      ],
      ...(cell === null
        ? []
        : ([
            [
              cell,
              "focusin",
              () => {
                focus = true;
                update();
              },
            ],
            [
              cell,
              "focusout",
              () => {
                focus = false;
                update();
              },
            ],
          ] as const)),
    ];
    for (const [target, name, listener] of listeners) {
      target.addEventListener(name, listener);
    }
    return () => {
      for (const [target, name, listener] of listeners) {
        target.removeEventListener(name, listener);
      }
    };
  }, [mark]);
  return [shown, setShown] as const;
}
