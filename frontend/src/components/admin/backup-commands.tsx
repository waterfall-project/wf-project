// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The commands of the backups (FBS-1.4, EP-02/L43c, EP-14/L42h, US-0440): start one, under the
 * permission of the catalogue that guards it (`backups.write`, WF-ADM-0100); deposit a backup
 * copied out of another installation, in the parts the server cuts it into (#350), then restore the
 * platform from it, under the permission of the restoration (`platform_restore`) — the deposit is
 * no command of a backup of the list, which none lists —; and, on each backup, those it lists
 * (`available_commands`, WF-IHM-0090) — mark it to be kept or no longer, whichever changes its
 * marking; download it; restore the platform from it —, each absent when the backup does not list
 * it, available, or unavailable with the conditions it lacks, as the server says them: a backup
 * not yet verified neither downloads nor restores, nothing restores while a backup runs, and
 * nothing but a download goes while a restoration runs. The front deduces none of it from the
 * session nor from the state of the backup. None deletes a backup. The rules are the guide's:
 * « Les écrans de l'administration ».
 *
 * A command the server lists unavailable stays presented, marked `aria-disabled` and described by
 * the conditions it lacks, as the activations of the reference data are (`UnavailableCellCommand`):
 * a press does not run it, and says in the region of the list what it lacks. The refusal of a
 * command the server opposes all the same — a state that forbids it (409), the condition named — is
 * told above the list as any other (`useListReport`).
 *
 * A backup has no counter: a marking answered shows the backup as the server answered it while each
 * reading anew of the page reads it as the one before did (`BackupCommands`). A restoration, from
 * a backup of the list or from a deposit, is confirmed in the one dialog (`RestoreDialog`), then
 * followed by the screen of its maintenance (`Restoration`).
 */
"use client";

import { Archive, ArchiveRestore, DatabaseBackup, Download, History, Upload } from "lucide-react";
import { usePathname, useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import {
  createContext,
  type MouseEvent,
  type ReactNode,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  completeBackupDeposit,
  type FileUpload,
  openBackupDeposit,
  retainBackup,
  sendBackupPart,
  startBackup,
} from "@/api/actions/backups";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { WaitingIcon, waitingAttributes } from "@/components/commands/waiting";
import { LocalTime, useLocalTimestamp } from "@/components/local-time";
import { useNoteMessage } from "@/components/notices/message-history";
import { type Said, type Say, useSaid } from "@/components/notices/said";
import { CellCommand, UnavailableCellCommand } from "@/components/reference/cell-command";
import { ANOTHER_OBJECT, focusBack, WrittenRegion } from "@/components/reference/commands";
import { useListReading } from "@/components/reference/list-reading";
import { useListReport } from "@/components/reference/reactivation";
import { SectionCard, type PrincipalVariant } from "@/components/shell/section-card";
import type { ResultRefusal } from "@/components/tasks/result-refusal";
import {
  afterReveal,
  useRunningTask,
  useTaskRunning,
  useTrackTask,
} from "@/components/tasks/task-tracker";
import { INSTALLATION, taskAim } from "@/components/tasks/tracking";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/components/ui/utils";
import { formatTimestamp } from "@/i18n/format";

import { type Backup, downloadHref, withoutDownloadRefusal } from "./backup-address";
import { RestoreDialog, type RestoreSubject } from "./restore-dialog";

/** A command a backup lists, as the contract names it. */
type BackupCommand = Backup["available_commands"][number]["command"];

/** The answers to the markings, by backup, and the reading of the page they lie over. */
interface Held {
  readonly reading: readonly Backup[];
  readonly answers: ReadonlyMap<string, Backup>;
}

/** The restoration open, and the command that opened it, which the focus goes back to. */
interface Opened {
  readonly backup: Backup;
  readonly trigger: HTMLElement;
}

/** The commands of the list: the backups as shown, what the last one did, the restoration open. */
interface Commands {
  readonly shown: readonly Backup[];
  readonly answer: (answer: Backup) => void;
  readonly said: Said | undefined;
  readonly say: Say;
  readonly opened: Opened | undefined;
  readonly open: (opened: Opened | undefined) => void;
}

/** The commands of the list of the backups; none outside it. */
const ListCommands = createContext<Commands | undefined>(undefined);

/**
 * The answers kept over a reading anew: those of the backups it reads as the reading before did; a
 * backup it reads otherwise, or no longer, lets its answer go, for good.
 */
function reread(held: Held, reading: readonly Backup[]): Held {
  const before = new Map(held.reading.map((backup) => [backup.backup_id, backup.is_retained]));
  const now = new Map(reading.map((backup) => [backup.backup_id, backup.is_retained]));
  const answers = new Map(
    [...held.answers].filter(([id]) => now.has(id) && now.get(id) === before.get(id)),
  );
  return { reading, answers };
}

/**
 * The commands of the list of the backups. The answers follow each reading of the page as it
 * arrives: the state is adjusted while rendering when the backups read change — the pattern React
 * admits for a state derived from a prop that changes (défaut n° 22 de `typescript.md`).
 */
export function BackupCommands({
  backups,
  children,
}: {
  /** The backups of the page, as the server read them. */
  readonly backups: readonly Backup[];
  readonly children: ReactNode;
}) {
  const [held, setHeld] = useState<Held>(() => ({ reading: backups, answers: new Map() }));
  const [said, say] = useSaid();
  const [opened, open] = useState<Opened>();
  let current = held;
  if (held.reading !== backups) {
    current = reread(held, backups);
    setHeld(current);
  }
  const { reading, answers } = current;
  const commands = useMemo<Commands>(
    () => ({
      shown:
        answers.size === 0
          ? reading
          : reading.map((backup) => answers.get(backup.backup_id) ?? backup),
      answer: (answer) => {
        setHeld((before) => ({
          reading: before.reading,
          answers: new Map(before.answers).set(answer.backup_id, answer),
        }));
      },
      said,
      say,
      opened,
      open,
    }),
    [reading, answers, said, say, opened],
  );
  return <ListCommands value={commands}>{children}</ListCommands>;
}

/** The backups of a page as the list shows them, its markings answered; as read outside a list. */
export function useShownBackups(backups: readonly Backup[]): readonly Backup[] {
  return useContext(ListCommands)?.shown ?? backups;
}

/** What a backup aims at: the installation, by which its command finds it again (#3404). */
const BACKUP_AIM = taskAim("backup", INSTALLATION);

/**
 * The command that starts a backup now, the principal one of the card of the list, drawn at the
 * variant the card gives it — filled, it triggers (`SectionCard`): the task goes to the tracker
 * with it, to run it again.
 */
export function StartBackupButton({ variant }: { readonly variant: PrincipalVariant }) {
  const t = useTranslations("admin.backups");
  const commands = useContext(ListCommands);
  const list = useListReport();
  const track = useTrackTask();
  const own = useHeldCommand();
  const held = list?.held ?? own;
  // Busy from the press to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  // A write of the list lost once sent: the list is read anew, and this waits until it is back
  // (US-2240).
  const reading = useListReading();
  // The task of the last backup asked — else, mounted anew, the backup that runs (#3404): the
  // command waits while it runs (WF-IHM-0080, #3279).
  const [started, setStarted] = useState<string>();
  const found = useRunningTask(BACKUP_AIM);
  const running = useTaskRunning(started ?? found);
  const waiting = busy || running || reading;
  return (
    <Button
      type="button"
      variant={variant}
      size="sm"
      {...waitingAttributes(waiting)}
      onClick={() => {
        if (waiting) {
          return;
        }
        const generation = list?.generation ?? 0;
        setBusy(true);
        void held(startBackup()).then((outcome) => {
          setBusy(false);
          if (outcome.kind === "done") {
            track(outcome.data, { command: startBackup, aim: BACKUP_AIM });
            setStarted(outcome.data.task_id);
            // The tracker notes the task handed over: the history has it once.
            commands?.say(t("started"), { noted: false });
          } else {
            list?.report({ outcome, generation, names: {}, target: "start" });
          }
        });
      }}
    >
      <WaitingIcon waiting={waiting} icon={<DatabaseBackup aria-hidden="true" />} />
      {t("start")}
    </Button>
  );
}

/**
 * The head of the list, for a session that exercises a command: the region that says what the last
 * one did. The command that starts a backup is the principal one of the card (`StartBackupButton`).
 */
export function BackupHead() {
  const said = useContext(ListCommands)?.said;
  return <WrittenRegion said={said} />;
}

/**
 * A command of a backup the server lists unavailable, with the conditions it lacks
 * (`UnavailableCellCommand`): pressed, it says them in the region of the list, after the command
 * named by the date of the backup.
 */
function UnavailableCommand({
  name,
  help,
  offer,
  children,
}: {
  /** The accessible name of the command, which names the backup by its date. */
  readonly name: string;
  /** What the command does, translated. */
  readonly help: string;
  readonly offer: CommandOffer;
  readonly children: ReactNode;
}) {
  const t = useTranslations("admin.backups");
  const commands = useContext(ListCommands);
  return (
    <UnavailableCellCommand
      name={name}
      help={help}
      offer={offer}
      onPress={(unmet) => {
        commands?.say(t("unavailable", { command: name, unmet }), { noted: false });
      }}
    >
      {children}
    </UnavailableCellCommand>
  );
}

/** The offer a backup lists of a command; none when it does not list it. */
function offerOf(backup: Backup, command: BackupCommand) {
  return findOffer(backup.available_commands, command);
}

/**
 * Whether a backup is marked to be kept, by a mark and a word, and the command that changes its
 * marking as the backup lists it — to keep, or no longer —, named after its date: absent,
 * available, or unavailable with the condition it lacks, while a restoration runs.
 */
export function RetentionCell({ backup }: { readonly backup: Backup }) {
  const t = useTranslations("admin.backups");
  const said = useTranslations("commands");
  const locale = useLocale();
  const commands = useContext(ListCommands);
  const list = useListReport();
  const date = useLocalTimestamp(backup.taken_at);
  const own = useHeldCommand();
  const held = list?.held ?? own;
  // Busy from the press to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  const retained = backup.is_retained;
  const offer = offerOf(backup, retained ? "release" : "retain");
  const icon = retained ? <ArchiveRestore aria-hidden="true" /> : <Archive aria-hidden="true" />;
  const name = t(retained ? "releaseNamed" : "retainNamed", { date });
  const help = said(retained ? "releaseBackup.help" : "retainBackup.help");
  const retain = () => {
    if (busy) {
      return;
    }
    const generation = list?.generation ?? 0;
    setBusy(true);
    void held(retainBackup(backup.backup_id, !retained)).then((answer) => {
      setBusy(false);
      const outcome =
        answer.kind === "done" && answer.data.backup_id !== backup.backup_id
          ? ANOTHER_OBJECT
          : answer;
      if (outcome.kind === "done") {
        commands?.answer(outcome.data);
        commands?.say(
          t(outcome.data.is_retained ? "retainedSaid" : "releasedSaid", {
            date: formatTimestamp(backup.taken_at, locale),
          }),
          { object: formatTimestamp(backup.taken_at, locale) },
        );
      } else {
        list?.report({ outcome, generation, names: {}, target: `retain ${backup.backup_id}` });
      }
    });
  };
  return (
    <span className="inline-flex items-center gap-1.5">
      {retained ? (
        <span className="inline-flex items-center gap-1.5">
          <Archive aria-hidden="true" className="size-4" />
          {t("retained")}
        </span>
      ) : null}
      {offer === undefined ? null : offer.is_available ? (
        <CellCommand label={name} help={help} aria-busy={busy} onClick={retain}>
          {icon}
          {t(retained ? "release" : "retain")}
        </CellCommand>
      ) : (
        <UnavailableCommand name={name} help={help} offer={offer}>
          {icon}
          {t(retained ? "release" : "retain")}
        </UnavailableCommand>
      )}
    </span>
  );
}

/**
 * The download of a backup, as it lists it: a link to the route that hands it on as a stream,
 * leaving from the screen as it shows, without a refusal it came back with — Enter on its cell
 * follows it —; unavailable, with the condition it lacks, until the backup is verified.
 */
export function DownloadCell({ backup }: { readonly backup: Backup }) {
  const t = useTranslations("admin.backups");
  const said = useTranslations("commands");
  const pathname = usePathname();
  const search = useSearchParams().toString();
  const date = useLocalTimestamp(backup.taken_at);
  const offer = offerOf(backup, "download");
  if (offer === undefined) {
    return null;
  }
  const name = t("downloadNamed", { date });
  if (!offer.is_available) {
    return (
      <UnavailableCommand name={name} help={said("downloadBackup.help")} offer={offer}>
        <Download aria-hidden="true" />
        {t("download")}
      </UnavailableCommand>
    );
  }
  const from = withoutDownloadRefusal({ pathname, search: search === "" ? "" : `?${search}` });
  return (
    <a
      href={downloadHref(backup.backup_id, from)}
      tabIndex={-1}
      aria-label={name}
      className={cn(buttonVariants({ variant: "outline", size: "sm" }), "h-5 px-1.5 text-xs")}
    >
      <Download aria-hidden="true" />
      {t("download")}
    </a>
  );
}

/**
 * The command that opens the restoration of the platform from a backup, named after its date, as
 * the backup lists it: unavailable, with the conditions it lacks, until it is verified and while a
 * backup or a restoration runs.
 */
export function RestoreCell({ backup }: { readonly backup: Backup }) {
  const t = useTranslations("admin.backups");
  const said = useTranslations("commands");
  const commands = useContext(ListCommands);
  const date = useLocalTimestamp(backup.taken_at);
  const offer = offerOf(backup, "restore");
  if (offer === undefined) {
    return null;
  }
  const name = t("restoreNamed", { date });
  if (!offer.is_available) {
    return (
      <UnavailableCommand name={name} help={said("restoreBackup.help")} offer={offer}>
        <History aria-hidden="true" />
        {t("restore")}
      </UnavailableCommand>
    );
  }
  return (
    <CellCommand
      label={name}
      help={said("restoreBackup.help")}
      aria-haspopup="dialog"
      onClick={(event: MouseEvent<HTMLElement>) => {
        commands?.open({ backup, trigger: event.currentTarget });
      }}
    >
      <History aria-hidden="true" />
      {t("restore")}
    </CellCommand>
  );
}

/** What the confirmation of the restoration from a backup of the list states and sends. */
function listed(backup: Backup): RestoreSubject {
  return {
    source: { backup_id: backup.backup_id },
    takenAt: backup.taken_at,
    identifier: backup.backup_id,
    verification: backup.verification,
  };
}

/**
 * The restoration open, within the list, on the backup as the page shows it now — the one read anew
 * after a date refused (`CONFIRMATION_REQUIRED`), so that the dialog states and sends the date
 * read, never again the one captured at the press; the one of the press when the page no longer
 * holds it. Closed, it gives the focus back to the cell of its command, or to the list when the
 * page read anew no longer holds it (`focusBack`).
 */
export function RestoreOpened() {
  const commands = useContext(ListCommands);
  const list = useListReport();
  const opened = commands?.opened;
  if (commands === undefined || opened === undefined) {
    return null;
  }
  const shown = commands.shown.find((backup) => backup.backup_id === opened.backup.backup_id);
  return (
    <RestoreDialog
      subject={listed(shown ?? opened.backup)}
      onClose={() => {
        commands.open(undefined);
      }}
      onClosed={() => {
        focusBack(opened, list?.refocus);
      }}
    />
  );
}

/**
 * What the refusal of a download is about: the backup by its date, once the browser has written it.
 */
function RefusedDownload({ backup }: { readonly backup: Backup }) {
  const t = useTranslations("admin.backups");
  const date = useLocalTimestamp(backup.taken_at);
  return date === "" ? t("downloadRefused") : t("downloadRefusedNamed", { date });
}

/**
 * The refusal of a download the route sent the browser back with, told above the list until
 * dismissed — kept from the first rendering, whatever the address says next —, the backup named by
 * its date when the page holds it. Rendered by the server, it is in the document before a reader of
 * the screen could hear it: it takes the focus once mounted, as a bound refused does. The address
 * no longer carries it once the page is revealed, so that a reload does not tell it again
 * (`afterReveal`) — dismissed early or not.
 */
export function DownloadRefusal({
  refused,
}: {
  readonly refused: { readonly id: string; readonly refusal: ResultRefusal } | undefined;
}) {
  const t = useTranslations("admin.backups");
  const list = useListReport();
  const backup = useContext(ListCommands)?.shown.find((each) => each.backup_id === refused?.id);
  const [told, setTold] = useState(refused?.refusal);
  const [carried] = useState(refused !== undefined);
  const region = useRef<HTMLDivElement>(null);
  const lead = useId();
  useEffect(() => {
    if (!carried) {
      return undefined;
    }
    region.current?.focus();
    return afterReveal(() => {
      window.history.replaceState(
        window.history.state,
        "",
        withoutDownloadRefusal(window.location),
      );
    });
  }, [carried]);
  if (told === undefined) {
    return null;
  }
  return (
    <div
      ref={region}
      role="group"
      aria-labelledby={lead}
      tabIndex={-1}
      className="space-y-1 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <p id={lead} className="text-sm font-medium text-destructive">
        {backup === undefined ? t("downloadRefused") : <RefusedDownload backup={backup} />}
      </p>
      <OutcomeNotice
        outcome={told}
        onClear={() => {
          setTold(undefined);
        }}
        onDismissed={list?.refocus}
        dismissible
      />
    </div>
  );
}

/** How far a deposit has come: the part being sent, of how many. */
interface Sending {
  readonly part: number;
  readonly count: number;
}

/**
 * A deposit open on the server, kept while the same file stays chosen: what the last answer said,
 * so that a deposit interrupted resumes where it stopped — the parts received are not sent again,
 * and the opening is not made anew (#2258).
 */
interface OpenDeposit {
  readonly file: File;
  readonly id: string;
  readonly count: number;
  readonly size: number;
  readonly received: Set<number>;
}

/** Whether two choices are the same file: what the browser says of it, not the object it made. */
function sameFile(a: File, b: File): boolean {
  return a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
}

/** What an action gives back when the API refuses, or does not answer: no data. */
type Refusal = Exclude<Outcome<unknown>, { readonly kind: "done" }>;

/** Whether the server no longer knows the deposit (404, expired or completed): it is forgotten. */
function unknownDeposit(outcome: Outcome<unknown>): boolean {
  return "problem" in outcome && outcome.problem.status === 404;
}

/** The numbers of the missing parts a refusal of the completion states, `params.missing_parts`. */
function missingParts(outcome: Refusal): number[] {
  const missing: unknown = "problem" in outcome ? outcome.problem.params?.missing_parts : undefined;
  return Array.isArray(missing)
    ? missing.filter((part): part is number => Number.isInteger(part))
    : [];
}

/**
 * Deposit an archive, part after part, as the server cut it: the parts it says received are not
 * sent again. The first refusal stops the deposit, which stays open (`kept`) to be resumed: the
 * parts missing are sent, then the completion asked again — alone when only it failed. A completion
 * the server refuses for the parts it lacks (409) has them sent, once, then asks again.
 */
async function deposit(
  file: File,
  kept: { current: OpenDeposit | undefined },
  held: ReturnType<typeof useHeldCommand>,
  progress: (sending: Sending) => void,
): Promise<Outcome<FileUpload>> {
  let open = kept.current;
  if (open === undefined || !sameFile(open.file, file)) {
    kept.current = undefined;
    const opened = await held(openBackupDeposit(file.name, file.size));
    if (opened.kind !== "done") {
      return opened;
    }
    const { chunked_upload_id: id, part_count: count, part_size_bytes: size } = opened.data;
    open = { file, id, count, size, received: new Set(opened.data.received_parts) };
    kept.current = open;
  }
  const current = open;
  const sendMissing = async (): Promise<Refusal | undefined> => {
    for (let part = 1; part <= current.count; part += 1) {
      if (!current.received.has(part)) {
        progress({ part, count: current.count });
        const form = new FormData();
        form.set("part", file.slice((part - 1) * current.size, part * current.size));
        const sent = await held(sendBackupPart(current.id, part, form));
        if (sent.kind !== "done") {
          if (unknownDeposit(sent)) {
            kept.current = undefined;
          }
          return sent;
        }
        current.received.add(part);
      }
    }
    return undefined;
  };
  const stopped = await sendMissing();
  if (stopped !== undefined) {
    return stopped;
  }
  let completed = await held(completeBackupDeposit(current.id));
  if (completed.kind === "conflict") {
    const lacking = missingParts(completed);
    if (lacking.length > 0) {
      lacking.forEach((part) => current.received.delete(part));
      const again = await sendMissing();
      if (again !== undefined) {
        return again;
      }
      completed = await held(completeBackupDeposit(current.id));
    }
  }
  // Done, or an upload the server no longer knows: the next one opens anew.
  if (completed.kind === "done" || unknownDeposit(completed)) {
    kept.current = undefined;
  }
  return completed;
}

/**
 * What the confirmation of the restoration from a deposit states and sends: the date its manifest
 * says, and the identifier of the deposit to type; its verification to come, by its restoration
 * (EP-14/L42o). None for the file of an import, which dates no backup.
 */
function deposited(upload: FileUpload): RestoreSubject | undefined {
  const takenAt = upload.backup_taken_at;
  return takenAt === null
    ? undefined
    : {
        source: { external_backup_upload_id: upload.upload_id },
        takenAt,
        identifier: upload.upload_id,
        verification: "pending",
      };
}

/**
 * The deposit of a backup copied out of another installation, then the restoration of the platform
 * from it, at the date its manifest says, confirmed as that of a backup of the list
 * (`RestoreDialog`) — the whole platform replaced (WF-ADM-0160). Closed, the confirmation gives the
 * focus back to the command that opened it.
 */
export function BackupDeposit() {
  const t = useTranslations("admin.deposit");
  const locale = useLocale();
  const held = useHeldCommand();
  const field = useId();
  const restore = useRef<HTMLButtonElement>(null);
  const [file, setFile] = useState<File>();
  // The deposit open on the server, while the same file is chosen (#2258).
  const kept = useRef<OpenDeposit>(undefined);
  const [sending, setSending] = useState<Sending>();
  const [upload, setUpload] = useState<FileUpload>();
  const [confirming, setConfirming] = useState(false);
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // Busy from the press to the end of the deposit, and lifted in the very update that tells it —
  // not a transition: a long deposit would hold the answer of every other async action of the page,
  // a dialog's among them, until its end (#1484). The progress alone is told while it runs.
  const [busy, setBusy] = useState(false);
  // A deposit lost once sent: it waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(outcome);
  const waiting = busy || reading;
  const send = () => {
    if (waiting || file === undefined) {
      return;
    }
    setUpload(undefined);
    setOutcome(undefined);
    setBusy(true);
    void deposit(file, kept, held, setSending).then((result) => {
      setBusy(false);
      setSending(undefined);
      if (result.kind === "done") {
        setUpload(result.data);
      } else {
        setOutcome(result);
      }
    });
  };
  const subject = upload === undefined ? undefined : deposited(upload);
  // The deposit done, noted in the history of the messages: the date in the time of the
  // workstation.
  useNoteMessage(
    upload,
    upload === undefined || subject === undefined
      ? undefined
      : {
          tone: "success",
          sentence: t.markup("deposited", {
            name: upload.filename,
            time: () => formatTimestamp(subject.takenAt, locale),
          }),
          object: upload.filename,
        },
  );
  return (
    <SectionCard title={t("title")} icon={ArchiveRestore} description={t("explanation")}>
      <div className="flex min-w-0 flex-col gap-3 text-sm">
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-60 flex-1 space-y-1">
            <Label htmlFor={field}>{t("file")}</Label>
            <Input
              id={field}
              type="file"
              disabled={busy}
              onChange={(event) => {
                setFile(event.target.files?.[0]);
                setUpload(undefined);
              }}
            />
          </div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            {...waitingAttributes(waiting)}
            disabled={file === undefined}
            onClick={send}
          >
            <Upload aria-hidden="true" />
            {t("send")}
          </Button>
        </div>
        {sending === undefined ? null : <p role="status">{t("sending", { ...sending })}</p>}
        <OutcomeNotice
          outcome={outcome}
          reading={reading}
          onClear={() => {
            setOutcome(undefined);
          }}
        />
        {upload === undefined || subject === undefined ? null : (
          <div className="flex flex-wrap items-center gap-2">
            <p role="status">
              {t.rich("deposited", {
                name: upload.filename,
                time: () => <LocalTime value={subject.takenAt} />,
              })}
            </p>
            <Button
              ref={restore}
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setConfirming(true);
              }}
            >
              <History aria-hidden="true" />
              {t("restore")}
            </Button>
          </div>
        )}
        {confirming && subject !== undefined ? (
          <RestoreDialog
            subject={subject}
            onClose={() => {
              setConfirming(false);
            }}
            onClosed={() => {
              restore.current?.focus();
            }}
          />
        ) : null}
      </div>
    </SectionCard>
  );
}
