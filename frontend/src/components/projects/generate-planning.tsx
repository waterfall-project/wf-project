// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * « Engendrer le planning », on the screen of the work breakdown (FBS-4.2.1, US-0490, #1058): the
 * second step of the planning started from the encart of the project, after the work breakdown is
 * entered (WF-PRJ-0030). Offered as the revision in progress lists `generate_skeleton`, available
 * or naming what it lacks (WF-IHM-0090). It calls the same operation as the empty grid of the
 * planning (`generatePlanningSkeleton`) and reads the page anew once the server has answered —
 * generated, so that the state of the project follows (#819.6); refused with a conflict (409), so
 * that the command the server no longer offers is no longer offered (#819.5), the refusal told
 * under it (`OutcomeNotice`). Generated, the screen leads to the grid of the planning.
 *
 * A project without revision (#1358) lists the generation itself and opens the revision first
 * (`createRevision`, the rates kept), then generates on the revision it is given; the generation
 * does not open it by itself. The opening is a background task (`revision_open`, EP-45): handed to
 * the tracker of the shell, which follows it, the command waiting meanwhile; succeeded, the
 * revision it designates is read (`readOpenedRevision`) and the skeleton generated on it; failed,
 * the tracker tells why, and the command is given back, to ask the opening again. Refused, the
 * generation leaves the revision open with its structure empty: the page is read anew, and the
 * revision lists the command from then on. A conflict of the opening — a revision opened meanwhile
 * — is read anew as well. A screen left before the opening has ended generates nothing: the
 * revision opened lists the generation, offered again on this screen. The answer of a call that
 * outlives the screen leads nowhere: the page the user is on is not taken away from them. The
 * button stays the same element through the reading anew, so that it keeps the focus and the
 * outcome told under it.
 */
"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";

import { generatePlanningSkeleton } from "@/api/actions/nodes";
import { createRevision, readOpenedRevision } from "@/api/actions/revisions";
import type { BackgroundTask, Outcome } from "@/api/problem";
import { Command } from "@/components/commands/command";
import { commandIcon, REVISION_COMMAND_ICONS } from "@/components/commands/icons";
import type { CommandOffer } from "@/components/commands/offer";
import { OutcomeNotice, SentenceNotice } from "@/components/commands/outcome-notice";
import { Following } from "@/components/tasks/following";
import { useRunningTask, useTaskRunning } from "@/components/tasks/task-tracker";
import { type EndLine, taskAim } from "@/components/tasks/tracking";

import { OPENED_REVISION } from "./start-offers";

/**
 * The revision the planning is generated in, what the project or the revision offers, and where the
 * grid is.
 */
export interface GeneratePlanningProps {
  readonly projectId: string;
  /** The revision in progress, or `undefined` for a project without one, which opens it. */
  readonly revisionId: string | undefined;
  readonly offer: CommandOffer;
  /**
   * The grid of the planning of the revision, its context kept; for a project without revision, the
   * address built with `OPENED_REVISION` in place of the revision it opens.
   */
  readonly planningHref: string;
}

/** Offer to generate the planning from the work breakdown, and lead to the grid once generated. */
export function GeneratePlanning({
  projectId,
  revisionId,
  offer,
  planningHref,
}: GeneratePlanningProps) {
  const t = useTranslations("generatePlanning");
  const helps = useTranslations("commands");
  const router = useRouter();
  // The opening of the revision handed to the tracker; else, mounted anew, the one of the project
  // that runs (#3404): the command waits while it runs.
  const aim = taskAim("revision_open", projectId);
  const [opening, setOpening] = useState<BackgroundTask>();
  const found = useRunningTask(aim);
  const running = useTaskRunning(opening?.task_id ?? found);
  // The generation that follows the opening, under way, and what the API answered of it.
  const [generating, setGenerating] = useState(false);
  const [generated, setGenerated] = useState<Outcome<unknown>>();
  // A task succeeded that designates no revision: the lack is told, not a service out of reach.
  const [noResult, setNoResult] = useState(false);
  // The button of the command, which takes the focus back once that notice is dismissed.
  const command = useRef<HTMLButtonElement>(null);
  // Whether the screen is still the one the call was made from: it is not once left.
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);
  /** Generate on the revision given, then read the page anew and lead to its grid. */
  const generateOn = useCallback(
    async (target: string, opened: boolean): Promise<Outcome<unknown>> => {
      const outcome = await generatePlanningSkeleton(projectId, target);
      if (!here.current) {
        return outcome;
      }
      if (outcome.kind === "done" || outcome.kind === "conflict" || opened) {
        router.refresh();
      }
      if (outcome.kind === "done") {
        router.push(planningHref.replace(OPENED_REVISION, () => target));
      }
      return outcome;
    },
    [projectId, planningHref, router],
  );
  // The opening succeeded: the revision its result designates is read, and generated on.
  const onOpened = useCallback(
    (line: EndLine) => {
      const { result_url: result } = line.task;
      if (result == null) {
        setNoResult(true);
        return;
      }
      setGenerating(true);
      // An action rejected (network, server of Next, a result of no form) gives the command back
      // and is told as a server that does not answer.
      void readOpenedRevision(result)
        .then((read) => (read.kind === "done" ? generateOn(read.data.revision_id, true) : read))
        .catch((): Outcome<unknown> => ({ kind: "unreachable" }))
        .then((outcome) => {
          if (here.current) {
            setGenerating(false);
            setGenerated(outcome.kind === "done" ? undefined : outcome);
          }
        });
    },
    [generateOn],
  );
  const generate = async (): Promise<Outcome<unknown>> => {
    setGenerated(undefined);
    setNoResult(false);
    if (revisionId !== undefined) {
      return generateOn(revisionId, false);
    }
    const opened = await createRevision(projectId, { apply_rate_update: false });
    if (opened.kind === "done") {
      setOpening(opened.data);
    } else if (opened.kind === "conflict" && here.current) {
      router.refresh();
    }
    return opened;
  };
  return (
    <section aria-label={t("title")} className="space-y-2">
      <h2 className="text-base font-semibold">{t("title")}</h2>
      <p className="text-sm text-muted-foreground">{t("lead")}</p>
      <Command
        offer={offer}
        label={t("label")}
        help={helps("project.generate_skeleton.help")}
        icon={commandIcon(REVISION_COMMAND_ICONS.generate_skeleton)}
        action={generate}
        running={running || generating}
        buttonRef={command}
      />
      {opening === undefined ? null : (
        <Following
          key={opening.task_id}
          task={opening}
          command={() => createRevision(projectId, { apply_rate_update: false })}
          aim={aim}
          onSucceeded={onOpened}
        />
      )}
      {noResult ? (
        <SentenceNotice
          sentence={t("openedNoResult")}
          onClear={() => {
            setNoResult(false);
          }}
          onDismissed={() => {
            command.current?.focus();
          }}
        />
      ) : null}
      <OutcomeNotice
        outcome={generated}
        onClear={() => {
          setGenerated(undefined);
        }}
      />
    </section>
  );
}
