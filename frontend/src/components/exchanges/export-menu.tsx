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
 * The formats are given, not deduced: the grid names its nature (`exportMenuView`), which
 * leaves the menu to the exports of the monthly breakdown tables (US-4270).
 */
"use client";

import { FileDown } from "lucide-react";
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

import type { FileExportKind } from "./offers";
import { useExportRequest } from "./use-export-request";

/** A format the server lists for the grid, with what it says of its availability. */
export interface ExportFormat {
  readonly kind: FileExportKind;
  readonly offer: CommandOffer;
}

/** What the button reads: the revision and the structure it exports, and the formats listed. */
export interface ExportMenuProps {
  readonly projectId: string;
  readonly revisionId: string;
  /** The structure the grid reads, which the file presents; the main one when none is given. */
  readonly structureId?: string | undefined;
  readonly formats: readonly ExportFormat[];
  /** Classes of the button, which the header sets to make it an icon alone under a width. */
  readonly className?: string | undefined;
  /** Classes of its label, out of sight under that width. */
  readonly labelClassName?: string | undefined;
}

/** Render the button « Exporter » and its menu; nothing when the server lists no format. */
export function ExportMenu({
  projectId,
  revisionId,
  structureId,
  formats,
  className,
  labelClassName,
}: ExportMenuProps) {
  const t = useTranslations();
  const unmet = useUnmet();
  const { ask, waiting, outcome, reading, clear } = useExportRequest(projectId, revisionId);
  // The format pressed while it is unavailable, and how many times: each press says what it lacks.
  const [refused, setRefused] = useState<ExportFormat>();
  const [presses, setPresses] = useState(0);
  if (formats.length === 0) {
    return null;
  }
  const choose = (format: ExportFormat) => {
    if (!format.offer.is_available) {
      setRefused(format);
      setPresses((count) => count + 1);
      return;
    }
    setRefused(undefined);
    ask(format.kind, structureId === undefined ? {} : { structure_id: structureId });
  };
  return (
    <div className="relative">
      <DropdownMenu>
        <CommandTooltip label={t("commands.exportMenu.name")} help={t("commands.exportMenu.help")}>
          <DropdownMenuTrigger asChild>
            <Button
              type="button"
              variant="outline"
              size="sm"
              {...waitingAttributes(waiting)}
              className={className}
            >
              <WaitingIcon waiting={waiting} icon={<FileDown aria-hidden="true" />} />
              <span className={labelClassName}>{t("commands.exportMenu.short")}</span>
            </Button>
          </DropdownMenuTrigger>
        </CommandTooltip>
        <DropdownMenuContent align="end">
          {formats.map((format) => (
            <MenuCommand
              key={format.kind}
              item={DropdownMenuItem}
              label={t(`enums.ExportKind.${format.kind}`)}
              help={t("commands.exportRequest.help")}
              unavailable={format.offer.is_available ? undefined : unmet(format.offer)}
              onSelect={() => {
                choose(format);
              }}
            />
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      <div className="absolute top-full right-0 z-20 mt-1 w-72 max-w-[80vw]">
        {refused === undefined ? null : (
          <div key={presses} role="alert" className="text-xs text-destructive">
            {unmet(refused.offer)}
          </div>
        )}
        <OutcomeNotice outcome={outcome} reading={reading} onClear={clear} />
      </div>
    </div>
  );
}
