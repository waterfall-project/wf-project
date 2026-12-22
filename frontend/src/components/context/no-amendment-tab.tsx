// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The empty state of the tab « Avenants » of the banner (US-4960b): a toggletip, a client piece
 * for its open state.
 */
"use client";

import { useTranslations } from "next-intl";
import { useId, useState } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import { TabCount } from "./structure-tabs";

/**
 * The tab « Avenants » of a revision with no amendment, its count at 0: a toggle button (a
 * toggletip, US-4960b) that says in one sentence what an amendment is. Pressed — by touch, click or
 * Enter — it opens the sentence, which Escape or a click outside closes; the focus stays on the
 * button. The sentence is written once, under an identifier of `useId`, and describes the button
 * while it is open.
 */
export function NoAmendmentTab() {
  const t = useTranslations("contextBanner");
  const said = useId();
  const [open, setOpen] = useState(false);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={t("tabNames.amendment", { count: 0 })}
          aria-describedby={open ? said : undefined}
          aria-controls={open ? said : undefined}
          className="flex items-center gap-1.5 rounded-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring"
        >
          <span className="font-semibold">{t("tabs.amendment")}</span>
          <TabCount count={0} />
        </button>
      </PopoverTrigger>
      <PopoverContent
        id={said}
        side="bottom"
        align="start"
        className="max-w-72 p-2 text-left text-xs text-pretty"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
        }}
      >
        {t("noAmendment")}
      </PopoverContent>
    </Popover>
  );
}
