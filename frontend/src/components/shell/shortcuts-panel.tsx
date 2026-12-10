// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The panel of the keyboard shortcuts (US-4340): « ? » outside a field, or the button of the panel
 * of the help, opens beside the screen the keys of the screen the address shows, by group — moving,
 * entry, structure, selection, display —, written as the tooltips write them, the way of the
 * workstation, those that no button bears included: moving in a grid, entering a cell, selecting
 * rows, opening the menu of a cell. They are read from the register (`shortcuts.ts`), where the
 * keys of the screen (`screensAt`) that several entries declare alike make one line.
 *
 * The panel is a sheet, a dialog of Radix named by its title: it holds the focus, closes by Escape
 * and gives the focus back to where it was — the cell where « ? » was pressed. Its body, which
 * scrolls, is a region that Tab reaches; each key is written in words a screen reader reads, with
 * « or » between the ways, not hidden as the tooltip's are.
 */
"use client";

import { X } from "lucide-react";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import { useWrittenWays } from "@/components/commands/command-tooltip";
import { pressesKey } from "@/components/commands/shortcuts";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";

import { listedShortcuts, nameOf, screensAt, type ShortcutLine } from "./shortcuts-screens";

/** The event that asks for the panel, from a part of the shell that is not the panel. */
const OPEN = "waterfall:open-shortcuts";

/**
 * Ask for the panel of the keys, the focus going back to an element when it closes: the help
 * panel's button, which closes the help as it asks.
 */
export function openShortcuts(returnTo: HTMLElement | null): void {
  window.dispatchEvent(new CustomEvent<HTMLElement | null>(OPEN, { detail: returnTo }));
}

/** Whether a node takes the characters typed: a field, a list that is searched, an editor. */
function takesText(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) {
    return false;
  }
  return (
    target.isContentEditable ||
    ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) ||
    ["textbox", "searchbox", "combobox"].includes(target.getAttribute("role") ?? "")
  );
}

/** The keys of a line, each way in a `<kbd>`, « or » between them. */
function LineKeys({ keys }: { readonly keys: string }) {
  const t = useTranslations("commands");
  const ways = useWrittenWays(keys);
  return (
    <>
      {ways.map((way, at) => (
        <span key={way}>
          {at === 0 ? null : ` ${t("or")} `}
          <kbd className="rounded border bg-muted px-1.5 py-0.5 font-sans text-xs">{way}</kbd>
        </span>
      ))}
    </>
  );
}

/** A line: what the keys do, one name or several, and the keys. */
function Line({ line }: { readonly line: ShortcutLine }) {
  const t = useTranslations("shortcuts");
  return (
    <div className="grid grid-cols-[1fr_auto] gap-x-4 py-1.5">
      {line.names.map((name) => (
        <dt key={name} className="col-start-1 text-sm">
          {t(`names.${nameOf(name)}`)}
          {line.where === undefined ? null : (
            <span className="block text-xs text-muted-foreground">{t(`where.${line.where}`)}</span>
          )}
        </dt>
      ))}
      <dd className="col-start-2 row-span-full row-start-1">
        <LineKeys keys={line.keys} />
      </dd>
    </div>
  );
}

/** The panel of the keys of the screen, closed until « ? » or the help asks for it. */
export function ShortcutsPanel() {
  const t = useTranslations("shortcuts");
  // Null outside the router of the application: a page rendered alone, in its test.
  const pathname = usePathname() as string | null;
  const [open, setOpen] = useState(false);
  const returnTo = useRef<HTMLElement | null>(null);
  const prefix = useId();

  const show = useCallback((from: HTMLElement | null) => {
    returnTo.current = from;
    setOpen(true);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (
        !pressesKey("shortcutsPanel", event.key) ||
        event.ctrlKey ||
        event.altKey ||
        event.metaKey ||
        event.defaultPrevented ||
        takesText(event.target) ||
        document.querySelector('[role="dialog"], [role="alertdialog"], [role="menu"]') !== null
      ) {
        return;
      }
      event.preventDefault();
      const active = document.activeElement;
      show(active instanceof HTMLElement && active !== document.body ? active : null);
    };
    const onAsk = (event: Event) => {
      show((event as CustomEvent<HTMLElement | null>).detail);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener(OPEN, onAsk);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener(OPEN, onAsk);
    };
  }, [show]);

  const sections = listedShortcuts(screensAt(pathname ?? ""));
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetContent
        side="right"
        aria-describedby={undefined}
        className="w-full max-w-lg"
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          if (returnTo.current?.isConnected === true) {
            returnTo.current.focus();
          }
        }}
      >
        <SheetHeader className="flex-row items-center gap-2 border-b">
          <SheetTitle className="flex-1">{t("panel.title")}</SheetTitle>
          <SheetClose asChild>
            <Button type="button" variant="ghost" size="sm" aria-label={t("panel.close")}>
              <X aria-hidden="true" />
            </Button>
          </SheetClose>
        </SheetHeader>
        <div
          role="region"
          aria-label={t("panel.title")}
          tabIndex={0}
          className="flex-1 overflow-y-auto p-4 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
        >
          <p className="mb-3 text-sm text-muted-foreground">{t("panel.description")}</p>
          {sections.map((section) => (
            <section
              key={section.group}
              aria-labelledby={`${prefix}-${section.group}`}
              className="mb-4"
            >
              <h3 id={`${prefix}-${section.group}`} className="border-b pb-1 text-sm font-semibold">
                {t(`groups.${section.group}`)}
              </h3>
              <dl className="divide-y">
                {section.lines.map((line) => (
                  <Line key={line.keys} line={line} />
                ))}
              </dl>
            </section>
          ))}
        </div>
      </SheetContent>
    </Sheet>
  );
}
