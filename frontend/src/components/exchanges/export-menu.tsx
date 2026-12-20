// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The button « Exporter » of the header of a grid (US-4260), beside « Importer / Exporter »: it
 * exports without leaving the grid. Its menu offers the formats the server lists for the grid
 * (`available_commands` of the revision read, WF-IHM-0090) — an unavailable one is told when
 * pressed, with the conditions it lacks —, and asks the one chosen for the structure the grid
 * reads. The request, its wait and the download of the file once the task has succeeded are those
 * of the form of the screen of the exchanges (`useExportRequest`): the button waits, with its
 * wheel, until the task ends, and a refusal is told under it, on the spot.
 *
 * The menu sends neither `depth` (the image of the tree) nor `review_date` (the remaining to
 * commit), both optional in the contract: the server chooses.
 *
 * While an export is awaited the menu does not open — the button, `aria-disabled`, tells it —, so
 * that no choice is made to be dropped without a word. A format pressed while unavailable is kept
 * by its kind, and read again in the formats listed: the refusal goes when a page read anew makes
 * it available, and can be dismissed.
 *
 * With one format the button has no menu (US-4660): it asks the format on the press, and its
 * name and tooltip say which; the wait and the refusal, told under it, are the same. The estimate
 * of an amendment has two entries (US-4950), the whole project with the amendment and what the
 * amendment changes (`filtered`), so its button has a menu; the two share the offer of the export.
 *
 * The formats are given, not deduced: the grid names its nature (`exportMenuView`). The monthly
 * breakdown tables — the spending projection and the workload of a project, the aggregated workload
 * of the portfolio — use the same menu with their one format (US-4270): the project's two send the
 * parameters of the reading the screen holds (`reading`: basis, payment delays, sub-project, node
 * of organisation), the portfolio's the parameters of its view (`portfolio`), it having no
 * revision (`requestPortfolioExport`); the worker recomputes the table from them, the front
 * computes nothing (WF-ARC-0020).
 */
"use client";

