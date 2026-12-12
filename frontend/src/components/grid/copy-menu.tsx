// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * « Copier », « Coller en insérant » and « Coller en remplaçant » in the menu of a cell (US-3980,
 * US-3970). « Copier »: the rows the menu acts on — the selection its row
 * stands in, or the row alone — copied for a spreadsheet and for a grid (`useGridCopy`), first in
 * the menu, as MS Project offers it. Where the browser does not give the clipboard to the menu —
 * outside a secure context, or refused once —, the entry stays, unavailable, and its tooltip says
 * why and names Ctrl+C, which copies all the same (WF-IHM-0090). Not on the header, which is no
 * row.
 *
 * The two pastes read the clipboard by `navigator.clipboard` (`MenuPaste`) and open the preview on
 * the mode they name, from the cell the menu opened on, after « Copier », all three before a
 * separator. Where the browser does not give the clipboard to the menu, they stay, unavailable, and
 * their tooltip says why and names Ctrl+V, which pastes all the same.
 */
"use client";

import { ClipboardPaste, Copy } from "lucide-react";
import { useTranslations } from "next-intl";

import { shortcutKeys } from "@/components/commands/shortcuts";
import { MenuCommand } from "@/components/commands/menu-command";
import { UNAVAILABLE } from "@/components/commands/offer";
import { ContextMenuItem, ContextMenuSeparator } from "@/components/ui/context-menu";

import type { PasteMode } from "./columns";
import { COPY_KEYS, type MenuCopy } from "./copy";
import type { CellPosition } from "./grid-keyboard";
import type { MenuPaste } from "./paste";

/** The keys that paste, as `aria-keyshortcuts` names them: Ctrl, or Cmd on a Mac. */
const PASTE_KEYS = shortcutKeys("paste");

/** The two pastes of the menu, each with the name of its entry and its tooltip. */
const PASTES: readonly {
  readonly mode: PasteMode;
  readonly name: "pasteInsert" | "pasteReplace";
}[] = [
  { mode: "insert", name: "pasteInsert" },
  { mode: "replace", name: "pasteReplace" },
];

/**
 * Render « Copier » and the two pastes for the row of the cell the menu opened on, then a
 * separator; each only for the grid that gives it.
 */
export function ClipboardMenuItems({
  copy,
  paste,
  at,
  cell,
}: {
  readonly copy: MenuCopy | undefined;
  readonly paste: MenuPaste | undefined;
  readonly at: CellPosition | undefined;
  /** The cell the menu opened on, which has the focus back once a paste's report closes. */
  readonly cell: HTMLElement | undefined;
}) {
  const t = useTranslations("grid.copy");
  const said = useTranslations("commands");
  if (at === undefined || at.row < 0 || (copy === undefined && paste === undefined)) {
    return null;
  }
  return (
    <>
      {copy === undefined ? null : <CopyItem copy={copy} at={at} />}
      {paste === undefined
        ? null
        : PASTES.map(({ mode, name }) => (
            <MenuCommand
              key={mode}
              item={ContextMenuItem}
              label={t(name)}
              help={said(`copy.${name}.help`)}
              keys={PASTE_KEYS}
              icon={<ClipboardPaste aria-hidden="true" />}
              {...(paste.unavailable
                ? { unavailable: t("pasteUnavailable"), className: UNAVAILABLE }
                : {})}
              // Unavailable, pressed it does nothing, and the menu stays open on the reason.
              onSelect={(event) => {
                if (paste.unavailable) {
                  event.preventDefault();
                } else {
                  paste.paste(at, mode, cell);
                }
              }}
            />
          ))}
      <ContextMenuSeparator />
    </>
  );
}

/** « Copier » for the row of the cell the menu opened on. */
function CopyItem({ copy, at }: { readonly copy: MenuCopy; readonly at: CellPosition }) {
  const t = useTranslations("grid.copy");
  const said = useTranslations("commands");
  const { unavailable } = copy;
  return (
    <>
      <MenuCommand
        item={ContextMenuItem}
        label={t("copy")}
        help={said("copy.help")}
        keys={COPY_KEYS}
        icon={<Copy aria-hidden="true" />}
        {...(unavailable ? { unavailable: t("unavailable"), className: UNAVAILABLE } : {})}
        // Unavailable, pressed it does nothing, and the menu stays open on the reason.
        onSelect={(event) => {
          if (unavailable) {
            event.preventDefault();
          } else {
            copy.copy(at.row);
          }
        }}
      />
    </>
  );
}
