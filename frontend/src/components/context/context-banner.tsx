// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The banner of the reading context, on every screen of the data of a project (WF-IHM-0020), in one
 * row of 32 points, two on a narrow window (US-4200): the revision read, named by the button that
 * chooses another — its version name, or « En cours » and the revision it is a copy of, a padlock
 * and « lecture seule » when it is read only, « référence » when it is —, and the active filters as
 * chips, visible without opening any panel, each with a link that lifts it. The project is named by
 * the head of the side bar and by the breadcrumb, which the banner hands it to, and no longer by
 * the banner itself (decision of the author of 2026-12-08). And, when the figures of the screen are
 * computed on another revision than the one the address names — a date `as_of` reads the last
 * marked revision before it —, the revision of the calculation (`CalculationContext.revision_id`),
 * named as the screen read it (#363). A filter that restricts only a part of the screen says so on
 * its chip: the chip says what it restricts — the grid and not the indicators (#459), every figure
 * of the indicators but the tracking of the milestones, which a sub-project does not have
 * (WF-IND-0020). A grid filtered by a lot or a post of the work breakdown gives its filter, which a
 * chip shows after those of the context, lifted by a link (`ChipLift`) that is the address shown
 * without it, or, by a click, the address last asked; so does « Écarts seulement » of a
 * differential and of the comparison of two revisions (US-0700). A grid that reads the structure
 * its address names — the planning, the estimate (US-0500) — gives it, and the banner offers what
 * the revision holds in tabs, « Projet », « Avenants », « Risques » (`StructureTabs`), and on a
 * differential or the own estimate of a risk names the one read beside the active tab, which offers
 * the others of its kind (`StructureChoice`); a filter of the context lifted leaves the grid on it.
 * The three grids that compare — the planning, the estimate, the remaining to commit —, read on the
 * main structure, give the bases they may be compared to, and the banner offers them
 * (`BaseChoice`) at the right of the row, as the button « Comparer à… », which names the base
 * chosen and carries the cross that lifts the comparison, « Écarts seulement » beside it
 * (US-2330, US-4200). On a grid that reads structures, the tab « Avenants » is offered beside them
 * with « Nouvel avenant », a button of its icon alone, to whoever may open an amendment on a
 * revision in progress, and, when there is no amendment, the sentence that says what one is in the
 * tooltip of the tab (US-4960).
 * The chips of the active filters stand on a row of their own, present only
 * when there are some. An icon before each fact, whose name the list of definitions gives to a
 * screen reader; the states in badges, in words.
 *
 * A server component: what it shows is the reading of the page, and a filter is lifted by
 * following a link, not by a state of the browser. It hands the project on to the shell, which
 * names it in its side bar and its breadcrumb (`ShowProject`).
 *
 * Its chips and its choices change the address from the address last asked, shared among them
 * (`PendingAddress`) and with the screen when the screen shares one around the banner — which a
 * screen whose other parts change the address does, the banner under it: a filter lifted, then a
 * revision chosen before the first navigation arrived, goes on from the address asked.
 */
import { Calculator, Filter, X } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";

import {
  BREAKDOWN_PARAMETERS,
  type BreakdownChip,
  type BreakdownParameter,
} from "@/components/grid/breakdown-filter";
import {
  DIFFERENCE_PARAMETER,
  type DifferenceValue,
  isDifferencesOnly,
} from "@/components/grid/difference-filter";
import { FoldSlot } from "@/components/grid/fold-slot";
import { PendingAddress } from "@/components/grid/pending-address";
import { PrepareAmendmentCommand } from "@/components/commands/revision-commands";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import { ShowProject } from "@/components/shell/shown-project";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";
import { BASE_PARAMETER, UNASSIGNED } from "@/navigation/context";

import { ChipLift } from "./chip-lift";
import type { Revision } from "./read-only";
import type { ContextFilter, ProjectReading, Subproject } from "./reading";
import { type BaseChoices, type ListedRevision, listedRevision } from "./revision";
import { BaseChoice, ReadRevisionChoice, type RevisionOption } from "./revision-choice";
import type { StructureChoices, StructureKind } from "./structure";
import { StructureChoice } from "./structure-choice";
import { type StructureTab, StructureTabs, TabCount } from "./structure-tabs";

/**
 * A revision a calculation was made on (`CalculationContext.revision_id`), as the screen read it:
 * its version name, `null` for the revision under way, `undefined` when the API does not find it.
 */
export interface ComputedRevision {
  readonly revisionId: string;
  readonly versionName: string | null | undefined;
}

/** What the banner shows: the reading of the screen. */
export interface ContextBannerProps {
  readonly reading: ProjectReading;
  /**
   * The revision the figures of the screen are computed on, when the calculation context names
   * another than the address: the banner names it, so that no value is taken for one of the
   * revision shown.
   */
  readonly computedOn?: ComputedRevision | undefined;
  /**
   * The filters the screen reads that restrict a part of it alone, and which part: the grid — the
   * sub-project of the remaining to commit, whose indicators are those of the project whole —, or
   * all but the tracking of the milestones — the sub-project of the screen of the indicators, the
   * time/time diagram being computed for the project alone (WF-IND-0020). A filter not named
   * restricts the whole screen.
   */
  readonly restricts?: Restrictions | undefined;
  /**
   * The lot or the post the grid of the screen is filtered by (`breakdownChip`): a filter of the
   * grid, not of the context, which the links between functions do not carry on.
   */
  readonly breakdown?: BreakdownChip | undefined;
  /**
   * The differences the grid of a differential, or the comparison of two revisions, retains
   * (`readDifferenceFilter`, US-0700): « Écarts seulement » when it retains all three. A filter of
   * the grid, not of the context.
   */
  readonly difference?: readonly DifferenceValue[] | undefined;
  /**
   * The structure the grid of the screen reads, and those of its revision it may read instead; none
   * for a screen that reads the main structure alone, which the banner then does not name.
   */
  readonly structure?: StructureChoices | undefined;
  /**
   * The base the grid of the screen is compared to, and the bases it may be: given by the three
   * grids that compare, read on the main structure (US-2330); none on any other screen, which
   * offers none.
   */
  readonly base?: BaseChoices | undefined;
}

/** The part of a screen a filter restricts alone, by the key of its text in the catalogue. */
export type Restriction = "grid" | "exceptMilestones";

/** The filters that restrict a part of a screen alone, and the part each restricts. */
export type Restrictions = Readonly<
  Partial<
    Record<ContextFilter["name"] | BreakdownParameter | typeof DIFFERENCE_PARAMETER, Restriction>
  >
>;

/**
 * A chip of an active filter: its parameter, its text, and the parameters of an address that carry
 * it.
 */
interface Chip {
  readonly name: ContextFilter["name"] | BreakdownParameter | typeof DIFFERENCE_PARAMETER;
  readonly text: string;
  readonly lifts: readonly string[];
}

const FACT = "flex items-center gap-1.5";
/**
 * What a state of the banner names — the revision — before its value, in words
 * (US-3790).
 */
const STATE_NAME = "font-semibold";
const ICON = "size-3.5 shrink-0 text-muted-foreground";

/**
 * A date the address carries, shown as a date of the contract; as it is when it is none — the
 * address is the user's to write, and the API refuses it.
 */
function addressDate(value: string, locale: Locale): string {
  try {
    return formatPlanningDate(value, locale);
  } catch {
    return value;
  }
}

/**
 * The name of the sub-project a filter retains: its code and its label, « outside any
 * sub-project », or, for a sub-project the project does not have, the identifier the address gives.
 */
export function useSubprojectName(): (value: string, subproject: Subproject | undefined) => string {
  const t = useTranslations();
  return (value, subproject) => {
    if (subproject !== undefined) {
      return t("contextBanner.subprojectName", { code: subproject.code, label: subproject.label });
    }
    return value === UNASSIGNED ? t("enums.SubprojectFilter.unassigned") : value;
  };
}

/**
 * The chips of the active filters — those of the context, then the lot or the post of the grid —,
 * each saying the filter, and the part of the screen it restricts when not the whole.
 */
function useChips(
  reading: ProjectReading,
  restricts: Restrictions,
  breakdown: BreakdownChip | undefined,
  difference: readonly DifferenceValue[] | undefined,
): Chip[] {
  const t = useTranslations();
  const format = useFormatter();
  const locale = useLocale();
  const subprojectName = useSubprojectName();
  const named = (filter: ContextFilter) =>
    filter.name === "as_of"
      ? t("contextBanner.asOf", { date: addressDate(filter.value, locale) })
      : t("contextBanner.subproject", {
          subproject: subprojectName(filter.value, filter.subproject),
        });
  const restricted = (name: Chip["name"], text: string) => {
    const part = restricts[name];
    return part === undefined ? text : t(`contextBanner.restricts.${part}`, { filter: text });
  };
  return [
    ...reading.filters.map((filter) => ({
      name: filter.name,
      text: restricted(filter.name, named(filter)),
      lifts: [filter.name],
    })),
    ...(breakdown === undefined
      ? []
      : [
          {
            name: breakdown.filter.name,
            text: restricted(
              breakdown.filter.name,
              t("contextBanner.breakdown", {
                kind: breakdown.filter.kind,
                label: breakdown.item?.label ?? breakdown.filter.value,
              }),
            ),
            lifts: Object.values(BREAKDOWN_PARAMETERS),
          },
        ]),
    ...(difference === undefined
      ? []
      : [
          {
            name: DIFFERENCE_PARAMETER,
            text: restricted(
              DIFFERENCE_PARAMETER,
              isDifferencesOnly(difference)
                ? t("contextBanner.differencesOnly")
                : t("contextBanner.differences", {
                    values: format.list(
                      difference.map((value) => t(`enums.NodeDifferenceFilter.${value}`)),
                    ),
                  }),
            ),
            lifts: [DIFFERENCE_PARAMETER],
          },
        ]),
  ];
}

/** The name of a revision: its version name, or what it is when it has none — the one under way. */
function useRevisionName(): (revision: Pick<ListedRevision, "version_name">) => string {
  const t = useTranslations("contextBanner");
  return ({ version_name }) => version_name ?? t("currentRevision");
}

/** The bases a menu offers, each by its name, the reference said so. */
function useRevisionOptions(): (revisions: readonly ListedRevision[]) => RevisionOption[] {
  const t = useTranslations("contextBanner");
  const nameOf = useRevisionName();
  return (revisions) =>
    revisions.map((listed) => ({
      revision_id: listed.revision_id,
      text: listed.is_reference ? t("referenceOption", { name: nameOf(listed) }) : nameOf(listed),
    }));
}

/**
 * « Comparer à… », on a grid that compares (US-4200, US-2330): the button that offers the bases
 * the grid may be compared to, which names the base chosen once there is one — « Comparée à
 * "v1.0" » — and, beside it, the cross that lifts the comparison; « Écarts seulement » of the grid
 * comes next to it while the grid compares (`FoldSlot`). A base the project does not list is named
 * as unnamed, and lifted all the same.
 */
function BaseFacts({
  base,
  revisions = [],
}: {
  readonly base: BaseChoices;
  readonly revisions?: readonly ListedRevision[] | undefined;
}) {
  const t = useTranslations("contextBanner");
  const nameOf = useRevisionName();
  const options = useRevisionOptions()(base.offered);
  const { chosen } = base;
  if (chosen === undefined && options.length === 0) {
    return null;
  }
  const listed = revisions.find((revision) => revision.revision_id === chosen);
  const name = listed === undefined ? t("unnamedRevision") : nameOf(listed);
  const text = chosen === undefined ? t("chooseBase") : t("comparedTo", { base: name });
  return (
    <div className={`${FACT} ml-auto`}>
      <dt className="sr-only">{t("base")}</dt>
      <dd className="flex items-center rounded-md border bg-background">
        {options.length === 0 ? (
          <span className="px-2">{text}</span>
        ) : (
          <BaseChoice
            label={chosen === undefined ? text : t("changeBase", { base: name })}
            text={text}
            options={options}
            chosen={chosen}
          />
        )}
        {chosen === undefined ? null : (
          <ChipLift lifts={[BASE_PARAMETER]} label={t("liftBase", { base: name })}>
            <X aria-hidden="true" className="size-3" />
          </ChipLift>
        )}
      </dd>
      {chosen === undefined ? null : <FoldSlot />}
    </div>
  );
}

/**
 * The revision read, named by the button that offers the others (US-4200, WF-IHM-0020): its version
 * name, or for the revision under way « En cours » and the version name of the revision it is a
 * copy of (`source_version_name`), in clear on the button and not in a tooltip alone; a padlock and
 * « lecture seule » when the revision is read only — marked, or without any command of modification
 * for the caller —, « référence » when it is the reference. Its menu lists the revisions of the
 * project, each with its state, the revision under way with the one it is a copy of, and offers the
 * description of the revision read, formatted, behind an entry « Description » (WF-REV-0090): the
 * description no longer stands in the banner. Without the list of the revisions — the caller may
 * read the revision and not the list —, the menu offers the revision read alone.
 */
function RevisionFacts({
  revision,
  revisions,
  readOnly,
}: {
  readonly revision: Revision;
  readonly revisions: readonly ListedRevision[] | undefined;
  readonly readOnly: boolean;
}) {
  const t = useTranslations();
  const nameOf = useRevisionName();
  const name =
    revision.version_name === null && revision.source_version_name !== null
      ? t("contextBanner.currentFrom", { name: revision.source_version_name })
      : nameOf(revision);
  const detailOf = (listed: ListedRevision) => {
    const status = t(`enums.RevisionStatus.${listed.status}`);
    if (listed.is_reference) {
      return t("contextBanner.revisionStateReference", { status });
    }
    return listed.version_name === null && listed.source_version_name !== null
      ? t("contextBanner.revisionStateFrom", { status, name: listed.source_version_name })
      : status;
  };
  const listed =
    revisions === undefined || revisions.length === 0 ? [listedRevision(revision)] : revisions;
  const { description } = revision;
  return (
    <div className={`${FACT} min-w-0`}>
      <dt className={STATE_NAME}>{t("contextBanner.revision")}</dt>
      <dd className="min-w-0">
        <ReadRevisionChoice
          label={t("contextBanner.chooseRevision", {
            revision: name,
            readOnly: readOnly ? "true" : "false",
            reference: revision.is_reference ? "true" : "false",
          })}
          name={name}
          readOnly={readOnly ? t("contextBanner.readOnly") : undefined}
          reference={revision.is_reference ? t("contextBanner.reference") : undefined}
          options={listed.map((one) => ({
            revision_id: one.revision_id,
            text: nameOf(one),
            detail: detailOf(one),
          }))}
          chosen={revision.revision_id}
          description={
            description == null || description === ""
              ? undefined
              : {
                  text: description,
                  entry: t("contextBanner.revisionDescription"),
                  label: t("contextBanner.descriptionOf", { revision: name }),
                }
          }
        />
      </dd>
    </div>
  );
}

/** The kinds of structure that have a tab of their own besides the project, in their order. */
const TABBED: readonly Exclude<StructureKind, "main">[] = ["amendment", "risk"];

/** The id of what describes the tab without amendment: the banner is one to a page. */
const SAID_ID = "context-no-amendment";

/** The id of the term that names the row of tabs: the banner is one to a page. */
const READS_ID = "context-reads";

/**
 * What the grid reads of its revision (US-4200, WF-IHM-0020): the tabs « Projet », « Avenants » and
 * « Risques », the last two with their counts, none of a kind the revision lacks and none at all to
 * a revision with neither (`StructureTabs`); on a differential or the own estimate of a risk, the
 * active tab says its kind, and the button beside it names the one read and offers the others of
 * its kind, a merged amendment or a consumed own estimate said so (`StructureChoice`). The word
 * « structure » is no longer on the screen.
 */
function StructureFacts({
  structure,
  opening,
}: {
  readonly structure: StructureChoices;
  readonly opening: AmendmentOpening | undefined;
}) {
  const t = useTranslations("contextBanner");
  const { read, listed } = structure;
  const ofKind = (kind: StructureKind) => listed.filter((one) => one.kind === kind);
  const offered = TABBED.filter((kind) => ofKind(kind).length > 0);
  if (offered.length === 0 && opening === undefined) {
    return null;
  }
  const main = ofKind("main")[0] ?? read;
  const tabs: StructureTab[] = [
    { kind: "main", target: main, text: t("tabs.main"), count: undefined, label: t("tabs.main") },
    ...offered.map((kind) => {
      const structures = ofKind(kind);
      const [first = read] = structures;
      return {
        kind,
        target: read.kind === kind ? read : first,
        text: t(`tabs.${kind}`),
        count: structures.length,
        label: t(`tabNames.${kind}`, { count: structures.length }),
      };
    }),
  ];
  const { kind } = read;
  const none = ofKind("amendment").length === 0;
  return (
    <div className={FACT}>
      <dt id={READS_ID} className="sr-only">
        {t("reads")}
      </dt>
      <dd>
        <StructureTabs labelledBy={READS_ID} tabs={tabs} active={kind} />
      </dd>
      {kind === "main" ? null : (
        <dd className="min-w-0">
          <StructureChoice
            label={t("chooseOfKind", { kind, label: read.label })}
            name={read.label}
            options={ofKind(kind).map(({ structure_id, label, is_merged }) => ({
              structure_id,
              kind,
              text: is_merged ? t("consumed", { kind, label }) : label,
            }))}
            chosen={read.structure_id}
          />
        </dd>
      )}
      {opening === undefined ? null : (
        <dd className="-ml-1 flex min-w-0 flex-wrap items-center gap-x-2">
          {none ? <NoAmendmentTab /> : null}
          <PrepareAmendmentCommand
            key={`prepare:${opening.revision.revisionId}`}
            offer={opening.offer}
            revision={opening.revision}
            names={{ [opening.revision.revisionId]: opening.revision.name }}
            grid={opening.grid}
          />
        </dd>
      )}
    </div>
  );
}

/**
 * The tab « Avenants » of a revision with no amendment, its count at 0: the sentence that says what
 * an amendment is stands in its tooltip, on the pointer and on the focus, and describes it for a
 * screen reader (US-4960) — it no longer takes room in the banner.
 */
function NoAmendmentTab() {
  const t = useTranslations("contextBanner");
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="group"
          tabIndex={0}
          aria-label={t("tabNames.amendment", { count: 0 })}
          aria-describedby={SAID_ID}
          className="flex items-center gap-1.5 rounded-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring"
        >
          <span className="font-semibold">{t("tabs.amendment")}</span>
          <TabCount count={0} />
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-72 text-left text-pretty">
        {t("noAmendment")}
      </TooltipContent>
      <span id={SAID_ID} hidden>
        {t("noAmendment")}
      </span>
    </Tooltip>
  );
}

/** What « Nouvel avenant » needs on a grid: the offer, the revision and the grid. */
interface AmendmentOpening {
  readonly offer: CommandOffer;
  readonly revision: {
    readonly projectId: string;
    readonly revisionId: string;
    readonly name: string;
  };
  readonly grid: string;
}

/** The revision the figures are computed on, when it is not the one shown. */
function ComputedOnFacts({ computedOn }: { readonly computedOn: ComputedRevision }) {
  const t = useTranslations("contextBanner");
  const { versionName } = computedOn;
  return (
    <div className={FACT}>
      <dt>
        <Calculator aria-hidden="true" className={ICON} />
        <span className="sr-only">{t("computedOn")}</span>
      </dt>
      <dd>
        <Badge variant="outline">
          {versionName === undefined ? t("unnamedRevision") : (versionName ?? t("currentRevision"))}
        </Badge>
      </dd>
    </div>
  );
}

/**
 * « Nouvel avenant » on the grid that reads structures, for whoever the revision lists the opening
 * of an amendment for, and on no marked revision (US-4960).
 */
function amendmentOpening(reading: ProjectReading, current: string): AmendmentOpening | undefined {
  const { revision } = reading;
  const offer =
    revision?.status === "draft"
      ? findOffer(revision.available_commands, "create_structure")
      : undefined;
  return revision === undefined || offer === undefined
    ? undefined
    : {
        offer,
        revision: {
          projectId: revision.project_id,
          revisionId: revision.revision_id,
          name: revision.version_name ?? current,
        },
        grid: reading.pathname,
      };
}

/** Render the reading context of a screen of a project. */
export function ContextBanner({
  reading,
  computedOn,
  restricts = {},
  breakdown,
  difference,
  structure,
  base,
}: ContextBannerProps) {
  const t = useTranslations();
  const chips = useChips(reading, restricts, breakdown, difference);
  const { project, revision, revisions, readOnly } = reading;
  const opening = amendmentOpening(reading, t("contextBanner.currentRevision"));
  return (
    <PendingAddress>
      <section
        aria-label={t("contextBanner.label")}
        className="flex min-h-8 flex-wrap items-center gap-x-4 gap-y-1 border-b bg-muted px-5 py-0.5 text-xs text-foreground"
      >
        <ShowProject
          project={{
            project_id: project.project_id,
            label: project.label,
            code: project.code ?? null,
            state: project.state,
            reference_revision_id: project.reference_revision_id,
          }}
        />
        <dl className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 sm:gap-x-4">
          {revision === undefined ? null : (
            <RevisionFacts revision={revision} revisions={revisions} readOnly={readOnly} />
          )}
          {structure === undefined ? null : (
            <StructureFacts structure={structure} opening={opening} />
          )}
          {computedOn === undefined || computedOn.revisionId === revision?.revision_id ? null : (
            <ComputedOnFacts computedOn={computedOn} />
          )}
          {base === undefined ? null : <BaseFacts base={base} revisions={revisions} />}
        </dl>
        {chips.length === 0 ? null : (
          <ul aria-label={t("contextBanner.filters")} className="flex basis-full flex-wrap gap-1.5">
            {chips.map(({ name, text, lifts }) => (
              <li
                key={name}
                className="flex h-6 items-center gap-1.5 rounded-full border bg-background pl-2"
              >
                <Filter aria-hidden="true" className={ICON} />
                {text}
                <ChipLift lifts={lifts} label={t("contextBanner.removeFilter", { filter: text })}>
                  <X aria-hidden="true" className="size-3" />
                </ChipLift>
              </li>
            ))}
          </ul>
        )}
      </section>
    </PendingAddress>
  );
}
