// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The contractualisation of an amendment (US-0510, WF-REV-0050), from the grid of its differential:
 * the command opens a confirmation in the page, which first reads the report of the merge
 * (`getStructureMergeReport`) and presents it — the tasks, the lines and the links added, modified
 * and removed, in the marks `+`, `-`, `M` of the diff of the grids; the tasks started that the
 * merge will complete; the motives that refuse it, with which the merge is not offered —, then asks
 * the version name the revision produced bears, and confirms with the two counters the report read
 * (`mergeCostStructure`); a merge asked of the last revision marked, the project having none in
 * progress, says it first creates the revision in progress by copy (`creates_current_revision`,
 * #790). The revision marked may bear a description, optional, as at the marking
 * (`StructureMerge.description`). Abandoning sends nothing: the report is a read. A report gone
 * stale (412) offers to read it anew, and the form keeps the name typed. The merge is handed to the
 * worker: the tracker of the shell follows it (WF-IHM-0080), and once it has succeeded the screen
 * says which revision is the reference now. A merge that failed is not run again from the tracker,
 * whose counters may be stale: it is asked again from the differential, which reads its report anew
 * and shows it — it is the report shown that the user confirms (WF-IHM-0110), as for the occurrence
 * of a risk (#1682).
 *
 * An amendment in arrears that lists its update available (US-4240, WF-REV-0110) is merged all the
 * same, the update first: the form runs it before it reads the report of the merge — through the
 * screen of the grid, whose entries made meanwhile wait for it (`useStructureUpdate`,
 * `own-estimate-entry.tsx`), or by itself outside one (`settleStructure`). The update that signals
 * nothing is applied without a question, said, and the report of the merge read on the amendment up
 * to date; one that keeps a value or is refused is not applied: the contractualisation does not go
 * through, the form says why — with the report of the update outside the screen of the grid, which
 * presents that report itself, to confirm —, and the update stays offered by its own command
 * (`rebase-structure-command.tsx`). Done once by opening of the form, and again on a report
 * read anew only while the page still says the amendment in arrears.
 *
 * The report presents the amount of the amendment, in total and by cost type, signed, as the
 * service computed it (`amount`, US-4940). The front computes nothing of the report: the lists are
 * in the order received, the counts are the lengths of what the server rendered.
 */
"use client";

import { useLocale, useMessages, useTranslations } from "next-intl";
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { type AmendmentMerge, mergeAmendment, readMergeReport } from "@/api/actions/revisions";
import type { components } from "@/api/generated/schema";
import type { BackgroundTask, Outcome } from "@/api/problem";
import { ConfirmedCommand } from "@/components/commands/confirmed-command";
import { commandIcon, REVISION_COMMAND_ICONS } from "@/components/commands/icons";
import type { CommandOffer } from "@/components/commands/offer";
import { type ObjectNames, OutcomeNotice } from "@/components/commands/outcome-notice";
import { Differences } from "@/components/exchanges/report-tables";
import { DiffMark } from "@/components/grid/diff-mark";
import { DoneNotice } from "@/components/notices/done-notice";
import { Following } from "@/components/tasks/following";
import { AppLink } from "@/components/ui/app-link";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/i18n/problem";

import { AmendmentAmount } from "./amendment-amount";
import { useStructureUpdate } from "./entry-guard";
import { type Settled, settleStructure, upToDateAlready } from "./own-estimate-settle";
import { OwnEstimatesOutOfDate } from "./own-estimates-out-of-date";
import { ReportBody } from "./rebase-report";

type Report = components["schemas"]["StructureMergeReport"];
type Change = Report["differences"][number]["change"];
type Target = Report["differences"][number]["target"];

/** The amendment a merge is about, and where it is. */
export interface MergedAmendment {
  readonly projectId: string;
  readonly revisionId: string;
  readonly structureId: string;
  readonly label: string;
}

/** The objects a report counts, in the order it presents them. */
const COUNTED: readonly Exclude<Target, "actual_cost_line" | "cost_structure">[] = [
  "task",
  "estimate_line",
  "link",
];

/** The changes a report counts, each with the mark of the diff it bears. */
const COUNTED_CHANGES: readonly {
  readonly change: Change;
  readonly key: "added" | "updated" | "removed";
  readonly mark: "added" | "modified" | "removed";
}[] = [
  { change: "added", key: "added", mark: "added" },
  { change: "updated", key: "updated", mark: "modified" },
  { change: "removed", key: "removed", mark: "removed" },
];

const FIELD = "max-w-sm";

/** Where the update run before the merge is: under way, or how it settled. */
type UpdateFirst = { readonly kind: "updating" } | Settled;

/** Whether the merge goes on after the update run first: applied, or nothing left to update. */
function goesOn(update: UpdateFirst | undefined): boolean {
  return (
    update === undefined ||
    update.kind === "updated" ||
    (update.kind === "failed" && upToDateAlready(update.outcome))
  );
}

/**
 * What the form says of the update run before the merge: its report, when it keeps a value or is
 * refused, only outside the screen of the grid, which presents it itself, to confirm or to correct
 * (`own-estimate-entry.tsx`) — not twice.
 */
function UpdateFirstNotice({
  update,
  amendment,
  names,
  presentedAbove,
  onClear,
}: {
  readonly update: UpdateFirst | undefined;
  readonly amendment: MergedAmendment;
  readonly names: ObjectNames;
  readonly presentedAbove: boolean;
  readonly onClear: () => void;
}) {
  const t = useTranslations("mergeReport");
  const { label, projectId, revisionId, structureId } = amendment;
  if (update === undefined) {
    return null;
  }
  if (update.kind === "updating") {
    return <p role="status">{t("updating", { label })}</p>;
  }
  if (update.kind === "updated") {
    return <p role="status">{t("updatedFirst", { label })}</p>;
  }
  if (update.kind === "presented") {
    const refused = update.report.refusals.length > 0;
    return (
      <div className="space-y-2">
        <p role="alert">{t(refused ? "refusedFirst" : "keepsFirst", { label })}</p>
        {presentedAbove ? null : (
          <ReportBody
            report={update.report}
            nature="amendment"
            where={{ projectId, revisionId, structureId }}
          />
        )}
      </div>
    );
  }
  return upToDateAlready(update.outcome) ? null : (
    <OutcomeNotice outcome={update.outcome} names={names} subject={label} onClear={onClear} />
  );
}
const HEADING = "text-sm font-semibold";

/** The counts of what the merge adds, modifies and removes, by object, in the marks of the diff. */
function Counts({ report }: { readonly report: Report }) {
  const t = useTranslations("mergeReport");
  const targets = useTranslations("mergeReport.targets");
  return (
    <ul aria-label={t("counts")} className="space-y-0.5">
      {COUNTED.map((target) => (
        <li key={target} className="flex flex-wrap items-center gap-x-3">
          <span className="font-medium">{targets(target)}</span>
          {COUNTED_CHANGES.map(({ change, key, mark }) => {
            const count = report.differences.filter(
              (one) => one.target === target && one.change === change,
            ).length;
            return (
              <span key={change} className="inline-flex items-center gap-1 tabular-nums">
                <DiffMark difference={mark} />
                <span>{t(key, { count })}</span>
              </span>
            );
          })}
        </li>
      ))}
    </ul>
  );
}

/**
 * The report of the merge as the server read it, and the motives that refuse it. Exported for the
 * tests alone, which render it on a counterfactual variant of an example of the contract: a report
 * that creates the revision in progress, which no example carries any more (#4174).
 */
export function MergeReportBody({ report }: { readonly report: Report }) {
  const t = useTranslations("mergeReport");
  const locale = useLocale();
  const messages = useMessages();
  return (
    <div className="space-y-3">
      {report.creates_current_revision ? <p role="note">{t("createsRevision")}</p> : null}
      <AmendmentAmount amount={report.amount} />
      <Counts report={report} />
      {report.completed_tasks.length === 0 ? null : (
        <div className="space-y-1">
          <h3 className={HEADING}>{t("completed", { count: report.completed_tasks.length })}</h3>
          <ul className="list-inside list-disc">
            {report.completed_tasks.map((task) => (
              <li key={task.lineage_id}>{t("completedTask", { label: task.label })}</li>
            ))}
          </ul>
        </div>
      )}
      {report.refusals.length === 0 ? null : (
        <div role="alert" className="space-y-1 text-destructive">
          <h3 className={HEADING}>{t("refusals", { count: report.refusals.length })}</h3>
          <ul className="list-inside list-disc">
            {report.refusals.map((refusal, index) => (
              <li key={`${refusal.code}-${String(index)}`}>
                {problemMessage(refusal, { locale, messages })}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Differences differences={report.differences} marks />
    </div>
  );
}

/** What the form shows of the report, read when it opens and read anew on demand. */
function ReportPanel({
  amendment,
  attempt,
  report,
  onRead,
  updateFirst,
  update,
  onUpdate,
  presentedAbove,
  name,
  onName,
  description,
  onDescription,
  names,
}: {
  readonly amendment: MergedAmendment;
  readonly attempt: number;
  readonly report: Outcome<Report> | undefined;
  readonly onRead: (report: Outcome<Report> | undefined) => void;
  /** Run the update the merge waits for, none when it waits for none. */
  readonly updateFirst: () => Promise<Settled> | undefined;
  readonly update: UpdateFirst | undefined;
  readonly onUpdate: (update: UpdateFirst | undefined) => void;
  /** Whether the screen of the grid runs the update, and presents its report itself. */
  readonly presentedAbove: boolean;
  readonly name: string;
  readonly onName: (name: string) => void;
  readonly description: string;
  readonly onDescription: (description: string) => void;
  readonly names: ObjectNames;
}) {
  const t = useTranslations("mergeReport");
  const field = useId();
  const { projectId, revisionId, structureId } = amendment;
  // The update of this reading, kept by attempt: the effect may run twice for one, and the update
  // must not be asked twice.
  const runs = useRef<{ readonly attempt: number; readonly running: Promise<Settled> | undefined }>(
    undefined,
  );
  useEffect(() => {
    // Whether this reading is still the form's: read across the awaits, not narrowed.
    const reading = { current: true };
    onRead(undefined);
    const known = runs.current;
    const running = known?.attempt === attempt ? known.running : updateFirst();
    runs.current = { attempt, running };
    onUpdate(running === undefined ? undefined : { kind: "updating" });
    void (async () => {
      if (running !== undefined) {
        const settled = await running;
        if (!reading.current) {
          return;
        }
        onUpdate(settled);
        if (!goesOn(settled)) {
          return;
        }
      }
      const read = await readMergeReport(projectId, revisionId, structureId);
      if (reading.current) {
        onRead(read);
      }
    })();
    return () => {
      reading.current = false;
    };
  }, [projectId, revisionId, structureId, attempt, onRead, updateFirst, onUpdate]);
  const stopped = !goesOn(update);
  return (
    <div className="space-y-3">
      <UpdateFirstNotice
        update={update}
        amendment={amendment}
        names={names}
        presentedAbove={presentedAbove}
        onClear={() => {
          onUpdate(undefined);
        }}
      />
      <section
        aria-label={t("title")}
        aria-busy={report === undefined && !stopped}
        className="space-y-2"
      >
        <h2 className={HEADING}>{t("title")}</h2>
        {report === undefined && !stopped ? <p role="status">{t("reading")}</p> : null}
        {report?.kind === "done" ? <MergeReportBody report={report.data} /> : null}
        {report !== undefined && report.kind !== "done" ? (
          <OutcomeNotice
            outcome={report}
            names={names}
            subject={amendment.label}
            onClear={() => {
              onRead(undefined);
            }}
          />
        ) : null}
      </section>
      <div className="space-y-1">
        <label htmlFor={field} className="block text-sm font-medium">
          {t("versionName")}
        </label>
        <Input
          id={field}
          value={name}
          required
          maxLength={100}
          aria-describedby={`${field}-hint`}
          onChange={(event) => {
            onName(event.target.value);
          }}
          className={FIELD}
        />
        <p id={`${field}-hint`} className="text-xs text-muted-foreground">
          {t("versionNameHint")}
        </p>
      </div>
      <div className="space-y-1">
        <label htmlFor={`${field}-description`} className="block text-sm font-medium">
          {t("description")}
        </label>
        <Textarea
          id={`${field}-description`}
          value={description}
          rows={3}
          onChange={(event) => {
            onDescription(event.target.value);
          }}
          className={FIELD}
        />
      </div>
    </div>
  );
}

/**
 * A merge handed to the worker: its task, the version name it bears, and the command that runs it
 * again.
 */
interface Merged {
  readonly task: BackgroundTask;
  readonly version: string;
}

/** Offer the contractualisation of the amendment a grid reads, as the revision lists it. */
export function MergeAmendmentCommand({
  offer,
  amendment,
  merged,
  updateFirst = false,
  names,
}: {
  readonly offer: CommandOffer | undefined;
  readonly amendment: MergedAmendment;
  /** Whether the amendment is merged already: the command is then no more presented. */
  readonly merged: boolean;
  /** Whether the amendment is in arrears and lists its update: the merge runs it first. */
  readonly updateFirst?: boolean | undefined;
  readonly names: ObjectNames;
}) {
  const t = useTranslations("mergeReport");
  const helps = useTranslations("commands");
  const [report, setReport] = useState<Outcome<Report>>();
  const [update, setUpdate] = useState<UpdateFirst>();
  const [attempt, setAttempt] = useState(0);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [followed, setFollowed] = useState<Merged>();
  const [reference, setReference] = useState<{ readonly version: string }>();
  const revisions = useRef<HTMLAnchorElement>(null);
  // The follow-up does not survive a full reload of the page, and need not: `merged`, read anew
  // by the next render, says the amendment is merged and the command is no more presented.
  // Once the page read again has taken the command away, the button that held the focus is gone:
  // the focus goes to the way on that the reference notice offers, if it fell on the page.
  useEffect(() => {
    if (
      merged &&
      reference !== undefined &&
      (document.activeElement === document.body || document.activeElement === null)
    ) {
      revisions.current?.focus();
    }
  }, [merged, reference]);
  const read = report?.kind === "done" ? report.data : undefined;
  const merge: AmendmentMerge | undefined =
    read === undefined
      ? undefined
      : {
          versionName: name.trim(),
          description: description.trim(),
          mainStructureLockVersion: read.main_structure_lock_version,
          amendmentLockVersion: read.amendment_lock_version,
        };
  const { projectId, revisionId, structureId } = amendment;
  const run = () =>
    merge === undefined
      ? Promise.reject(new Error("the merge is confirmed once its report is read"))
      : mergeAmendment(projectId, revisionId, structureId, merge);
  // Kept as it was confirmed: what the form holds later is another report's.
  const onRead = useCallback((next: Outcome<Report> | undefined) => {
    setReport(next);
  }, []);
  const onUpdate = useCallback((next: UpdateFirst | undefined) => {
    setUpdate(next);
  }, []);
  // Whether the page says the amendment in arrears now, and whether the update was applied since:
  // read when a report is read, kept at the commit, the page read anew resetting it.
  const live = useRef({ late: updateFirst, updated: false });
  useLayoutEffect(() => {
    if (live.current.late !== updateFirst) {
      live.current = { late: updateFirst, updated: false };
    }
  }, [updateFirst]);
  const screenUpdate = useStructureUpdate();
  const runUpdate = useCallback((): Promise<Settled> | undefined => {
    if (!live.current.late || live.current.updated) {
      return undefined;
    }
    const settling = screenUpdate?.() ?? settleStructure(projectId, revisionId, structureId);
    return settling.then((settled) => {
      if (settled.kind === "updated") {
        live.current.updated = true;
      }
      return settled;
    });
  }, [screenUpdate, projectId, revisionId, structureId]);
  if (offer === undefined) {
    return null;
  }
  return (
    <div className="space-y-2">
      <ConfirmedCommand
        offer={offer}
        presented={!merged}
        label={t("label")}
        help={helps("revision.merge_structure.help")}
        icon={commandIcon(REVISION_COMMAND_ICONS.merge_structure)}
        statement={t("statement")}
        submit={t("submit")}
        ready={merge !== undefined && read?.refusals.length === 0 && name.trim() !== ""}
        names={names}
        subject={amendment.label}
        run={run}
        done={() => t("queued", { version: name.trim() })}
        onDone={(task) => {
          setFollowed({ task, version: name.trim() });
        }}
        reread={{
          label: t("reread"),
          run: () => {
            setAttempt(attempt + 1);
          },
        }}
      >
        <ReportPanel
          amendment={amendment}
          attempt={attempt}
          report={report}
          onRead={onRead}
          updateFirst={runUpdate}
          presentedAbove={screenUpdate !== undefined}
          update={update}
          onUpdate={onUpdate}
          name={name}
          onName={setName}
          description={description}
          onDescription={setDescription}
          names={names}
        />
      </ConfirmedCommand>
      {followed === undefined ? null : (
        <Following
          key={followed.task.task_id}
          task={followed.task}
          subject={followed.version}
          onSucceeded={() => {
            setReference({ version: followed.version });
          }}
        />
      )}
      <OwnEstimatesOutOfDate
        taskId={followed?.task.task_id}
        projectId={amendment.projectId}
        revisionId={amendment.revisionId}
      />
      <DoneNotice
        title={reference === undefined ? undefined : t("reference", reference)}
        of={reference}
      >
        <AppLink ref={revisions} href={`/projects/${projectId}/revisions`} className="underline">
          {t("seeRevisions")}
        </AppLink>
      </DoneNotice>
    </div>
  );
}
