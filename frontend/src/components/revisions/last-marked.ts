// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The last revision marked of a project (US-4220), which the marking compares with. */
import type { Revision } from "@/components/context/read-only";

/** The last marked revision of a project: where it is, and the version name it was marked with. */
export interface LastMarked {
  readonly revisionId: string;
  readonly versionName: string;
}

/**
 * The last revision marked of the project, by its instant of marking — compared as instants, not
 * as texts, which two offsets of the same instant would order wrongly —; `undefined` when none is
 * marked.
 */
export function lastMarkedOf(
  revisions: readonly Pick<Revision, "revision_id" | "status" | "marked_at" | "version_name">[],
): LastMarked | undefined {
  let last: { at: number; revisionId: string; versionName: string } | undefined;
  for (const one of revisions) {
    if (one.status !== "marked" || one.marked_at == null || one.version_name == null) {
      continue;
    }
    const at = Date.parse(one.marked_at);
    if (Number.isNaN(at)) {
      continue;
    }
    if (last === undefined || at >= last.at) {
      last = { at, revisionId: one.revision_id, versionName: one.version_name };
    }
  }
  return last === undefined
    ? undefined
    : { revisionId: last.revisionId, versionName: last.versionName };
}
