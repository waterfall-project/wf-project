// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The button « Importer / Exporter » of the header of a grid — the planning, the estimate, the
 * remaining to commit, the actual costs —, the same on the four and the last of the views of a
 * header (`HEADER_VIEWS.exchanges`, US-4320, US-4260): what it offers, and where it leads. The
 * server lists, for the revision, what the screen exchanges (`available_commands`, WF-IHM-0090):
 * the import of its kind of file, which the project lists and a revision marked does not take, and
 * the exports of that kind, which the revision lists. Either is enough for the button to be
 * offered; one of them available, it leads to the screen of the imports and exports, in the same
 * context, on the nature of the grid (`kind`), where its own file is exercised (#521); all of them
 * unavailable, it is presented unavailable, with the conditions it lacks; none listed, the caller
 * may exercise none of them, and the button is absent.
 *
 * Pure, and neither server nor client.
 */
import type { components } from "@/api/generated/schema";
import type { CommandCondition, CommandOffer } from "@/components/commands/offer";
import type { Revision } from "@/components/context/read-only";
import type { Project } from "@/components/context/reading";
import type { ProjectContext } from "@/navigation/context";
import type { ExportMenuView } from "@/components/shell/header-views";
import { functionHref, type NavigationFunction } from "@/navigation/functions";

import type { ExportFormat } from "./export-menu";
import { EXPORTS_OF, exportOffers, importOffers, KIND_PARAMETER } from "./offers";

type ExchangeKind = components["schemas"]["ExchangeKind"];
type StructureKind = components["schemas"]["StructureKind"];

/** An address that names a nature of file, in addition to what it carries. */
export function withKind(href: string, kind: ExchangeKind): string {
  const [path = "", query = ""] = href.split("?");
  const search = new URLSearchParams(query);
  search.set(KIND_PARAMETER, kind);
  return `${path}?${search.toString()}`;
}

/** The button when everything it offers is unavailable: what it lacks, in one offer. */
export interface UnavailableExchanges {
  readonly unavailable: CommandOffer;
}

/**
 * What a grid offers of the imports and exports of its nature: the address it leads to; or that it
 * is unavailable, with what it lacks; `undefined` when nothing is listed. `leaf` is the screen of
 * the imports and exports, `leafOf("FBS-4.3.4")`, which the page of the grid names (US-3790).
 */
export function exchangesView(
  project: Project,
  revision: Revision | undefined,
  kind: ExchangeKind,
  context: ProjectContext,
  leaf: NavigationFunction,
): string | UnavailableExchanges | undefined {
  const exported = exportOffers(revision);
  const offers = [
    importOffers(project, revision)[kind],
    ...EXPORTS_OF[kind].map((exporting) => exported[exporting]),
  ].filter((offer) => offer !== undefined);
  if (offers.length === 0) {
    return undefined;
  }
  if (offers.every((offer) => !offer.is_available)) {
    const lacks = new Set<CommandCondition>(offers.flatMap((offer) => offer.missing_conditions));
    return { unavailable: { is_available: false, missing_conditions: [...lacks] } };
  }
  const href = functionHref(leaf, context);
  return href === undefined ? undefined : withKind(href, kind);
}

/**
 * What the button « Exporter » of a grid holds (US-4260): the formats of the exports of the nature
 * the revision lists, available or not, for the structure the grid reads; the estimate of an
 * amendment (`structureKind`) in two entries (US-4950). `undefined` when it lists none — the
 * actual costs, which no export makes, or a caller who may export nothing —, and the button is
 * absent. A revision marked keeps its exports (WF-INTF-0110).
 */
export function exportMenuView(
  revision: Revision | undefined,
  kind: ExchangeKind,
  structureId: string,
  structureKind?: StructureKind,
): ExportMenuView | undefined {
  const exported = exportOffers(revision);
  const formats = EXPORTS_OF[kind].flatMap((exporting): ExportFormat[] => {
    const offer = exported[exporting];
    if (offer === undefined) {
      return [];
    }
    // The estimate of an amendment is offered whole and filtered to what it changes (US-4950): two
    // entries of one offer; on the main structure and on a risk, the one export, with no option.
    return exporting === "estimate" && structureKind === "amendment"
      ? [
          { kind: exporting, offer, scope: "whole" },
          { kind: exporting, offer, scope: "changes" },
        ]
      : [{ kind: exporting, offer }];
  });
  if (revision === undefined || formats.length === 0) {
    return undefined;
  }
  return {
    menu: {
      projectId: revision.project_id,
      revisionId: revision.revision_id,
      structureId,
      formats,
    },
  };
}
