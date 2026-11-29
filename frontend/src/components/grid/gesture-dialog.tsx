// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The dialog a gesture of structure opens (US-0460, US-3650): the confirmation of the deletion of a
 * summary, or the form of a creation — the name of a task, the nature, the role or category and the
 * quantity of a line. It sends nothing: it hands what was entered to the gesture, which writes.
 */
"use client";

import { Dialog, DialogContent } from "@/components/ui/dialog";

import type { GridNode } from "./nodes";
import { CreateForm, DeleteConfirmation, LineForm } from "./structure-dialogs";
import { type Entered, type Gesture, labelOf, type StructureGestures } from "./structure-rules";

/** The cell a tree grid keeps active, the one stop of its tabulation. */
const ACTIVE_CELL = '[role="treegrid"] [tabindex="0"]';

/** Give the focus back to what opened a dialog, or to the active cell of the grid. */
export function refocus(trigger: HTMLElement | undefined): void {
  const target = trigger?.isConnected === true ? trigger : document.querySelector(ACTIVE_CELL);
  if (target instanceof HTMLElement) {
    target.focus();
  }
}

/** The dialog a gesture opens: the confirmation of a deletion, or the form of a creation. */
export function GestureDialog({
  gesture,
  row,
  trigger,
  chained,
  scope,
  title,
  under,
  writing,
  onCreate,
  onDelete,
  onClose,
}: {
  readonly gesture: Gesture;
  readonly row: GridNode | undefined;
  /** What opened the dialog, which takes the focus back when it closes. */
  readonly trigger: HTMLElement | undefined;
  /**
   * The identifier of the last line « Insérer, puis une autre » wrote from this dialog: the form
   * starts over when it changes — the answer, never the sending, empties it.
   */
  readonly chained: string | undefined;
  readonly scope: StructureGestures;
  readonly title: string;
  readonly under: string | undefined;
  readonly writing: boolean;
  readonly onCreate: (entered: Entered, another: boolean) => void;
  readonly onDelete: () => void;
  readonly onClose: () => void;
}) {
  return (
    <Dialog
      open
      onOpenChange={(next) => {
        if (!next) {
          onClose();
        }
      }}
    >
      <DialogContent
        aria-busy={writing}
        onOpenAutoFocus={(event) => {
          // The search of a line takes the focus, ahead of the first button the dialog would reach.
          const search =
            gesture === "line" && event.target instanceof HTMLElement
              ? event.target.querySelector<HTMLElement>('input[role="combobox"]')
              : null;
          if (search !== null) {
            event.preventDefault();
            search.focus();
          }
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          refocus(trigger);
        }}
      >
        {gesture === "delete" ? (
          <DeleteConfirmation
            label={row === undefined ? "" : labelOf(row)}
            pending={writing}
            onConfirm={onDelete}
            onCancel={onClose}
          />
        ) : gesture === "line" && scope.entry !== undefined ? (
          <LineForm
            key={chained ?? ""}
            title={title}
            under={under}
            // Once a line of the chain is written, the next starts from what it was made of, not
            // from the row the dialog was asked from.
            row={chained === undefined ? row : undefined}
            entry={scope.entry}
            employed={scope.employed}
            pending={writing}
            onCreate={onCreate}
            onCancel={onClose}
          />
        ) : (
          <CreateForm
            title={title}
            under={under}
            pending={writing}
            onCreate={(entered) => {
              onCreate(entered, false);
            }}
            onCancel={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
