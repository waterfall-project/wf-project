// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The name of a task in the grid of the planning, and the mark of its note (US-3740, WF-PLA-0130):
 * a task that bears a description shows a note icon after its label. Hovered, the icon shows the
 * description formatted, as the view of Markdown draws it — never raw HTML —; clicked, it opens the
 * pane « Détails » under the grid, on the task, the click having made its row the active one. A
 * button the grid reaches by its own keys (`tabIndex={-1}`): the keyboard opens the pane by Shift
 * and F2.
 */
"use client";

import { StickyNote } from "lucide-react";
import { useTranslations } from "next-intl";

import { MarkdownView } from "@/components/markdown/markdown-view";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

import { TruncatedLabel } from "@/components/ui/truncated-label";
import { useOpenDetails } from "./details-pane";
import type { PlanningNode } from "./planning";

/** The note icon of a task with a description, with its preview; nothing for a task with none. */
export function NoteMark({ node }: { readonly node: PlanningNode }) {
  const t = useTranslations("grid.details");
  const open = useOpenDetails();
  const description = node.task?.description;
  if (description == null || description.trim() === "") {
    return null;
  }
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          tabIndex={-1}
          aria-label={t("note")}
          className="shrink-0 rounded-sm text-muted-foreground hover:text-foreground"
          onClick={(event) => {
            // The grid takes the row of the cell that has the focus as the active one.
            event.currentTarget.closest("td")?.focus();
            open?.();
          }}
        >
          <StickyNote aria-hidden="true" className="size-3.5" />
        </button>
      </TooltipTrigger>
      <TooltipContent
        side="bottom"
        align="start"
        className="max-h-64 max-w-96 overflow-auto border bg-popover px-3 py-2 text-left text-sm text-popover-foreground"
      >
        <MarkdownView text={description} headingsAsText />
      </TooltipContent>
    </Tooltip>
  );
}

/** The label of a task, and the mark of its note after it. */
export function NameCell({ node }: { readonly node: PlanningNode }) {
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <TruncatedLabel>{node.task?.label}</TruncatedLabel>
      <NoteMark node={node} />
    </span>
  );
}
