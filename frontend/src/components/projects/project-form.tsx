// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The commands that write a project itself (EP-02/L44a), in the dialog of the forms of the
 * reference data (`ReferenceForm`): its creation, on the home, and the modification of its identity
 * and its facts, on its settings (FBS-4.2).
 *
 * The creation is offered to a session that holds the permission of its own (`project_create`,
 * WF-ADM-0100), which the page reads in the session and hands over as data; unavailable while the
 * minimum reference data is incomplete (`getReferenceReadiness`, WF-CYC-0120), the server refusing
 * it then — described by the refusal it would meet, the prerequisites named by the notice of the
 * home above the list. It takes what `ProjectCreate` takes — the label, required (WF-PRJ-0080), the
 * code, which may wait for the order (WF-PRJ-0010), the name of the client, optional (WF-PRJ-0080),
 * and the description —, and leads to the project the server created, its creator its project
 * manager (WF-PRJ-0060) — as long as the home is still shown: a creation answered once the user has
 * gone elsewhere does not take the place of the navigation they chose.
 *
 * The modification follows the command the project lists (`update`, `available_commands`): absent,
 * available, or unavailable with the conditions it lacks — a terminal project (WF-CYC-0100). It
 * takes what `ProjectUpdate` takes: the label, the code — erased only before the state in progress,
 * corrected but not cleared from then on (US-4110) —, the client — entered and erased as long as
 * the project is not terminal, which the command lists; no other screen shows it (EP-16/US-0610) —,
 * the description, the date the order was received — which no transition requires (WF-PRJ-0080) —,
 * the inflation rate and the probability of winning, both entered as percentages and sent as the
 * ratios of the contract. The probability follows a command of its own (`update_win_probability`,
 * EP-14/L42i), frozen from the state in progress (WF-PRJ-0090): listed unavailable, the field is
 * shown fixed, the conditions it lacks said under it, and the value is not sent. The answer takes
 * the place of what the screen shows as long as it is newer than the project the page read
 * (`lock_version`), and the page is read anew, the service having kept what the screen shows. The
 * form writes from the version it opened on, as the lists of the reference data do
 * (`CommandedList`, `opened`): a reading that comes while it is open does not lend its
 * `lock_version` to a draft entered on another, which the optimistic lock refuses; and the command
 * waits while a write of a dialog closed is under way, for the form to open on the version its
 * answer brings (#661, #673).
 *
 * The creation also takes the activity of the project, optional, chosen among the active
 * activities (WF-PRJ-0100, WF-REF-0200); one refused (422, `UNKNOWN_ACTIVITY`) is said at its
 * field. The settings read it (`SettingsFacts`) and, to a session that holds
 * `project_settings.write`, change it or withdraw it in the form of the modification (US-4180):
 * sent when it differs from the project's — a deactivated activity the project carries is kept in
 * the choice, and none withdraws it (`null`) —, never to a session without the permission, to
 * which the field is not offered; the change rechiffres nothing, the revision in progress being
 * offered the rates of the new activity as a rate update (WF-PRJ-0100, WF-REV-0060).
 *
 * A refusal by field is said at its field — a code another project bears (409), named by the label
 * the refusal gives it, the screen not showing the other projects; a rate out of its bounds (422),
 * the bound said in percentages as the field enters it —, any other under the form — the
 * probability frozen meanwhile, the inflation rate changed while a background task targets the
 * project or the code cleared of a project that passed in progress meanwhile (409, the condition
 * it lacks named), the version stale (412) with
 * the offer to read the page anew; the code of a project in progress, replaced but not cleared
 * (US-4110), refused at its field before asking; a refusal answered once the dialog is gone is
 * told above the facts (`Reactivations`).
 */
"use client";

import { FolderOpen, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState } from "react";

import { createProject, updateProject } from "@/api/actions/projects";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { Command, useUnmet } from "@/components/commands/command";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { commandIcon, PROJECT_COMMAND_ICONS } from "@/components/commands/icons";
import { type CommandOffer, findOffer, UNAVAILABLE } from "@/components/commands/offer";
import { WritingNote } from "@/components/commands/writing-note";
import type { Project } from "@/components/context/reading";
import { noteMessage } from "@/components/notices/message-history";
import { useSaid } from "@/components/notices/said";
import { ANOTHER_OBJECT } from "@/components/reference/commands";
import { inPercent } from "@/components/reference/in-percent";
import { Reactivations } from "@/components/reference/reactivation";
import {
  type Draft,
  type FormField,
  ReferenceForm,
  required,
} from "@/components/reference/reference-form";
import { type PrincipalVariant, SectionCard } from "@/components/shell/section-card";
import { Button } from "@/components/ui/button";
import { editablePercent, percentRatio } from "@/i18n/format";

import { SettingsFacts } from "./project-facts";

/** What the choice of the activity of a project takes of an activity (WF-REF-0200). */
export type ActivityChoice = Pick<
  components["schemas"]["Activity"],
  "activity_id" | "code" | "label"
>;

/** The longest label, code and client of a project the contract takes. */
const LABEL_LENGTH = 300;
const CODE_LENGTH = 50;
const CLIENT_LENGTH = 300;

/**
 * The rates of a project, entered as percentages, which the server bounds as ratios (EP-14/L42i).
 */
const RATES: ReadonlySet<string> = new Set(["/inflation_rate", "/win_probability"]);

/** The states before In progress, where the code of a project may still wait or be cleared. */
const BEFORE_IN_PROGRESS: ReadonlySet<string> = new Set(["created", "pricing"]);

/** An optional text as the contract writes it: none when left empty. */
function orNull(value: string | undefined): string | null {
  return value === undefined || value === "" ? null : value;
}

/** What a project is created from, and the facts of its identity it shares with a modification. */
function useIdentityFields(codeKept = false): FormField[] {
  const t = useTranslations("projectForm");
  return [
    required("label", t("label"), LABEL_LENGTH),
    // From the state in progress the code is corrected but no longer cleared (WF-PRJ-0010,
    // US-4110): left empty, it is said at the field and `code: null` is not sent.
    {
      name: "code",
      label: t("code"),
      control: "text",
      maxLength: CODE_LENGTH,
      ...(codeKept ? { required: true } : {}),
    },
    { name: "client", label: t("client"), control: "text", maxLength: CLIENT_LENGTH },
    { name: "description", label: t("description"), control: "text" },
  ];
}

/**
 * The field of the activity of a project, optional (WF-PRJ-0100): a choice among the active
 * activities the reference data holds, each by its code and its label. None while it holds none
 * (WF-REF-0200): an installation that declares no activity sees no field.
 */
function useActivityFields(activities: readonly ActivityChoice[], note?: string): FormField[] {
  const t = useTranslations("projectForm");
  if (activities.length === 0) {
    return [];
  }
  return [
    {
      name: "activity_id",
      label: t("activity"),
      control: "choice",
      none: t("noActivity"),
      choices: activities.map(({ activity_id: id, code, label }) => [
        id,
        t("activityChoice", { code, label }),
      ]),
      ...(note === undefined ? {} : { note }),
    },
  ];
}

/**
 * What the modification of a project chooses its activity among: the active activities, and the one
 * the project carries even deactivated, which it keeps (WF-REF-0200). None for a session that may
 * not modify the settings of the project (`project_settings.write`), and none while the
 * installation declares no activity and the project carries none.
 */
function activityChoices(
  project: Project,
  activities: readonly ActivityChoice[],
  mayChange: boolean,
): readonly ActivityChoice[] {
  if (!mayChange) {
    return [];
  }
  const carried = project.activity;
  if (
    carried === undefined ||
    activities.some(({ activity_id: id }) => id === carried.activity_id)
  ) {
    return activities;
  }
  return [carried, ...activities];
}

/**
 * The command that creates a project, and its form, on the home; unavailable, and saying why, while
 * the minimum reference data is incomplete. The principal command of the card of the list, drawn at
 * the variant the card gives it (`SectionCard`, US-2130).
 */
export function CreateProject({
  ready,
  configures,
  activities,
  variant,
}: {
  readonly ready: boolean;
  /**
   * The active activities the activity of the project is chosen among (`listActivities`); none,
   * and the form has no field for it (WF-REF-0200).
   */
  readonly activities: readonly ActivityChoice[];
  /**
   * Whether the session reads the settings of a project (`project_settings.read`), where a
   * creation leads (US-3760). False for a session that creates projects and reads one of the
   * other functions of a project, a role that only plans for one: the creation then leads to the
   * screen of the project, which leads on to the first function it reads (US-3520).
   */
  readonly configures: boolean;
  readonly variant: PrincipalVariant;
}) {
  const t = useTranslations("projectForm");
  const form = useTranslations("reference.form");
  const errors = useTranslations("errors");
  const router = useRouter();
  const identity = [...useIdentityFields(), ...useActivityFields(activities)];
  const why = useId();
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  // Whether the home is still shown, which a creation answered leads from.
  const shown = useRef(true);
  useEffect(() => {
    shown.current = true;
    return () => {
      shown.current = false;
    };
  }, []);
  return (
    <Reactivations reads={[]}>
      <Button
        ref={trigger}
        aria-haspopup="dialog"
        type="button"
        variant={variant}
        size="sm"
        aria-disabled={ready ? undefined : true}
        aria-describedby={ready ? undefined : why}
        className={UNAVAILABLE}
        onClick={() => {
          setOpen(ready);
        }}
      >
        <Plus aria-hidden="true" />
        {t("create")}
      </Button>
      {ready ? null : (
        <p id={why} className="max-w-64 text-xs text-muted-foreground">
          {errors("REFERENCE_INCOMPLETE")}
        </p>
      )}
      {open ? (
        <ReferenceForm<Project>
          kind="project"
          title={t("create")}
          hint={t("createHint")}
          creating
          fields={identity}
          initial={{}}
          ask={({ label = "", code, client, description, activity_id: activity }) =>
            createProject({
              label,
              code: orNull(code),
              client: orNull(client),
              description: orNull(description),
              // Absent, never null, for a project without activity.
              ...(activity === undefined || activity === "" ? {} : { activity_id: activity }),
            })
          }
          target={undefined}
          answering={(answer) => answer}
          onDone={(project) => {
            // Noted with the screen the creation leads to, where a link of the history leads: the
            // settings of the project for a session that reads them, its screen otherwise
            // (US-3760).
            const screenOf = `/projects/${project.project_id}`;
            const href = configures ? `${screenOf}/settings` : screenOf;
            noteMessage(project, {
              tone: "success",
              sentence: form("created", { name: project.label, kind: "project" }),
              object: project.label,
              screen: { href, project: project.label },
            });
            if (!shown.current) {
              return;
            }
            setOpen(false);
            router.push(href);
          }}
          onClose={() => {
            setOpen(false);
          }}
          onClosed={() => trigger.current?.focus()}
        />
      ) : null}
    </Reactivations>
  );
}

/**
 * The field of the probability of winning, as the project lists its command
 * (`update_win_probability`): a number, available; shown fixed otherwise, the conditions it lacks
 * said under it.
 */
function useWinProbabilityField(): (offer: CommandOffer | undefined) => FormField {
  const t = useTranslations("projectForm");
  const unmet = useUnmet();
  return (offer) => {
    const shared = { name: "win_probability", label: t("winProbability") };
    if (offer?.is_available === true) {
      return { ...shared, control: "number", required: true };
    }
    const lacking = offer !== undefined && offer.missing_conditions.length > 0;
    return { ...shared, control: "fixed", note: lacking ? unmet(offer) : undefined };
  };
}

/** What the modification of a project starts from: the project as the screen shows it. */
function draftOf(project: Project, locale: ReturnType<typeof useLocale>): Draft {
  return {
    label: project.label,
    code: project.code ?? "",
    client: project.client ?? "",
    description: project.description ?? "",
    order_received_on: project.order_received_on ?? "",
    activity_id: project.activity?.activity_id ?? "",
    inflation_rate:
      project.inflation_rate === undefined ? "" : editablePercent(project.inflation_rate, locale),
    win_probability:
      project.win_probability === undefined ? "" : editablePercent(project.win_probability, locale),
  };
}

/**
 * The form that modifies the identity and the facts of a project, from the version it opened on.
 */
function UpdateForm({
  project,
  activities,
  onDone,
  onWriting,
  onClose,
  onClosed,
}: {
  readonly project: Project;
  /** What the activity is chosen among; none, and the form has no field for it. */
  readonly activities: readonly ActivityChoice[];
  readonly onDone: (answer: Project) => void;
  readonly onWriting: (writing: boolean) => void;
  readonly onClose: () => void;
  readonly onClosed: () => void;
}) {
  const t = useTranslations("projectForm");
  const locale = useLocale();
  const identity = useIdentityFields(!BEFORE_IN_PROGRESS.has(project.state));
  const activity = useActivityFields(
    activities,
    t(project.current_revision_id === null ? "activityNoteWithoutRevision" : "activityNote"),
  );
  const probability = useWinProbabilityField();
  const offer = findOffer(project.available_commands, "update_win_probability");
  const open = offer?.is_available === true;
  const fields: FormField[] = [
    ...identity,
    ...activity,
    { name: "order_received_on", label: t("orderReceivedOn"), control: "date" },
    { name: "inflation_rate", label: t("inflationRate"), control: "number", required: true },
    probability(offer),
  ];
  const ask = ({
    label = "",
    code,
    client,
    description,
    order_received_on: received,
    activity_id: chosen,
    inflation_rate: inflation = "0",
    win_probability: winProbability = "0",
  }: Draft): Promise<Outcome<Project>> =>
    updateProject(project.project_id, {
      label,
      code: orNull(code),
      client: orNull(client),
      description: orNull(description),
      order_received_on: orNull(received),
      // Only a change is sent, and only when the field is offered: none withdraws the activity.
      ...(activities.length === 0 || (chosen ?? "") === (project.activity?.activity_id ?? "")
        ? {}
        : { activity_id: orNull(chosen) }),
      inflation_rate: percentRatio(inflation),
      // Frozen as its command says: not sent, the server would refuse it.
      ...(open ? { win_probability: percentRatio(winProbability) } : {}),
      lock_version: project.lock_version,
    });
  return (
    <ReferenceForm<Project>
      kind="project"
      title={t("modifyTitle", { name: project.label })}
      subject={project.label}
      hint={t("modifyHint")}
      creating={false}
      fields={fields}
      initial={draftOf(project, locale)}
      ask={ask}
      target={`update project ${project.project_id}`}
      answering={(answer) =>
        answer.kind === "done" && answer.data.project_id !== project.project_id
          ? ANOTHER_OBJECT
          : inPercent(answer, RATES)
      }
      onDone={onDone}
      onWriting={onWriting}
      onClose={onClose}
      onClosed={onClosed}
    />
  );
}

/** The version a form opened on, which it writes from, and the how-many-th opening it is. */
interface Editing {
  readonly project: Project;
  readonly opening: number;
}

/**
 * The identity and the facts of a project on its settings, the command that modifies them as the
 * project lists it, and its form; the answer of the server shown while it is newer than the project
 * read. The command waits, inactive and saying why, for the answer of a write under way, which
 * brings the version (#661); an answer closes only the opening of the form it was sent from (#660),
 * a guard the waiting command leaves without use.
 */
export function ProjectIdentity({
  project,
  activities,
  changesActivity,
}: {
  readonly project: Project;
  /** The active activities of the reference data: the settings say the project's while any. */
  readonly activities: readonly ActivityChoice[];
  /** Whether the session holds `project_settings.write`: only then is the activity entered. */
  readonly changesActivity: boolean;
}) {
  const t = useTranslations("projectForm");
  const command = useTranslations("enums.ProjectCommand");
  const helps = useTranslations("commands");
  const [answered, setAnswered] = useState<Project>();
  // The version the form opened on, which it writes from, and its opening: none while it is closed.
  const [editing, setEditing] = useState<Editing>();
  // How many times the form was opened: what tells an opening from the next.
  const openings = useRef(0);
  // Whether a write is under way: the command waits for its answer, which brings the version.
  const [writing, setWriting] = useState(false);
  // What the last modification did, noted in the history of the messages as it is said.
  const [said, say] = useSaid();
  const trigger = useRef<HTMLButtonElement>(null);
  const why = useId();
  // An answer is for this project alone — the page keys the section by it, and an answer for
  // another is a failure of the service (`ANOTHER_OBJECT`) —, shown while newer than the reading.
  const shown =
    answered !== undefined && answered.lock_version > project.lock_version ? answered : project;
  const offer = findOffer(shown.available_commands, "update");
  const icon = commandIcon(PROJECT_COMMAND_ICONS.update);
  return (
    <Reactivations reads={[]}>
      <SectionCard
        title={t("card")}
        icon={FolderOpen}
        principal={
          offer === undefined
            ? undefined
            : {
                does: "modify",
                command: (variant) => (
                  <div className="flex flex-wrap items-start gap-2">
                    {offer.is_available ? (
                      <CommandTooltip
                        label={command("update")}
                        help={helps("project.update.help")}
                        describedBy={writing ? why : undefined}
                      >
                        <Button
                          ref={trigger}
                          aria-haspopup="dialog"
                          type="button"
                          variant={variant}
                          size="sm"
                          aria-disabled={writing ? true : undefined}
                          aria-busy={writing}
                          className={UNAVAILABLE}
                          onClick={() => {
                            if (writing) {
                              return;
                            }
                            openings.current += 1;
                            setEditing({ project: shown, opening: openings.current });
                          }}
                        >
                          {icon}
                          {command("update")}
                        </Button>
                      </CommandTooltip>
                    ) : (
                      <Command
                        offer={offer}
                        label={command("update")}
                        help={helps("project.update.help")}
                        icon={icon}
                        variant={variant}
                      />
                    )}
                    <WritingNote id={why} writing={writing} />
                  </div>
                ),
              }
        }
      >
        <div className="flex min-w-0 flex-col gap-3">
          <p
            role="status"
            aria-live="polite"
            className="text-sm text-muted-foreground empty:sr-only"
          >
            {said === undefined ? null : <span key={said.count}>{said.text}</span>}
          </p>
          <SettingsFacts project={shown} hasActivities={activities.length > 0} />
        </div>
      </SectionCard>
      {editing === undefined ? null : (
        <UpdateForm
          key={editing.opening}
          project={editing.project}
          activities={activityChoices(editing.project, activities, changesActivity)}
          onDone={(answer) => {
            setAnswered((before) =>
              before === undefined || before.lock_version < answer.lock_version ? answer : before,
            );
            say(t("saved"), { object: answer.label });
            // Closed if it is still the opening the answer was sent from, never a later one: a
            // guard of the waiting command (`onWriting`), which serves in no normal use — no other
            // opening can come before the answer.
            const { opening } = editing;
            setEditing((current) => (current?.opening === opening ? undefined : current));
          }}
          onWriting={setWriting}
          onClose={() => {
            setEditing(undefined);
          }}
          onClosed={() => trigger.current?.focus()}
        />
      )}
    </Reactivations>
  );
}
