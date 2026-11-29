// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The chain of the lines « Insérer, puis une autre » makes from one dialog (US-3650): each line
 * goes after the one the answer to the last write named, and what a write answered decides whether
 * the dialog stays open, which line the focus follows once it is closed, and what the session
 * remembers. Pure: it reads the outcome of a write, never writes.
 */
import type { Outcome } from "@/api/problem";

import type { NodesWritten } from "./nodes";

/** A node an answer wrote. */
export type Written = NodesWritten["nodes"][number];

/** The line a dialog is about to write, as far as the chain is concerned. */
export interface LineChain {
  /** The dialog stays open for the next line once this one is written. */
  readonly another: boolean;
  /** The last line this dialog wrote, the one this goes after; none for the first of a chain. */
  readonly after: Written | undefined;
  /** The node the line is created under, which the line answered must be found under. */
  readonly parent: string | null | undefined;
  /** What the session remembers of the line, once it is written and not before. */
  readonly remember: () => void;
}

/** What an answer to a line decides. */
export interface ChainStep {
  /** The dialog stays open, the line written the one the next follows. */
  readonly stays: boolean;
  /** The line written, found among the nodes the answer holds. */
  readonly created: Written | undefined;
  /** The line the focus goes to once the dialog is closed after a chain; none outside a chain. */
  readonly follows: Written | undefined;
}

/**
 * The line an answer to a creation wrote: the line under the parent asked, never the first node the
 * answer holds, which another write could have put there.
 */
export function lineWritten(
  outcome: Outcome<NodesWritten>,
  parent: string | null | undefined,
): Written | undefined {
  return outcome.kind === "done"
    ? outcome.data.nodes.find((node) => node.kind === "estimate_line" && node.parent_id === parent)
    : undefined;
}

/**
 * What an answer does to a chain. The dialog stays open only for a line written and found; a refusal
 * — or an answer that names no such line — closes it, the focus following the last line the chain
 * did write, the one just written when it closes the chain.
 */
export function stepOf(outcome: Outcome<NodesWritten>, line: LineChain): ChainStep {
  const created = lineWritten(outcome, line.parent);
  const stays = line.another && created !== undefined;
  return {
    stays,
    created,
    follows: stays || line.after === undefined ? undefined : (created ?? line.after),
  };
}
