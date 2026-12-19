// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The help of a chart of the indicators (WF-IHM-0140, US-4680): a button in the header of its card
 * that opens a popover saying what the chart reads and how it is computed, after the definitions of
 * the specification (WF-IND-0030 to WF-IND-0130), and the notion of the online help that goes
 * deeper when there is one, a link that opens the panel of the help of the screen on its page. The
 * popover is the dialog of Radix, modal as the harness of accessibility wants of a dialog (Tab
 * stays in it): it opens and closes by the keyboard (Enter, Space, Escape), gives the focus back to
 * its button, and opens above the button, over the header, not over the chart it describes. Its
 * texts are in the catalogue, in each language.
 */
"use client";

import { CircleHelp } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { HelpLink } from "@/components/shell/help-link";
import { openHelpNotion } from "@/components/shell/help-panel";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

/** The charts of the screen that carry a help, each the key of its texts in the catalogue. */
export type HelpedChart =
  "costIndex" | "scheduleIndex" | "earnedValue" | "costCurve" | "milestones";

/**
 * The notion of the online help that goes deeper on a chart, when there is one: the name of its
 * page, the same in each language. The milestones have none.
 */
export const NOTIONS: Record<Exclude<HelpedChart, "milestones">, string> = {
  costIndex: "indices",
  scheduleIndex: "indices",
  earnedValue: "valeur-acquise",
  costCurve: "budget-de-reference",
};

/** The button of the help of a chart, named by the title of the card it sits in. */
export function ChartHelp({
  chart,
  title,
}: {
  readonly chart: HelpedChart;
  /** The title of the card of the chart, which the name of the button gives. */
  readonly title: string;
}) {
  const t = useTranslations("projectIndicators.help");
  const label = t("button", { chart: title });
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  // The notion asked from the popover, which the help opens on once the popover has closed.
  const asked = useRef<string | undefined>(undefined);
  // The one place that says which charts have a notion: the milestones are not in `NOTIONS`.
  const notioned = chart === "milestones" ? undefined : chart;
  const notion = notioned === undefined ? undefined : NOTIONS[notioned];
  const notionTitle = notioned === undefined ? undefined : t(`${notioned}.notion`);
  return (
    <Popover modal open={open} onOpenChange={setOpen}>
      <CommandTooltip label={label} help={t("tooltip")}>
        <PopoverTrigger asChild>
          <Button
            ref={button}
            type="button"
            variant="ghost"
            size="icon"
            className="size-7 shrink-0"
          >
            <CircleHelp aria-hidden="true" />
            <span className="sr-only">{label}</span>
          </Button>
        </PopoverTrigger>
      </CommandTooltip>
      <PopoverContent
        side="top"
        align="end"
        aria-label={label}
        className="w-80 space-y-2 text-sm"
        onCloseAutoFocus={(event) => {
          const name = asked.current;
          if (name !== undefined) {
            // The panel of the help opens on the notion, and gives the focus back to the button.
            asked.current = undefined;
            // Nothing listens where the screen has no help: the focus then goes back by default.
            if (openHelpNotion(name, button.current)) {
              event.preventDefault();
            }
          }
        }}
      >
        <p className="font-semibold">{title}</p>
        <p>{t(`${chart}.reads`)}</p>
        <p>{t(`${chart}.computed`)}</p>
        {notion === undefined || notionTitle === undefined ? null : (
          <p className="text-muted-foreground">
            {t.rich("notion", {
              link: (chunks) => (
                <HelpLink
                  target={{ kind: "notion", name: notion }}
                  onFollow={(target) => {
                    asked.current = target.kind === "notion" ? target.name : undefined;
                    setOpen(false);
                  }}
                >
                  {chunks}
                </HelpLink>
              ),
              notion: notionTitle,
            })}
          </p>
        )}
      </PopoverContent>
    </Popover>
  );
}
