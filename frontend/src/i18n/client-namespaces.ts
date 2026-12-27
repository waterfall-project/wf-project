// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The part of the catalogue the shell hands to the client components (US-3850, FSO-10): the
 * namespaces — the keys of the first level of the catalogue — that a module running in the browser
 * reads. The whole catalogue, serialized into every document and every reading of a screen anew,
 * weighed about 53 Ko once compressed, twice the threshold the design of EP-37 sets; the server
 * components keep reading the whole of it on the server (`request.ts`).
 *
 * The list is the census `client-namespaces.test.ts` makes of the sources: a namespace a client
 * component starts to read and that is missing here fails the test, as one left here that none
 * reads any more.
 */
import type { Catalogue } from "./catalogues";

/** The namespaces the client components read, in the order of the reference catalogue. */
export const CLIENT_NAMESPACES = [
  "app",
  "languageSelector",
  "themeSelector",
  "sidebar",
  "navigation",
  "projectSwitcher",
  "breadcrumbs",
  "accountMenu",
  "accountName",
  "account",
  "originMark",
  "rowNature",
  "grid",
  "estimateGrid",
  "planningGrid",
  "gantt",
  "taskTree",
  "timelines",
  "remainingGrid",
  "risks",
  "actualCosts",
  "portfolio",
  "computedValue",
  "kanban",
  "contextBanner",
  "indicator",
  "share",
  "chart",
  "projectIndicators",
  "workload",
  "commands",
  "shortcuts",
  "columns",
  "help",
  "markdownEditor",
  "outcome",
  "tasks",
  "markRevision",
  "abandonAmendment",
  "amendmentAmount",
  "amendmentUpdate",
  "ownEstimateEntry",
  "ownEstimatesOutOfDate",
  "ownEstimateFirst",
  "rebaseReport",
  "mergeReport",
  "revisionCommands",
  "projectList",
  "projectStart",
  "generatePlanning",
  "projectFacts",
  "riskForm",
  "riskDelete",
  "riskOccurrence",
  "riskOccurrenceReport",
  "projectForm",
  "projectLists",
  "revisionScreen",
  "exitProject",
  "failure",
  "combobox",
  "colorPicker",
  "colours",
  "entryPicker",
  "reference",
  "admin",
  "functionGroups",
  "installation",
  "functions",
  "errors",
  "problemDetails",
  "permissions",
  "exchanges",
  "maintenance",
  "messages",
  "spending",
  "enums",
] as const satisfies readonly (keyof Catalogue)[];

/** A catalogue cut to the namespaces of the client components. */
export type ClientCatalogue = Pick<Catalogue, (typeof CLIENT_NAMESPACES)[number]>;

/** The namespaces of a catalogue that the client components read, and no other. */
export function clientCatalogue(catalogue: Catalogue): ClientCatalogue {
  return Object.fromEntries(
    CLIENT_NAMESPACES.map((namespace) => [namespace, catalogue[namespace]]),
  ) as ClientCatalogue;
}
