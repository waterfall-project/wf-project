// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The entry of the cells Rôle and Catégorie of the grids (US-3660, WF-IHM-0040): the search of the
 * dialog « Insérer une ligne » (`EntryPicker`) in place of the cell, fixed to the nature of the
 * line — a role for a line of labour, a category of its nature for another, the node of the role
 * filtered, what the revision already employs first. It reads nothing: the lists are those the
 * screen reads for its cells.
 *
 * It keeps the keys of an entry (`CellEditor`). The cell keeps the height of its row: the search is
 * in it, the filter of node and the list are in popovers beside it.
 * Enter in the search picks the option active, which the cell holds — a click does the same.
 * Enter once the list is closed, or elsewhere in the cell, validates the value held, the cursor
 * going to the row below; but the Enter that ends a composition of characters, which validates
 * nothing.
 * Tab validates it and goes along the row from the last field of the cell, Shift+Tab from the
 * first; the fields between take the focus as they do. Escape abandons the entry, the focus back on
 * the cell. Leaving the cell otherwise validates it where it is.
 */
"use client";

import { type FocusEvent, type KeyboardEvent, useRef, useState } from "react";

import { EntryPicker } from "@/components/reference/entry-picker";

import type { EntryMove } from "./cell-editor";
import type { EntryPick } from "./columns";
import { natureOf } from "./structure-entry";
import { makesLines } from "./structure-rules";

/** The nature of the cell: that of the value it holds, else the first nature of the right kind. */
function natureOfCell(pick: EntryPick, value: string): string | undefined {
  const { entry, kind } = pick;
  const own = value === "" ? undefined : natureOf(entry, { kind, id: value });
  if (own !== undefined) {
    return own;
  }
  return entry.costTypes.find(
    (type) =>
      type.is_active && makesLines(type.kind) && (type.kind === "labor") === (kind === "role"),
  )?.cost_type_id;
}

/** The fields of the cell the focus runs through, in the order of the page. */
function fieldsOf(box: HTMLElement): readonly HTMLElement[] {
  return [...box.querySelectorAll<HTMLElement>("select, input, button")].filter(
    (field) => !field.hasAttribute("disabled"),
  );
}

/** Render the entry of a role or of a category of a line. */
export function PickerEditor({
  pick,
  label,
  text,
  typed,
  invalid,
  onValidate,
  onAbandon,
}: {
  readonly pick: EntryPick;
  readonly label: string;
  /** The identifier the cell holds, or none. */
  readonly text: string;
  /** The character typed that opened the entry, which starts the search. */
  readonly typed: string | undefined;
  readonly invalid: string | undefined;
  readonly onValidate: (text: string, move: EntryMove) => boolean;
  readonly onAbandon: (refocus: boolean) => void;
}) {
  const [held, setHeld] = useState(text);
  const [nature] = useState(() => natureOfCell(pick, text));
  // Done once validated or abandoned: the blur that follows as it goes validates nothing more.
  const done = useRef(false);
  const box = useRef<HTMLDivElement>(null);
  const finish = (value: string, move: EntryMove) => {
    // Closed while it validates, so that the blur that follows validates nothing more; open again
    // when the validation is refused.
    done.current = true;
    done.current = onValidate(value, move);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // The Enter that ends a composition of characters validates nothing, as in `CellEditor`.
    if (
      event.defaultPrevented ||
      done.current ||
      (event.key === "Enter" && event.nativeEvent.isComposing)
    ) {
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      event.stopPropagation();
      finish(held, "down");
    } else if (event.key === "Tab" && box.current !== null) {
      const fields = fieldsOf(box.current);
      const edge = event.shiftKey ? fields[0] : fields.at(-1);
      if (event.target === edge) {
        event.preventDefault();
        event.stopPropagation();
        finish(held, event.shiftKey ? "previous" : "next");
      }
    }
  };
  const onBlur = (event: FocusEvent<HTMLDivElement>) => {
    const into = event.relatedTarget;
    // The focus runs on inside the cell, or into its list, or the window itself was left: nothing
    // is left.
    if (
      done.current ||
      (into instanceof Node && event.currentTarget.contains(into)) ||
      event.currentTarget.contains(document.activeElement) ||
      (into instanceof Element &&
        into.closest("[role='listbox'], [data-slot='popover-content']") !== null)
    ) {
      return;
    }
    done.current = true;
    if (!onValidate(held, "none")) {
      onAbandon(false);
    }
  };
  return (
    <div
      ref={box}
      role="group"
      aria-label={label}
      aria-describedby={invalid}
      className="text-xs"
      onKeyDown={onKeyDown}
      onBlur={onBlur}
    >
      <EntryPicker
        costTypes={pick.entry.costTypes}
        categories={pick.entry.categories}
        roles={pick.entry.roles}
        nodes={pick.entry.nodes}
        employed={pick.employed()}
        nature={nature}
        natureFixed
        value={held === "" ? undefined : { kind: pick.kind, id: held }}
        onPick={(entry) => {
          if (entry !== undefined) {
            setHeld(entry.id);
          }
        }}
        onCancel={() => {
          done.current = true;
          onAbandon(true);
        }}
        defaultQuery={typed}
        autoFocus
        compact
      />
    </div>
  );
}
