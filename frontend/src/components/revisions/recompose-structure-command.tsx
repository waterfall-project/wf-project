// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The recomposition of the own estimate of a risk that a marking reduced to what it designates
 * (US-4230, US-3140, `recomposeCostStructure`), from the panel of what depends on the project. The
 * service takes no body and asks no confirmation: pressed available, the command runs, and the
 * page is read anew; unavailable, it names the condition that lacks (WF-IHM-0090).
 */
"use client";

import { useTranslations } from "next-intl";

import { recomposeStructure } from "@/api/actions/revisions";
import { Command } from "@/components/commands/command";
import { commandIcon, STRUCTURE_COMMAND_ICONS } from "@/components/commands/icons";
import type { CommandOffer } from "@/components/commands/offer";

/** Offer the recomposition of a pruned own estimate, as its structure lists it. */
export function RecomposeStructureCommand({
  offer,
  projectId,
  revisionId,
  structureId,
  label,
}: {
  readonly offer: CommandOffer;
  readonly projectId: string;
  readonly revisionId: string;
  readonly structureId: string;
  readonly label: string;
}) {
  const t = useTranslations("recomposeCommand");
  const helps = useTranslations("commands");
  return (
    <Command
      offer={offer}
      label={t("label")}
      help={helps("structure.recompose.help")}
      icon={commandIcon(STRUCTURE_COMMAND_ICONS.recompose)}
      action={() => recomposeStructure(projectId, revisionId, structureId)}
      names={{ [structureId]: label }}
      subject={label}
    />
  );
}