import { FileDown, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { useUnmet } from "@/components/commands/command";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { MenuCommand } from "@/components/commands/menu-command";
import type { CommandOffer } from "@/components/commands/offer";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { WaitingIcon, waitingAttributes } from "@/components/commands/waiting";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import type { ExportRequest } from "@/api/actions/exchanges";

import type { ExportKind } from "./offers";
import { type ExportTarget, useExportRequest } from "./use-export-request";

/** A format the server lists for the grid, with what it says of its availability. */
export interface ExportFormat {
  readonly kind: ExportKind;
  readonly offer: CommandOffer;
  /**
   * What an export of the kind holds when it comes in two entries — the estimate of an amendment
   * (US-4950): `whole`, the project with the amendment; `changes`, what the amendment changes,
   * which asks the same export with `filtered`. None when the kind is the only entry of its format.
   */
  readonly scope?: ExportScope | undefined;
}

/** The two entries of the estimate of an amendment. */
export type ExportScope = "whole" | "changes";

/** The key of an entry: its kind, and its scope when it has one — two entries share a kind. */
function entryKey(format: ExportFormat): string {
  return format.scope === undefined ? format.kind : `${format.kind}:${format.scope}`;
}

/** What every button « Exporter » holds: the formats listed, and its classes. */
interface ExportMenuCommon {
  readonly formats: readonly ExportFormat[];
  /** Classes of the button, which the header sets to make it an icon alone under a width. */
  readonly className?: string | undefined;
  /** Classes of its label, out of sight under that width. */
  readonly labelClassName?: string | undefined;
}

/** The button of a revision: a grid, or a monthly breakdown table of a project. */
export interface RevisionExportMenuProps extends ExportMenuCommon {
  readonly projectId: string;
  readonly revisionId: string;
  /** The structure the grid reads, which the file presents; the main one when none is given. */
  readonly structureId?: string | undefined;
  /** The parameters of the reading of a monthly breakdown table, as the screen holds them. */
  readonly reading?: ExportRequest["reading"];
}

/** The button of the aggregated workload of the portfolio, with the parameters of its view. */
export interface PortfolioExportMenuProps extends ExportMenuCommon {
  readonly portfolio: Extract<ExportTarget, { portfolio: unknown }>["portfolio"];
}

/** What the button reads: the revision or the portfolio it exports, and the formats listed. */
export type ExportMenuProps = RevisionExportMenuProps | PortfolioExportMenuProps;

/** What the button reads, and what a request of a revision names besides its kind and revision. */
function targetOf(props: ExportMenuProps): {
  readonly target: ExportTarget;
  readonly more: Partial<ExportRequest>;
} {
  if ("portfolio" in props) {
    return { target: { portfolio: props.portfolio }, more: {} };
  }
  const { projectId, revisionId, structureId, reading } = props;
  return {
    target: { projectId, revisionId },
    more: {
      ...(structureId === undefined ? {} : { structure_id: structureId }),
      ...(reading === undefined ? {} : { reading }),
    },
  };
}

/**
 * Render the button « Exporter »: a button that asks its format when the server lists one
 * (US-4660), its menu from two; nothing when it lists none.
 */
export function ExportMenu(props: ExportMenuProps) {
  const { formats, className, labelClassName } = props;
  const t = useTranslations();
  const unmet = useUnmet();
  const { target, more } = targetOf(props);
  const { ask, waiting, outcome, reading, clear } = useExportRequest(target);
  // The format pressed while it is unavailable, and how many times: each press says what it lacks.
  const [pressed, setPressed] = useState<string>();
  const [presses, setPresses] = useState(0);
  // The menu does not open while an export is awaited.
  const [open, setOpen] = useState(false);
  if (formats.length === 0) {
    return null;
  }
  // The offer as it stands in the formats listed now, not as it was when pressed.
  const refused = formats.find(
    (format) => entryKey(format) === pressed && !format.offer.is_available,
  );
  const nameOf = (format: ExportFormat) =>
    format.scope === undefined
      ? t(`enums.ExportKind.${format.kind}`)
      : t(`commands.exportMenu.scope.${format.scope}`);
  const choose = (format: ExportFormat) => {
    if (!format.offer.is_available) {
      setPressed(entryKey(format));
      setPresses((count) => count + 1);
      return;
    }
    setPressed(undefined);
    ask(
      format.kind,
      format.scope === "changes" ? { ...more, filtered: true } : more,
      format.scope === "changes" ? nameOf(format) : undefined,
    );
  };
  const [only] = formats;
  const single = formats.length === 1 && only !== undefined ? only : undefined;
  const singleName = single === undefined ? "" : t(`enums.ExportKind.${single.kind}`);
  const singleLabel = t("commands.exportMenu.nameOne", { format: singleName });
  const content = (
    <>
      <WaitingIcon waiting={waiting} icon={<FileDown aria-hidden="true" />} />
      <span className={labelClassName}>{t("commands.exportMenu.short")}</span>
    </>
  );
  return (
    <div className="relative">
      {single === undefined ? (
        <DropdownMenu
          open={open && !waiting}
          onOpenChange={(next) => {
            setOpen(next && !waiting);
          }}
        >
          <CommandTooltip
            label={t("commands.exportMenu.name")}
            help={t("commands.exportMenu.help")}
          >
            <DropdownMenuTrigger asChild>
              <Button
                type="button"
                variant="outline"
                size="sm"
                {...waitingAttributes(waiting)}
                className={className}
              >
                {content}
              </Button>
            </DropdownMenuTrigger>
          </CommandTooltip>
          <DropdownMenuContent align="end">
            {formats.map((format) => (
              <MenuCommand
                key={entryKey(format)}
                item={DropdownMenuItem}
                label={nameOf(format)}
                help={t("commands.exportRequest.help")}
                unavailable={format.offer.is_available ? undefined : unmet(format.offer)}
                onSelect={() => {
                  choose(format);
                }}
              />
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      ) : (
        // One format: no menu to open, the press asks it; the name and the tooltip say which.
        <CommandTooltip
          label={singleLabel}
          help={t("commands.exportMenu.helpOne", { format: singleName })}
          unavailable={single.offer.is_available ? undefined : unmet(single.offer)}
        >
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-label={singleLabel}
            {...waitingAttributes(waiting)}
            className={className}
            onClick={() => {
              if (!waiting) {
                choose(single);
              }
            }}
          >
            {content}
          </Button>
        </CommandTooltip>
      )}
      <div className="absolute top-full right-0 z-20 mt-1 w-72 max-w-[80vw]">
        {refused === undefined ? null : (
          <div
            key={presses}
            role="alert"
            className="flex items-start gap-2 text-xs text-destructive"
          >
            <span>{unmet(refused.offer)}</span>
            <button
              type="button"
              className="shrink-0 rounded-sm p-0.5 hover:bg-accent"
              aria-label={t("outcome.dismiss")}
              onClick={() => {
                setPressed(undefined);
              }}
            >
              <X className="size-3" aria-hidden="true" />
            </button>
          </div>
        )}
        <OutcomeNotice outcome={outcome} reading={reading} onClear={clear} />
      </div>
    </div>
  );
}
