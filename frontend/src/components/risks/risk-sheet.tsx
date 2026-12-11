// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The sliding panel the detail of a risk opens in (US-4360, WF-RIS-0040): from the right edge, over
 * the page, which keeps its whole width — the chart and the register are not pushed. Its address is
 * the page's (`risk`): the page mounts it while the address names a risk, so a direct link opens
 * it, and closing it — Escape, its command — writes the address without the risk and gives the
 * focus back to the row of the risk in the register — failing that, to the register. The commands
 * of its header, « Risque précédent » and « Risque suivant », go through the risks of the whole
 * register — its filter, its sort, across its pages: the page reads the neighbours — without
 * closing it; at either end of the register, the one that leads nowhere is unavailable. The
 * dialogs of the commands of the detail open above it: they are dialogs of Radix inside it, which
 * stack their focus and their Escape over the panel's.
 */
"use client";

import { ChevronLeft, ChevronRight, ShieldAlert, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useRef } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { UNAVAILABLE } from "@/components/commands/offer";
import { usePendingAddress } from "@/components/grid/pending-address";
import { Button, buttonVariants } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";

import { riskHref } from "./address";
import { useRiskNavigation } from "./risk-cells";

/** A risk of the register, as the sheet goes through them. */
export interface RiskStop {
  readonly id: string;
  readonly label: string;
}

/** The cell of the register that holds the label of a risk, where the focus goes back to. */
function rowOf(risk: string): HTMLElement | null {
  for (const link of document.querySelectorAll<HTMLAnchorElement>('[role="grid"] a[href]')) {
    if (new URL(link.href, window.location.origin).searchParams.get("risk") === risk) {
      return link.closest<HTMLElement>("td[data-row]");
    }
  }
  return null;
}

/**
 * The register itself, which stands for a row that is not in it — a risk of another page: made
 * focusable if it is not, so that the focus never falls to the body.
 */
function registerOf(): HTMLElement | null {
  const grid = document.querySelector<HTMLElement>('[role="grid"]');
  if (grid !== null && !grid.hasAttribute("tabindex")) {
    grid.tabIndex = -1;
  }
  return grid;
}

/**
 * « Précédent » or « suivant »: a link to the neighbour risk, the address kept; without one, the
 * command unavailable, which keeps the focus it holds.
 */
function Step({
  to,
  label,
  children,
}: {
  readonly to: RiskStop | undefined;
  readonly label: string;
  readonly children: ReactNode;
}) {
  const { href, onClick } = useRiskNavigation(to?.id);
  if (to === undefined) {
    return (
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label={label}
        aria-disabled
        className={UNAVAILABLE}
      >
        {children}
      </Button>
    );
  }
  return (
    <CommandTooltip label={label} help={to.label}>
      <Link
        href={href}
        onClick={onClick}
        scroll={false}
        aria-label={label}
        className={buttonVariants({ variant: "ghost", size: "icon" })}
      >
        {children}
      </Link>
    </CommandTooltip>
  );
}

/** What the sheet of a risk shows. */
export interface RiskSheetProps {
  readonly risk: RiskStop;
  /** The risk before this one in the whole register, filter and sort kept; none at its start. */
  readonly previous?: RiskStop | undefined;
  /** The risk after this one in the register; none at the end. */
  readonly next?: RiskStop | undefined;
  /** The detail itself. */
  readonly children: ReactNode;
}

/** Render the sheet of the risk the address names, its detail inside. */
export function RiskSheet({ risk, previous, next, children }: RiskSheetProps) {
  const t = useTranslations("risks.detail");
  const pathname = usePathname();
  const { request } = usePendingAddress();
  // The risk the sheet shows when it closes: a step changes it without closing the sheet.
  const shown = useRef(risk.id);
  // The risk the sheet opened with: its row is where the focus goes when the shown one has none
  // in the page of the register (a step went to another page).
  const opened = useRef(risk.id);
  useEffect(() => {
    shown.current = risk.id;
  }, [risk.id]);
  return (
    <Sheet
      open
      onOpenChange={(open) => {
        if (!open) {
          request((query) => riskHref(pathname, query, undefined));
        }
      }}
    >
      <SheetContent
        side="right"
        aria-describedby={undefined}
        className="w-full max-w-2xl"
        onCloseAutoFocus={(event) => {
          // The row of the risk shown, else that of the risk the sheet opened with, else the
          // register: Radix keeps its own return when the page holds none of them.
          const target = rowOf(shown.current) ?? rowOf(opened.current) ?? registerOf();
          if (target !== null) {
            event.preventDefault();
            target.focus();
          }
        }}
      >
        <SheetHeader className="flex-row items-center gap-1 border-b">
          <SheetTitle className="flex min-w-0 flex-1 items-center gap-2 text-base">
            <ShieldAlert aria-hidden="true" className="size-4 shrink-0" />
            <span className="min-w-0 truncate">{risk.label}</span>
          </SheetTitle>
          <div role="group" aria-label={t("steps")} className="flex items-center">
            <Step to={previous} label={t("previous")}>
              <ChevronLeft aria-hidden="true" className="size-4" />
            </Step>
            <Step to={next} label={t("next")}>
              <ChevronRight aria-hidden="true" className="size-4" />
            </Step>
          </div>
          <SheetClose asChild>
            <Button type="button" variant="ghost" size="icon" aria-label={t("close")}>
              <X aria-hidden="true" className="size-4" />
            </Button>
          </SheetClose>
        </SheetHeader>
        <div className="flex-1 overflow-y-auto p-4">{children}</div>
      </SheetContent>
    </Sheet>
  );
}
