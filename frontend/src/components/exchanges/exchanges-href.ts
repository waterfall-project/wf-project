// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Where the header of the screen of a function leads to the imports and exports of the project
 * (FBS-4.3.4), in the same context, where the import of its own file is exercised (#521): the
 * estimate leads there when the project lists the import of an estimate, the remaining to commit
 * when it lists the import of a remaining to commit, as the server lists it (`available_commands`)
 * — available, or unavailable, which the screen presents with the conditions it lacks
 * (WF-IHM-0090), the guard of that screen. One screen of the imports, with its report before it is
 * applied (WF-INTF-0080): a costing engineer who does not read the planning reaches it so. None
 * when the import is not listed: the caller may not exercise it. The header draws the link, last of
 * its views (`HEADER_VIEWS.exchanges`, US-4320).
 *
 * Pure, and neither server nor client.
 */
import type { components } from "@/api/generated/schema";
import type { Project } from "@/components/context/reading";
import type { ProjectContext } from "@/navigation/context";
import { functionHref, leafOf } from "@/navigation/functions";

import { listsImport } from "./offers";

type ExchangeKind = components["schemas"]["ExchangeKind"];

/** The imports and exports of the project, a leaf of the planning with a screen of its own. */
const EXCHANGES = leafOf("FBS-4.3.4");

/**
 * The address of the imports and exports in the context of the screen, when the project lists the
 * import of the kind of file the screen imports; `undefined` otherwise.
 */
export function exchangesHref(
  project: Project,
  kind: ExchangeKind,
  context: ProjectContext,
): string | undefined {
  return listsImport(project, kind) ? functionHref(EXCHANGES, context) : undefined;
}
