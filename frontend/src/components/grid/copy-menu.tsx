// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * « Copier » in the menu of a cell (US-3980): the rows the menu acts on — the selection its row
 * stands in, or the row alone — copied for a spreadsheet and for a grid (`useGridCopy`), first in
 * the menu, as MS Project offers it. Where the browser does not give the clipboard to the menu —
 * outside a secure context, or refused once —, the entry stays, unavailable, and its tooltip says
 * why and names Ctrl+C, which copies all the same (WF-IHM-0090). Not on the header, which is no
 * row.
 */
"use client";

import { Copy } from "lucide-react";
import { useTranslations } from "next-intl";

import { MenuCommand } from "@/components/commands/menu-command";
import { UNAVAILABLE } from "@/components/commands/offer";
import { ContextMenuItem, ContextMenuSeparator } from "@/components/ui/context-menu";

import { COPY_KEYS, type MenuCopy } from "./copy";
import type { CellPosition } from "./grid-keyboard";

/** Render « Copier » for the row of the cell the menu opened on, and a separator after it. */
export function CopyMenuItem({
  copy,
  at,
}: {
  readonly copy: MenuCopy;
  readonly at: CellPosition | undefined;
}) {
  const t = useTranslations("grid.copy");
  const said = useTranslations("commands");
  if (at === undefined || at.row < 0) {
    return null;
  }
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
      <ContextMenuSeparator />
    </>
  );
}
