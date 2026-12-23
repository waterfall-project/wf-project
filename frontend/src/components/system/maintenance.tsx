// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The maintenance of a restoration of the platform, as a screen reads it (WF-ADM-0160, #604): the
 * restoration closes every session, and the API answers nothing but its probe (`getLiveness`) until
 * it is done. The screen that asked it follows its task while the platform still serves, then the
 * probe; any other screen — the screen of failure, which whoever meets the maintenance sees — the
 * probe alone. Said in place of the screen: the restoration waiting, the platform about to go under
 * maintenance; then the platform under maintenance and every user signed out; then the restoration
 * done and the way to sign in again.
 */
"use client";

import { CircleCheck, LoaderCircle, LogIn, TriangleAlert, Wrench } from "lucide-react";
import { useTranslations } from "next-intl";
import { unstable_rethrow } from "next/navigation";
import { useEffect, useState } from "react";

import { type Liveness, readLiveness } from "@/api/actions/backups";
import { readBackgroundTask } from "@/api/actions/tasks";
import type { Problem } from "@/api/problem";
import { SignIn } from "@/components/commands/outcome-notice";

/** How long the screen waits before asking again where the restoration stands, in ms. */
export const RESTORATION_POLL = 2000;

/**
 * Where a restoration stands, as the screen reads it: `asking`, nothing read yet; `serving`, the
 * platform serves and no restoration was followed; `queued`, the task waits, the platform serving;
 * `maintenance`; `abandoned`, the maintenance kept by a restoration abandoned once it began to
 * replace the databases, which only the operator lifts; `done`, the maintenance lifted, the
 * sessions closed; `signed_out`, the task no longer read for want of a session before any
 * maintenance was seen — the session may have expired while the task waited, nothing says the
 * restoration took place; `failed`, refused before the maintenance, with its motive.
 */
export type RestorationPhase =
  | {
      readonly kind:
        "asking" | "serving" | "queued" | "maintenance" | "abandoned" | "done" | "signed_out";
    }
  | { readonly kind: "failed"; readonly problem: Problem };

/** The motive of a task that failed without one: the unexpected error. */
const UNEXPECTED: Problem = { code: "INTERNAL_ERROR", status: 500 };

const QUEUED: RestorationPhase = { kind: "queued" };
const MAINTENANCE: RestorationPhase = { kind: "maintenance" };
const ABANDONED: RestorationPhase = { kind: "abandoned" };
const DONE: RestorationPhase = { kind: "done" };
const SIGNED_OUT: RestorationPhase = { kind: "signed_out" };

/**
 * How many reads of the task in a row may fail — refused, or the API out of reach — before the
 * screen says so instead of waiting on: a lasting refusal (404, 403) is not a queue.
 */
export const UNREAD_LIMIT = 10;

/** The reads of the task that gave nothing, in a row, of one follow-up. */
interface Misses {
  count: number;
}

/** The phases after which nothing more is asked. */
const ENDED: ReadonlySet<RestorationPhase["kind"]> = new Set([
  "serving",
  "done",
  "signed_out",
  "failed",
]);

/** The maintenance the probe says, ordinary or kept by a restoration abandoned; none otherwise. */
function maintenancePhase(live: Liveness): RestorationPhase | undefined {
  if (live === "maintenance") {
    return MAINTENANCE;
  }
  return live === "maintenance_abandoned" ? ABANDONED : undefined;
}

/**
 * The read of the task; a request lost — the action rejected, the front redeployed — is the API
 * out of reach, which counts as a read that gave nothing. An error of Next goes on: it handles it
 * itself.
 */
async function readTask(taskId: string): ReturnType<typeof readBackgroundTask> {
  try {
    return await readBackgroundTask(taskId);
  } catch (error) {
    unstable_rethrow(error);
    return { kind: "unreachable" };
  }
}

/**
 * Where a restoration stands by its task, the platform serving and no maintenance seen: done once
 * it succeeded, failed with its motive, or still to come. Read for want of a session, it says
 * nothing of the restoration — the session may have expired while the task waited —: `signed_out`,
 * not `done`. Unless the probe, asked again, now says the maintenance: the restoration closes every
 * session once it holds it, which may fall between the probe and the read of the task.
 * A read refused or out of reach is waited out, but not for ever: after `UNREAD_LIMIT` in a row,
 * the screen says the refusal of the last, or the unexpected error for the API out of reach.
 */
async function taskPhase(taskId: string, misses: Misses): Promise<RestorationPhase> {
  const read = await readTask(taskId);
  if (read.kind === "signed_out") {
    return maintenancePhase(await readLiveness()) ?? SIGNED_OUT;
  }
  if (read.kind !== "done") {
    misses.count += 1;
    if (misses.count < UNREAD_LIMIT) {
      return QUEUED;
    }
    return { kind: "failed", problem: "problem" in read ? read.problem : UNEXPECTED };
  }
  misses.count = 0;
  if (read.data.status === "failed") {
    return { kind: "failed", problem: read.data.problem ?? UNEXPECTED };
  }
  return read.data.status === "succeeded" ? DONE : QUEUED;
}

/**
 * Where a restoration stands by what the probe says, and whether a maintenance was seen; the task
 * read when there is one and the platform serves; `undefined` when nothing can be said yet.
 */
