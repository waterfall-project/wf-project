// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The commands of the cycle of the revisions that the screen of the revisions wires beside the
 * marking (US-0490): the opening of the current revision, which the project lists
 * (`create_revision`), which asks no description (written at the marking, US-4220), a background
 * task the tracker of the shell follows (`revision_open`, EP-45), and which leads to the revision
 * opened once it has succeeded; the abandon of the current revision,
 * which the revision lists (`abandon`), with a confirmation that says the project returns to its
 * last marked revision and that nothing undoes it (WF-IHM-0110); the designation of a marked
 * revision as the reference, which the revision lists (`designate_reference`), with a confirmation
 * that says what it fixes and that the project goes in progress if it bears its code
 * (WF-CYC-0030). Each is offered as the server lists it, available or naming what it lacks
 * (WF-IHM-0090); the refusal the server may still oppose is told under it, naming the condition.
 * The page is read again once a write is answered, so that the state of the project, its banner and
 * the read only of the estimate follow what the server now renders.
 */
"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import {
  abandonRevision,
  createRevision,
  designateReferenceRevision,
  prepareAmendment,
  readOpenedRevision,
} from "@/api/actions/revisions";
import type { BackgroundTask, Outcome } from "@/api/problem";
import { structureHref } from "@/components/context/structure";
import type { PrincipalVariant } from "@/components/shell/section-card";
import { Following } from "@/components/tasks/following";
import { useRunningTask, useTaskRunning } from "@/components/tasks/task-tracker";
import { type EndLine, taskAim } from "@/components/tasks/tracking";
import { Input } from "@/components/ui/input";

import { ConfirmedCommand } from "./confirmed-command";
import { commandIcon, PROJECT_COMMAND_ICONS, REVISION_COMMAND_ICONS } from "./icons";
import type { CommandOffer } from "./offer";
import { type ObjectNames, OutcomeNotice, SentenceNotice } from "./outcome-notice";

/** A revision a command is about: where it is, and how the screen names it. */
export interface RevisionSubject {
  readonly projectId: string;
  readonly revisionId: string;
  readonly name: string;
}

/** A revision to abandon, with the counter the screen read, which the abandon carries. */
export interface AbandonedRevision extends RevisionSubject {
  readonly lockVersion: number;
}

/** The path of the screen of the revisions of a project, with a revision read, if one is named. */
function revisionsPath(projectId: string, revisionId?: string): string {
  const path = `/projects/${projectId}/revisions`;
  return revisionId === undefined ? path : `${path}?revision_id=${revisionId}`;
}

/**
 * Offer the opening of the current revision, as the project lists it. The API hands the opening to
 * the worker (`revision_open`, EP-45): the task goes to the tracker of the shell, which follows it,
 * runs it again if it fails, and tells its failure with its motive; the command waits while it runs
 * — mounted anew, the one of the project it finds running (`useRunningTask`, #3404) —, and is given
 * back at its end. Succeeded, the revision its result designates is read (`readOpenedRevision`),
 * and the screen leads to it; a screen left meanwhile leads nowhere. A command found running at
 * mount (a task followed before a reload) only waits: it mounts no `Following`, so it leads to
 * nothing at the end of the task — the shell reads the screen anew, and the revision is listed.
 * A reading that fails, or a result that designates nothing, gives the command back and is told.
 * The rate update the API proposes stays a proposal, applied from the revision.
 */
