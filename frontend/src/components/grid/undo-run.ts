// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Undo and redo of a grid wired on the server (WF-IHM-0110, US-1450): the buttons, the menu and the
 * keys of `undo-commands.tsx` ask `undoLastChange` and `redoLastUndo`, the history being the
 * server's — kept by revision, by account and by session of sign-in — and never a stack of the
 * browser (WF-ARC-0070). The grid reads its nodes anew once the server answered (US-5740): the rows
 * it returned to their state, created or deleted, are the server's again, and the version the
 * structure moved on to (`NodesWritten.structure_lock_version`) is told the account, so that the
 * next write carries it. It reads its page whole for the few changes the nodes would not say
 * (`rereadsOf`), whose version comes with the page.
 *
 * A change undone is one write of the structure, counted in its account like the others: the
 * gestures and the confirmation of a paste wait for it, and it waits for them (#1224). It is
 * counted until what is read anew is shown, not until the action answered (US-3910): a move asked
 * in between would start from the neighbours of before the undo (`grid-reading.tsx`,
 * `page-reading.ts`). A command given while the grid is busy waits its turn in the queue of its
 * gestures (`gesture-queue.tsx`, US-5740), behind those asked before it; it is given up, and said
 * so, when the one it was aimed at writes nothing or may have written, for it would undo another
 * change. A refusal is told as
 * every screen tells one (`OutcomeNotice`), by the sentence of the catalogue its code and its
 * parameters name — the object a later change took up, the condition the history lacks, a session
 * of sign-in that carries no identifier — and stays told until it is dismissed or the next command
 * is given. A command done is announced with the depth left to undo or to redo
 * (`remaining_depth`). What is answered belongs to the structure it was sent in (défaut n° 1 de
 * `typescript.md`).
 */
"use client";

import { useLayoutEffect, useRef, useState } from "react";

import { redoLastUndo, undoLastChange } from "@/api/actions/history";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { useReadAnew } from "@/components/commands/outcome-notice";
import { useCountWrite } from "@/components/revisions/structure-writes";

import { useHold } from "./gesture-queue";
import type { NodesReading } from "./grid-reading";
import { usePageRead } from "./page-reading";
import type { StructureAccount } from "./structure-version";
import type { UndoCommand, UndoControl, UndoneCommand } from "./undo-commands";
import type { Rereads } from "./whole-readings";

/** What the server answers an undo or a redo with. */
type UndoResult = components["schemas"]["UndoResult"];

/** The structure a grid shows: its project, its revision, the structure itself. */
interface UndoScope {
  readonly project_id: string;
  readonly revision_id: string;
  readonly structure_id: string;
}

/** What was told, and the structure it was told for. */
interface Told {
  readonly structure: string;
  readonly outcome: Outcome<unknown>;
}

/** Commands given up, in the structure they waited in; a new value each time. */
interface GivenUp {
  readonly structure: string;
}

/** A command done, and the structure it was done in; `count` tells the same command done again. */
interface Done extends UndoneCommand {
  readonly structure: string;
}

/**
 * What an undo, or a redo, has read anew: the nodes of the grid alone, for a change of nodes the
 * grid has shown. The page whole otherwise: a start date or a label of a structure, which the page
 * shows out of the grid; an entry of a risk, whose answer says no version of the structure; and a
 * change of nodes the grid has not shown, which may be of another structure of the revision — the
 * history is that of all of them, and the answer does not name the one it wrote in.
 */
function rereadsOf({ undone, written }: UndoResult, knows: NodesReading["knows"]): Rereads {
  if (undone.kind === "structure_update") {
    return "undoneStructure";
  }
  if (written === null) {
    return "undoneRisk";
  }
  const bore = [...written.nodes, ...written.ancestors].map(({ node_id }) => node_id);
  return knows([...undone.node_ids, ...bore]) ? "nodes" : "undoneUnshown";
}

/**
 * Wire undo and redo on the history of the revision of a structure, whose writes `account` counts
 * and whose nodes `nodes` reads anew;
 * none for a grid that does not offer them (`offered`).
 */
export function useUndoRedo(
  scope: UndoScope,
  account: StructureAccount,
  offered: boolean | undefined,
  nodes: NodesReading,
): UndoControl | undefined {
  const held = useHeldCommand();
  const page = usePageRead();
  const countWrite = useCountWrite();
  const [told, setTold] = useState<Told>();
  const [done, setDone] = useState<Done>();
  const [givenUp, setGivenUp] = useState<GivenUp>();
  const structure = scope.structure_id;
  const shown = told?.structure === structure ? told.outcome : undefined;
  // A command lost once sent: the structure is read anew, and none is asked until it is back
  // (US-2240).
  const reading = useReadAnew(shown);
  const { queue } = account;
  useHold(queue, reading);
  const run = (command: UndoCommand) => {
    const ask = command === "undo" ? undoLastChange : redoLastUndo;
    const sent = held(ask(scope.project_id, scope.revision_id));
    // Counted until what is read anew is shown, in the structure the command was given in: one
    // the grid left since is not read anew for it.
    account.writing(
      sent.then<unknown>((outcome) => {
        if (outcome.kind !== "done" || !account.shows(structure)) {
          return outcome;
        }
        const rereads = rereadsOf(outcome.data, nodes.knows);
        if (rereads !== "nodes") {
          return page.read(rereads);
        }
        // The version the structure moved on to, told only for a change known to be of this
        // structure: that of another would have the next write refused. The page read whole brings
        // its own.
        const version = outcome.data.written?.structure_lock_version;
        if (version !== undefined) {
          account.reach(version);
        }
        return nodes.read(version);
      }),
      command,
    );
    void sent.then((outcome) => {
      if (outcome.kind === "done") {
        setDone((before) => ({
          structure,
          command,
          remaining: outcome.data.remaining_depth,
          count: (before?.count ?? 0) + 1,
        }));
        // A write of the structure like an entry: the screen of an amendment reads its amount anew
        // (US-4940, #6898), unless the grid left the structure the command was given in.
        if (account.shows(structure)) {
          countWrite();
        }
      } else {
        setTold({ structure, outcome });
      }
    });
  };
  // The command as last rendered, which one that waited is done by.
  const latest = useRef(run);
  useLayoutEffect(() => {
    latest.current = run;
  });
  const busy = account.busy || reading;
  const press = (command: UndoCommand) => {
    // One command at a time, and none while the structure is being written: the history the server
    // undoes is the one the writes under way are about to grow. It waits its turn behind them where
    // the grid has a queue (US-5740).
    if (busy && queue === undefined) {
      return;
    }
    // What was told goes as the command is given, not as it leaves: a refusal that comes between
    // the two stays. The one that has the structure read anew stays until it is.
    if (!reading) {
      setTold(undefined);
    }
    setDone(undefined);
    setGivenUp(undefined);
    if (queue !== undefined && (busy || nodes.reading || queue.waiting || queue.held)) {
      queue.ask(
        () => {
          latest.current(command);
        },
        {
          kind: command,
          givenUp: () => {
            setGivenUp({ structure });
          },
        },
      );
    } else {
      run(command);
    }
  };
  if (offered !== true) {
    return undefined;
  }
  return {
    press,
    busy: busy || queue?.waiting === true,
    queues: queue !== undefined,
    reading,
    outcome: shown,
    done: done?.structure === structure ? done : undefined,
    givenUp: givenUp?.structure === structure ? givenUp : undefined,
    clearGivenUp: () => {
      setGivenUp(undefined);
    },
    clear: () => {
      setTold(undefined);
      setDone(undefined);
    },
  };
}