async function phaseOf(
  live: Liveness,
  seen: boolean,
  taskId: string | undefined,
  misses: Misses,
): Promise<RestorationPhase | undefined> {
  const maintenance = maintenancePhase(live);
  if (maintenance !== undefined) {
    return maintenance;
  }
  if (seen) {
    return live === "ok" ? DONE : undefined;
  }
  if (taskId === undefined) {
    return { kind: "serving" };
  }
  return live === "ok" ? taskPhase(taskId, misses) : undefined;
}

/**
 * Follow the platform until a restoration is done: the task given, while the platform serves, then
 * the probe; with no task, the probe alone, which says `serving` at once unless a maintenance is
 * under way. A maintenance seen, the platform serving again is the restoration done. An answer
 * that comes once the screen is gone, or follows another task, is dropped. A request lost — the
 * action rejected, the network cut, the front redeployed — is the platform out of reach: nothing
 * is said of it, and the next turn is planned all the same.
 */
export function useRestorationPhase(taskId: string | undefined): RestorationPhase {
  const [phase, setPhase] = useState<RestorationPhase>({ kind: "asking" });
  useEffect(() => {
    let stopped = false;
    let seen = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const misses: Misses = { count: 0 };
    const ask = async (): Promise<RestorationPhase | undefined> => {
      try {
        const live = await readLiveness();
        return stopped ? undefined : await phaseOf(live, seen, taskId, misses);
      } catch {
        return undefined;
      }
    };
    const step = async () => {
      const next = await ask();
      if (stopped) {
        return;
      }
      seen ||= next?.kind === "maintenance" || next?.kind === "abandoned";
      if (next !== undefined) {
        setPhase(next);
      }
      if (next === undefined || !ENDED.has(next.kind)) {
        timer = setTimeout(() => void step(), RESTORATION_POLL);
      }
    };
    void step();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [taskId]);
  return phase;
}

interface NoticeKeys {
  readonly title: "title" | "doneTitle" | "abandonedTitle";
  readonly message: "pending" | "maintenance" | "abandoned" | "done";
}

const WAITING_KEYS: NoticeKeys = { title: "title", message: "pending" };

/** The title and the message of a restoration, by phase; the restoration waiting says `pending`. */
const NOTICE_KEYS: Partial<Record<RestorationPhase["kind"], NoticeKeys>> = {
  maintenance: { title: "title", message: "maintenance" },
  abandoned: { title: "abandonedTitle", message: "abandoned" },
  done: { title: "doneTitle", message: "done" },
};

/** Where the outcome of a restoration is read, and where the sign-in that follows it comes back. */
const AUDIT_LOG_SCREEN = "/admin/audit-log";

/**
 * The screen of a restoration whose task can no longer be read for want of a session, before any
 * maintenance was seen: the way to sign in again, without saying whether the restoration was made.
 */
function SignedOutNotice() {
  const t = useTranslations("maintenance");
  return (
    <section
      role="status"
      aria-label={t("signedOutTitle")}
      className="max-w-prose space-y-2 text-sm"
    >
      <h1 className="flex items-center gap-2 text-lg font-semibold">
        <LogIn aria-hidden="true" className="size-5 shrink-0" />
        {t("signedOutTitle")}
      </h1>
      <p>{t("signedOut")}</p>
      <SignIn reauthenticate returnTo={AUDIT_LOG_SCREEN} />
    </section>
  );
}

/**
 * The screen of a restoration, by where it stands: asked but not begun — the task waits, the
 * platform still serves, no session closed yet —, that the platform is about to go under
 * maintenance; under maintenance, that every user is signed out until it ends; under the
 * maintenance of a restoration abandoned, that the platform stays so until the operator restores
 * again or lifts it; done, that it is, and the way to sign in again; its task out of reach for want
 * of a session, the way to sign in again alone.
 */
export function RestorationNotice({ phase }: { readonly phase: RestorationPhase }) {
  const t = useTranslations("maintenance");
  if (phase.kind === "signed_out") {
    return <SignedOutNotice />;
  }
  const done = phase.kind === "done";
  const abandoned = phase.kind === "abandoned";
  const keys = NOTICE_KEYS[phase.kind] ?? WAITING_KEYS;
  return (
    <section
      role="status"
      aria-label={abandoned ? t("abandonedTitle") : t("title")}
      className="max-w-prose space-y-2 text-sm"
    >
      <h1 className="flex items-center gap-2 text-lg font-semibold">
        {done ? (
          <CircleCheck aria-hidden="true" className="size-5 shrink-0" />
        ) : (
          <Wrench aria-hidden="true" className="size-5 shrink-0" />
        )}
        {t(keys.title)}
      </h1>
      {done ? (
        <>
          <p>{t(keys.message)}</p>
          <SignIn reauthenticate />
        </>
      ) : (
        <p className="flex items-start gap-1.5">
          {abandoned ? (
            // Nothing lifts the maintenance kept by itself: a fixed icon, not a wheel that turns.
            <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          ) : (
            <LoaderCircle aria-hidden="true" className="mt-0.5 size-4 shrink-0 animate-spin" />
          )}
          {t(keys.message)}
        </p>
      )}
    </section>
  );
}