export function CreateRevisionCommand({
  offer,
  projectId,
  names,
  variant,
}: {
  readonly offer: CommandOffer;
  readonly projectId: string;
  readonly names: ObjectNames;
  /** The variant the card of the history gives it, being its principal command. */
  readonly variant?: PrincipalVariant | undefined;
}) {
  const t = useTranslations("revisionCommands");
  const helps = useTranslations("commands");
  const router = useRouter();
  const aim = taskAim("revision_open", projectId);
  const [opening, setOpening] = useState<BackgroundTask>();
  const found = useRunningTask(aim);
  const running = useTaskRunning(opening?.task_id ?? found);
  // The revision opened, read before the screen leads to it, and its refusal told here.
  const [reading, setReading] = useState(false);
  const [read, setRead] = useState<Outcome<unknown>>();
  // A task succeeded that designates no revision: the lack is told, not a service out of reach.
  const [noResult, setNoResult] = useState(false);
  // The button of the command, which takes the focus back once that notice is dismissed.
  const command = useRef<HTMLButtonElement>(null);
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);
  const onOpened = useCallback(
    (line: EndLine) => {
      const { result_url: result } = line.task;
      // A succeeded task that designates nothing leads nowhere, and says so.
      if (result == null) {
        setNoResult(true);
        return;
      }
      setReading(true);
      // The action may be rejected (network, server of Next, a result of no form): the command is
      // given back and the failure told, as for a server that does not answer.
      void readOpenedRevision(result)
        .catch((): Outcome<{ revision_id: string }> => ({ kind: "unreachable" }))
        .then((revision) => {
          if (!here.current) {
            return;
          }
          setReading(false);
          if (revision.kind === "done") {
            router.push(revisionsPath(projectId, revision.data.revision_id));
          } else {
            setRead(revision);
          }
        });
    },
    [projectId, router],
  );
  const open = () => createRevision(projectId, { apply_rate_update: false });
  return (
    <>
      <ConfirmedCommand
        offer={offer}
        buttonRef={command}
        variant={variant}
        label={t("create")}
        help={helps("project.create_revision.help")}
        icon={commandIcon(PROJECT_COMMAND_ICONS.create_revision)}
        statement={t("createStatement")}
        submit={t("createSubmit")}
        names={names}
        subject={names[projectId]}
        run={open}
        running={running || reading}
        done={() => t("createQueued")}
        onDone={(task) => {
          setRead(undefined);
          setNoResult(false);
          setOpening(task);
        }}
      />
      {opening === undefined ? null : (
        <Following
          key={opening.task_id}
          task={opening}
          subject={names[projectId]}
          command={open}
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
        outcome={read}
        names={names}
        subject={names[projectId]}
        onClear={() => {
          setRead(undefined);
        }}
      />
    </>
  );
}

/**
 * Offer the abandon of the current revision, confirmed; abandoned, the screen leaves the address of
 * the revision, which is no more, for the revisions of the project.
 */
export function AbandonCommand({
  offer,
  revision,
  names,
}: {
  readonly offer: CommandOffer;
  readonly revision: AbandonedRevision;
  readonly names: ObjectNames;
}) {
  const t = useTranslations("revisionCommands");
  const helps = useTranslations("commands");
  const router = useRouter();
  const [left, setLeft] = useState(false);
  // After the status is told, and noted, in the same commit: its effect comes first.
  useEffect(() => {
    if (left) {
      router.replace(revisionsPath(revision.projectId));
    }
  }, [left, router, revision.projectId]);
  return (
    <ConfirmedCommand
      offer={offer}
      label={t("abandon.label")}
      help={helps("revision.abandon.help")}
      icon={commandIcon(REVISION_COMMAND_ICONS.abandon)}
      statement={t("abandon.statement")}
      submit={t("abandon.submit")}
      names={names}
      subject={revision.name}
      run={() => abandonRevision(revision.projectId, revision.revisionId, revision.lockVersion)}
      done={() => t("abandon.done")}
      onDone={() => {
        setLeft(true);
      }}
    />
  );
}

/** Offer the designation of a marked revision as the reference, confirmed. */
export function DesignateCommand({
  offer,
  revision,
  projectLockVersion,
  names,
}: {
  readonly offer: CommandOffer;
  readonly revision: RevisionSubject;
  /** The counter of the project as the screen read it: the designation writes the project. */
  readonly projectLockVersion: number;
  readonly names: ObjectNames;
}) {
  const t = useTranslations("revisionCommands");
  const state = useTranslations("enums.ProjectState");
  const helps = useTranslations("commands");
  return (
    <ConfirmedCommand
      offer={offer}
      label={t("designate.label")}
      help={helps("revision.designate_reference.help")}
      icon={commandIcon(REVISION_COMMAND_ICONS.designate_reference)}
      statement={t("designate.statement", { name: revision.name, state: state("in_progress") })}
      submit={t("designate.submit")}
      names={names}
      subject={revision.name}
      run={() =>
        designateReferenceRevision(revision.projectId, revision.revisionId, projectLockVersion)
      }
      done={(project) => t("designate.done", { name: revision.name, state: state(project.state) })}
    />
  );
}

/**
 * Offer the preparation of an amendment, as the current revision lists it (`create_structure`): the
 * label is asked, the differential created, and the screen opens it in the grid of the planning,
 * where the gestures of the structure apply (US-0460, US-0500).
 */
export function PrepareAmendmentCommand({
  offer,
  revision,
  names,
  grid,
}: {
  readonly offer: CommandOffer;
  readonly revision: RevisionSubject;
  readonly names: ObjectNames;
  /**
   * The path of the grid the command is offered from (US-4960): « Nouvel avenant », which opens the
   * amendment in that same grid; without it, « Préparer un avenant » of the screen of the
   * revisions, which opens it in the planning.
   */
  readonly grid?: string | undefined;
}) {
  const t = useTranslations("revisionCommands.amendment");
  const helps = useTranslations("commands");
  const router = useRouter();
  const field = useId();
  const address = useSearchParams();
  const [label, setLabel] = useState("");
  const here = grid !== undefined;
  return (
    <ConfirmedCommand
      offer={offer}
      label={here ? t("newLabel") : t("label")}
      help={helps("revision.create_structure.help")}
      icon={commandIcon(REVISION_COMMAND_ICONS.create_structure)}
      // On a grid the banner has no room for a name: the icon alone, named and described (US-4960).
      iconOnly={here}
      statement={here ? t("statementHere") : t("statement")}
      submit={t("submit")}
      ready={label.trim() !== ""}
      names={names}
      subject={revision.name}
      run={() => prepareAmendment(revision.projectId, revision.revisionId, label.trim())}
      done={(structure) => t("done", { label: structure.label })}
      onDone={(structure) => {
        setLabel("");
        // On a grid, its filters and its sub-project stay: the amendment opens in the same reading.
        router.push(
          here
            ? structureHref(grid, new URLSearchParams(address), {
                structure_id: structure.structure_id,
                kind: "amendment",
              })
            : `/projects/${revision.projectId}/revisions/${revision.revisionId}/planning?structure=${structure.structure_id}`,
        );
      }}
    >
      <div className="space-y-1">
        <label htmlFor={field} className="block text-sm font-medium">
          {t("name")}
        </label>
        <Input
          id={field}
          value={label}
          required
          maxLength={300}
          onChange={(event) => {
            setLabel(event.target.value);
          }}
          className="max-w-sm"
        />
      </div>
    </ConfirmedCommand>
  );
}
