// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings every project inherits from the installation, and their forms (EP-14/L43e), in the
 * dialog of the forms of the reference data (`ReferenceForm`), offered to a session that holds the
 * permission of modification of the screen's function (WF-ADM-0100) — the page hands over only what
 * that session may write: the risk matrix, its six bounds and its sixteen zones (FBS-3.3,
 * WF-REF-0160), under `risk_settings.write`; the thresholds of the indices and the delay between
 * two reviews (FBS-3.4, WF-REF-0170, WF-REF-0180), under `indicator_settings.write`; the name of
 * the company, which the exported files bear (WF-EXP-0020), in the card of the installation
 * (FBS-1.6), under `installation.write` (WF-ADM-0100-A). Each form sends the part of its screen
 * alone with the version read (`updateReferenceSettings`), never a field of the other screen;
 * neither the currency, which is not modified (WF-REF-0140), nor the default language of the
 * installation, nor its time zone, which the bootstrap fixes, is offered.
 *
 * The form checks before asking that the bounds of each axis rise strictly and that the alert
 * threshold of each index stays below its watch threshold (judged only between two thresholds
 * within ]0, 1[, the range itself being the server's), each broken rule said at the field the
 * server would point at — the bound of the rank that breaks the order, the alert —; the server
 * judges the rest, a refusal by field said at its field, any other under the form, the version
 * stale (412) with the offer to read the page anew. The answer takes the place of the settings read
 * while it is newer than them (`lock_version`), and the page is read anew: a success is what the
 * service kept. A form writes from the version it opened on: a reading that comes while it is open
 * does not lend its version to a draft entered on another; and the command that opens it waits
 * while a write of a dialog closed is under way, for the form to open on the version its answer
 * brings (#661).
 */
"use client";

import { Building2, Pencil, Timer, type LucideIcon } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type ComponentType, type ReactNode, useId, useRef, useState } from "react";

import { setDurationUnits, updateReferenceSettings } from "@/api/actions/reference";
import type { components } from "@/api/generated/schema";
import { UNAVAILABLE } from "@/components/commands/offer";
import { WritingNote } from "@/components/commands/writing-note";
import { SectionCard } from "@/components/shell/section-card";
import { useSaid } from "@/components/notices/said";
import { Button } from "@/components/ui/button";
import { compareDecimals, editableDecimal, editablePercent, percentRatio } from "@/i18n/format";

import { Reactivations } from "./reactivation";
import { InstallationFacts } from "./installation-facts";
import { SettingsHeader, type SettingsScreen } from "./settings-header";
import { type Draft, type FormField, ReferenceForm, required } from "./reference-form";
import {
  DurationUnitFigures,
  IndexThresholdTable,
  LEVELS,
  ReviewDelay,
  RiskBoundsTable,
  RiskZonesTable,
  zoneRank,
} from "./setting-tables";

type ReferenceSettings = components["schemas"]["ReferenceSettings"];
type Installation = components["schemas"]["Installation"];
type DurationUnits = components["schemas"]["DurationUnits"];
type AlertZone = components["schemas"]["AlertZone"];
type FieldProblem = components["schemas"]["FieldProblem"];

/**
 * Every zone of the contract, which a cell of the matrix may take, from the lowest: one added there
 * fails the type check until it is here.
 */
const EVERY_ZONE: Readonly<Record<AlertZone, true>> = { nominal: true, watch: true, alert: true };

/** The zones a choice offers, in the order of their table. */
const ZONES = Object.keys(EVERY_ZONE) as readonly AlertZone[];

/** The ranks of the three bounds of an axis, from the lowest, and the word that names each. */
const BOUNDS = [
  [0, "first"],
  [1, "second"],
  [2, "third"],
] as const;

/** The two axes of the matrix, by the name of their bounds in the contract. */
type Axis = "probability_bounds" | "severity_bounds";

/** The field of a bound of an axis, by the pointer of the contract it writes. */
function boundField(axis: Axis, rank: number): string {
  return `risk_matrix/${axis}/${String(rank)}`;
}

/** The field of the zone of a cell, by its rank in the order of the contract. */
function zoneField(rank: number): string {
  return `risk_matrix/zones/${String(rank)}`;
}

/** The two indices, by the names of their thresholds in the contract. */
const INDICES = [
  ["cost", "cost_watch", "cost_alert"],
  ["schedule", "schedule_watch", "schedule_alert"],
] as const;

/** The field of the delay between two reviews. */
const WEEKS = "max_weeks_between_reviews";

/** A refusal at a field, as the server would point at it. */
function refusal(name: string, code: FieldProblem["code"]): readonly [string, FieldProblem] {
  return [name, { pointer: `/${name}`, code }];
}

/** Whether a value is strictly above another; unjudged — undefined — when either is refused. */
function above(value: string | undefined, other: string | undefined): boolean | undefined {
  return value === undefined || other === undefined ? undefined : compareDecimals(value, other) > 0;
}

/**
 * The bounds of the matrix that break their order, as the server would refuse them (WF-REF-0160):
 * on each axis, every bound not strictly above the one before it, at its own rank — a bound
 * refused, or the one before it, left unjudged.
 */
function unorderedBounds(values: Draft): ReadonlyMap<string, FieldProblem> {
  const axes: readonly Axis[] = ["probability_bounds", "severity_bounds"];
  return new Map(
    axes.flatMap((axis) =>
      BOUNDS.slice(1)
        .filter(
          ([rank]) =>
            above(values[boundField(axis, rank)], values[boundField(axis, rank - 1)]) === false,
        )
        .map(([rank]) => refusal(boundField(axis, rank), "BOUNDS_NOT_ORDERED")),
    ),
  );
}

/** Whether a threshold lies strictly between 0 and 1, the range the server takes (WF-REF-0170). */
function withinRange(value: string | undefined): boolean {
  return value !== undefined && compareDecimals(value, "0") > 0 && compareDecimals(value, "1") < 0;
}

/**
 * The thresholds as the server would refuse them: each alert threshold not strictly below the watch
 * threshold of its index (WF-REF-0170) — judged only between two thresholds within ]0, 1[, as the
 * server does: a threshold out of that range is refused for its range, said by the server at its
 * field, and its order is left unjudged, as is a threshold refused.
 */
function brokenThresholds(values: Draft): ReadonlyMap<string, FieldProblem> {
  const field = (name: string) => `index_thresholds/${name}`;
  const alerts = INDICES.filter(
    ([, watch, alert]) =>
      withinRange(values[field(watch)]) &&
      withinRange(values[field(alert)]) &&
      above(values[field(watch)], values[field(alert)]) === false,
  ).map(([, , alert]) => refusal(field(alert), "THRESHOLD_NOT_BELOW_WATCH"));
  return new Map(alerts);
}

/** Settings written by version: what the answer of the server is judged newer by. */
interface Versioned {
  readonly lock_version: number;
}

/** What a form of the settings is opened with, and what it hands back. */
interface SettingsFormProps<Settings extends Versioned = ReferenceSettings> {
  /** The settings the form opened on, whose version it writes from. */
  readonly settings: Settings;
  readonly onDone: (answer: Settings) => void;
  readonly onWriting: (writing: boolean) => void;
  readonly onClose: () => void;
  readonly onClosed: () => void;
}

/** Whether the settings carry the risk matrix: the form has a field only then. */
function hasRiskFields(
  settings: ReferenceSettings,
): settings is ReferenceSettings & { risk_matrix: NonNullable<ReferenceSettings["risk_matrix"]> } {
  return settings.risk_matrix !== undefined;
}

/** Whether the settings carry the thresholds of the indices: the form has a field only then. */
function hasIndicatorFields(settings: ReferenceSettings): settings is ReferenceSettings & {
  index_thresholds: NonNullable<ReferenceSettings["index_thresholds"]>;
} {
  return settings.index_thresholds !== undefined;
}

/** The form of the risk matrix: its six bounds, entered as percentages, and its sixteen zones. */
function RiskForm({ settings, ...handlers }: SettingsFormProps) {
  const t = useTranslations("reference");
  const zone = useTranslations("enums.AlertZone");
  const locale = useLocale();
  const bounds = (axis: Axis, group: string): FormField[] =>
    BOUNDS.map(([rank, word]) => ({
      name: boundField(axis, rank),
      label: t(`riskMatrix.${word}`),
      control: "number",
      required: true,
      group,
    }));
  // The highest probability first, as the table of the zones reads.
  const zones = [...LEVELS].reverse().flatMap((probability) =>
    LEVELS.map((severity): FormField => ({
      name: zoneField(zoneRank(probability, severity)),
      label: t("riskZones.severity", { level: severity }),
      control: "choice",
      required: true,
      choices: ZONES.map((value) => [value, zone(value)]),
      group: t("riskZones.probability", { level: probability }),
    })),
  );
  if (!hasRiskFields(settings)) return null;
  const matrix = settings.risk_matrix;
  const initial: Draft = Object.fromEntries([
    ...matrix.probability_bounds.map(
      (bound, rank) =>
        [boundField("probability_bounds", rank), editablePercent(bound, locale)] as const,
    ),
    ...matrix.severity_bounds.map(
      (bound, rank) =>
        [boundField("severity_bounds", rank), editablePercent(bound, locale)] as const,
    ),
    ...matrix.zones.map((value, rank) => [zoneField(rank), value] as const),
  ]);
  const ask = (values: Draft) => {
    const ratios = (axis: Axis) =>
      BOUNDS.map(([rank]) => percentRatio(values[boundField(axis, rank)] ?? "0"));
    return updateReferenceSettings({
      risk_matrix: {
        probability_bounds: ratios("probability_bounds"),
        severity_bounds: ratios("severity_bounds"),
        // A choice is one of the zones offered; a zone that is none keeps the one read.
        zones: matrix.zones.map(
          (read, rank) => ZONES.find((value) => value === values[zoneField(rank)]) ?? read,
        ),
      },
      lock_version: settings.lock_version,
    });
  };
  return (
    <ReferenceForm<ReferenceSettings>
      kind="settings"
      title={t("riskForm.modify")}
      hint={t("riskForm.hint")}
      creating={false}
      fields={[
        ...bounds("probability_bounds", t("riskForm.probability")),
        ...bounds("severity_bounds", t("riskForm.severity")),
        ...zones,
      ]}
      initial={initial}
      rules={unorderedBounds}
      ask={ask}
      target="update risk_matrix"
      answering={(answer) => answer}
      {...handlers}
    />
  );
}

/** The form of the thresholds of the two indices and of the delay between two reviews. */
function IndicatorForm({ settings, ...handlers }: SettingsFormProps) {
  const t = useTranslations("reference");
  const locale = useLocale();
  const fields: FormField[] = [
    ...INDICES.flatMap(([index, watch, alert]) =>
      (
        [
          [watch, "watch"],
          [alert, "alert"],
        ] as const
      ).map(([name, word]): FormField => ({
        name: `index_thresholds/${name}`,
        label: t(`indices.${word}`),
        control: "number",
        required: true,
        group: t(`indices.${index}`),
      })),
    ),
    // A whole number of weeks, which the contract counts (WF-REF-0180).
    {
      name: WEEKS,
      label: t("indicatorForm.weeks"),
      control: "whole",
      required: true,
      invalid: t("indicatorForm.weeksInvalid"),
    },
  ];
  if (!hasIndicatorFields(settings)) return null;
  const thresholds = settings.index_thresholds;
  const initial: Draft = {
    ...Object.fromEntries(
      INDICES.flatMap(([, ...names]) =>
        names.map((name) => [
          `index_thresholds/${name}`,
          editableDecimal(thresholds[name], locale),
        ]),
      ),
    ),
    [WEEKS]: settings.max_weeks_between_reviews?.toString() ?? "",
  };
  const ask = (values: Draft) => {
    const threshold = (name: keyof typeof thresholds) => values[`index_thresholds/${name}`] ?? "";
    return updateReferenceSettings({
      index_thresholds: {
        cost_watch: threshold("cost_watch"),
        cost_alert: threshold("cost_alert"),
        schedule_watch: threshold("schedule_watch"),
        schedule_alert: threshold("schedule_alert"),
      },
      // A whole number of weeks, as the form checked it: a count, not a decimal of the contract.
      max_weeks_between_reviews: Number(values[WEEKS]),
      lock_version: settings.lock_version,
    });
  };
  return (
    <ReferenceForm<ReferenceSettings>
      kind="settings"
      title={t("indicatorForm.modify")}
      hint={t("indicatorForm.hint")}
      creating={false}
      fields={fields}
      initial={initial}
      rules={brokenThresholds}
      ask={ask}
      target="update index_thresholds"
      answering={(answer) => answer}
      {...handlers}
    />
  );
}

/** The field of the name of the company, and the longest name the contract takes. */
const COMPANY = "company_name";
const COMPANY_LENGTH = 200;

/** The form of the name of the company, a single required text. */
function CompanyForm({ settings, ...handlers }: SettingsFormProps) {
  const t = useTranslations("reference.companyForm");
  const ask = (values: Draft) =>
    updateReferenceSettings({
      company_name: values[COMPANY] ?? "",
      lock_version: settings.lock_version,
    });
  return (
    <ReferenceForm<ReferenceSettings>
      kind="settings"
      title={t("modify")}
      hint={t("hint")}
      creating={false}
      fields={[required(COMPANY, t("name"), COMPANY_LENGTH)]}
      initial={{ [COMPANY]: settings.company_name ?? "" }}
      ask={ask}
      target="update company_name"
      answering={(answer) => answer}
      {...handlers}
    />
  );
}

/** The three constants of the units of duration, by the name of each in the contract. */
const UNITS = [
  ["hoursPerDay", "hours_per_day"],
  ["hoursPerWeek", "hours_per_week"],
  ["daysPerMonth", "days_per_month"],
] as const;

/**
 * The form of the three constants of the units of duration, entered as decimals in the language of
 * the reader; the server refuses a constant that is not strictly positive (422), at its field.
 * Under the fields, what the change does to the schedules (WF-PLA-0160, WF-REF-0130).
 */
function DurationUnitsForm({ settings, ...handlers }: SettingsFormProps<DurationUnits>) {
  const t = useTranslations("reference");
  const locale = useLocale();
  const fields = UNITS.map(([word, name]): FormField => ({
    name,
    label: t(`durationUnits.${word}`),
    control: "number",
    required: true,
  }));
  const initial: Draft = Object.fromEntries(
    UNITS.map(([, name]) => [name, editableDecimal(settings[name], locale)]),
  );
  const ask = (values: Draft) =>
    setDurationUnits({
      hours_per_day: values.hours_per_day ?? "",
      hours_per_week: values.hours_per_week ?? "",
      days_per_month: values.days_per_month ?? "",
      lock_version: settings.lock_version,
    });
  return (
    <ReferenceForm<DurationUnits>
      kind="settings"
      title={t("durationUnitsForm.modify")}
      hint={t("durationUnitsForm.hint")}
      creating={false}
      fields={fields}
      initial={initial}
      ask={ask}
      after={() => <p className="text-sm text-muted-foreground">{t("durationUnitsForm.effect")}</p>}
      target="update duration_units"
      answering={(answer) => answer}
      {...handlers}
    />
  );
}

/**
 * The settings of a screen with the command that modifies them and its form: the answer of the
 * server shown while it is newer than the settings read, what the last write did said beside the
 * command, a refusal answered once the dialog is gone told above the settings
 * (`Reactivations`). The command waits, inactive and saying why, while a write is under way (#661).
 */
function SettingsWriter<Settings extends Versioned>({
  settings,
  command,
  saved,
  form: Form,
  place,
  offered = () => true,
  children,
}: {
  readonly settings: Settings;
  readonly command: string;
  readonly saved: string;
  readonly form: ComponentType<SettingsFormProps<Settings>>;
  /**
   * Where the settings stand, one place or the other: in a card, its command at the right of its
   * title, outlined — it modifies (`SectionCard`); or the screen itself, its header, whose command
   * stands at the right of the title of the function, outlined (`SettingsHeader`); none for
   * settings that stand bare, the command above them.
   */
  readonly place?:
    | { readonly kind: "card"; readonly title: string; readonly icon: LucideIcon }
    | { readonly kind: "screen"; readonly screen: SettingsScreen };
  /**
   * Whether the form has a field to draw for the settings shown: when it has none (a document of a
   * role that does not read them), the command is not offered rather than offered and inert.
   */
  readonly offered?: (settings: Settings) => boolean;
  readonly children: (shown: Settings) => ReactNode;
}) {
  const [answered, setAnswered] = useState<Settings>();
  // The version the form opened on, which it writes from, and the how-many-th opening it is: none
  // while it is closed. An answer closes only the opening it was sent from — a guard: the command
  // waiting for the write, no other opening can come before the answer.
  const [editing, setEditing] = useState<{ settings: Settings; opening: number }>();
  const openings = useRef(0);
  // Whether a write is under way: the command waits for its answer, which brings the version.
  const [writing, setWriting] = useState(false);
  // What the last write did, noted in the history of the messages as it is said.
  const [said, say] = useSaid();
  const trigger = useRef<HTMLButtonElement>(null);
  const why = useId();
  const shown =
    answered !== undefined && answered.lock_version > settings.lock_version ? answered : settings;
  const modify = (variant: "default" | "outline") =>
    !offered(shown) ? null : (
      <Button
        ref={trigger}
        aria-haspopup="dialog"
        type="button"
        variant={variant}
        size="sm"
        aria-disabled={writing ? true : undefined}
        aria-busy={writing}
        aria-describedby={writing ? why : undefined}
        className={UNAVAILABLE}
        onClick={() => {
          if (writing) {
            return;
          }
          openings.current += 1;
          setEditing({ settings: shown, opening: openings.current });
        }}
      >
        <Pencil aria-hidden="true" />
        {command}
      </Button>
    );
  // What the last write did, said beside the command, and the wait that holds it.
  const note = (
    <>
      <WritingNote id={why} writing={writing} />
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground empty:sr-only">
        {said === undefined ? null : <span key={said.count}>{said.text}</span>}
      </p>
    </>
  );
  const body = (
    <>
      {place === undefined ? (
        <div className="flex flex-wrap items-start gap-2">
          {modify("outline")}
          {note}
        </div>
      ) : (
        // In its card, or in the header of its screen, the command is in the header: the note
        // stands alone, and takes no room
        // (no empty row, no gap above the figures) until it has something to say.
        note
      )}
      {children(shown)}
      {editing === undefined ? null : (
        <Form
          key={editing.opening}
          settings={editing.settings}
          onDone={(answer) => {
            setAnswered((before) =>
              before === undefined || before.lock_version < answer.lock_version ? answer : before,
            );
            // No object named: the settings of the project are one, not an object of a list.
            say(saved);
            // A guard of the waiting command (`onWriting`), which serves in no normal use: no other
            // opening can come before the answer.
            setEditing((current) => (current?.opening === editing.opening ? undefined : current));
          }}
          onWriting={setWriting}
          onClose={() => {
            setEditing(undefined);
          }}
          onClosed={() => trigger.current?.focus()}
        />
      )}
    </>
  );
  const refusals = <Reactivations reads={[]}>{body}</Reactivations>;
  if (place?.kind === "screen") {
    return (
      <>
        <SettingsHeader screen={place.screen} actions={modify("outline")} />
        {refusals}
      </>
    );
  }
  return place === undefined ? (
    refusals
  ) : (
    <SectionCard
      title={place.title}
      icon={place.icon}
      principal={{ does: "modify", command: modify }}
    >
      <div className="flex min-w-0 flex-col gap-2">{refusals}</div>
    </SectionCard>
  );
}

/** The risk matrix, and its form, for a session that may modify the risk settings. */
export function RiskSettings({ settings }: { readonly settings: ReferenceSettings }) {
  const t = useTranslations("reference.riskForm");
  return (
    <SettingsWriter
      settings={settings}
      command={t("modify")}
      saved={t("saved")}
      form={RiskForm}
      place={{ kind: "screen", screen: "risk_settings" }}
      offered={hasRiskFields}
    >
      {(shown) => (
        <>
          {shown.risk_matrix !== undefined && (
            <>
              <RiskBoundsTable matrix={shown.risk_matrix} />
              <RiskZonesTable matrix={shown.risk_matrix} />
            </>
          )}
        </>
      )}
    </SettingsWriter>
  );
}

/**
 * The thresholds of the indices and the delay between two reviews, and their form, for a session
 * that may modify the indicator settings.
 */
export function IndicatorSettings({ settings }: { readonly settings: ReferenceSettings }) {
  const t = useTranslations("reference.indicatorForm");
  return (
    <SettingsWriter
      settings={settings}
      command={t("modify")}
      saved={t("saved")}
      form={IndicatorForm}
      place={{ kind: "screen", screen: "indicator_settings" }}
      offered={hasIndicatorFields}
    >
      {(shown) => (
        <>
          {shown.index_thresholds !== undefined && (
            <IndexThresholdTable thresholds={shown.index_thresholds} />
          )}
          {shown.max_weeks_between_reviews !== undefined && (
            <ReviewDelay weeks={shown.max_weeks_between_reviews} />
          )}
        </>
      )}
    </SettingsWriter>
  );
}

/**
 * The constants the units of duration convert by, and their form, for a session that may modify the
 * settings of the resources.
 */
export function DurationUnitSettings({ units }: { readonly units: DurationUnits }) {
  const t = useTranslations("reference.durationUnitsForm");
  const title = useTranslations("reference.durationUnits")("title");
  return (
    <SettingsWriter
      settings={units}
      command={t("modify")}
      saved={t("saved")}
      form={DurationUnitsForm}
      place={{ kind: "card", title, icon: Timer }}
    >
      {(shown) => <DurationUnitFigures units={shown} />}
    </SettingsWriter>
  );
}

/**
 * The card of the installation, for a session that may modify it: the name of the company, with its
 * command, and what the bootstrap fixed (WF-EXP-0020, WF-ADM-0100-A).
 */
export function InstallationSettings({
  settings,
  installation,
}: {
  readonly settings: ReferenceSettings;
  readonly installation: Installation;
}) {
  const t = useTranslations("reference.companyForm");
  const title = useTranslations("installation")("title");
  return (
    <SettingsWriter
      settings={settings}
      command={t("modify")}
      saved={t("saved")}
      form={CompanyForm}
      place={{ kind: "card", title, icon: Building2 }}
    >
      {(shown) => (
        <InstallationFacts
          name={shown.company_name ?? ""}
          currency={shown.currency_code}
          installation={installation}
        />
      )}
    </SettingsWriter>
  );
}

/** The card of the installation, read: what a session that may not modify it sees. */
export function InstallationCard({
  settings,
  installation,
}: {
  readonly settings: ReferenceSettings;
  readonly installation: Installation;
}) {
  const title = useTranslations("installation")("title");
  return (
    <SectionCard title={title} icon={Building2}>
      <InstallationFacts
        name={settings.company_name ?? ""}
        currency={settings.currency_code}
        installation={installation}
      />
    </SectionCard>
  );
}
