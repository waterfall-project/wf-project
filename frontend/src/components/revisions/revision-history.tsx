// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The history of the revisions of a project (FBS-4.1, US-0210), in the order the server gives
 * it: each revision by its version name — the draft, which has none yet, as the current
 * revision —, its status, whether it is the reference, when it was marked, its reference year, the
 * revision it is a copy of, the inflation rate and the win probability it keeps — those of its
 * marking when it is marked (WF-REV-0070) —, and its description (WF-REV-0090). Its name shows it
 * on the screen of the revisions — its commands, its structures, its proposal of rates —, the one
 * shown marked as current; a link opens it, its planning and its estimate as they were
 * (WF-REV-0070). Each marked revision that lists `designate_reference` offers the designation of
 * the reference as a command of its row (WF-REV-0040, US-2370): available, or unavailable and
 * naming in its tooltip the conditions it lacks — the refusal of a correction no longer permitted,
 * of a revision without task or line of estimate (WF-CYC-0030). Each marked revision but the one
 * read offers « Comparer à la révision lue » (US-2370): a menu of the grids of the planning, of the
 * estimate and of the remaining to commit the user may read, which leads to the one chosen, the
 * revision of the row as its base.
 *
 * The course of the amendments runs through the history (US-4250): a graph at the head of the
 * table — the trunk of the revisions, a lane for each amendment, from its birth to its merge or its
 * abandonment (`revision-graph.tsx`, `revision-lanes.ts`) —, hidden from a screen reader, and the
 * column « Avenants », which says the same in words for each revision: each amendment by its label,
 * created, carried, merged or abandoned there, and the revisions of its creation and of the end of
 * its course (WF-REV-0070, WF-IHM-0070). The graph follows the order of the server, the only one
 * the table has: the history is neither sorted nor filtered otherwise — a table sorted or
 * filtered otherwise would not present it, its lanes running from one revision to the next.
 */
import { ArrowUpRight, GitBranch, GitMerge, Star } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import { CreateRevisionCommand, DesignateCommand } from "@/components/commands/revision-commands";
import type { Project } from "@/components/context/reading";
import { LocalTime } from "@/components/local-time";
import { MarkdownView } from "@/components/markdown/markdown-view";
import { type ChosenColumn, ChosenCell, ChosenTable } from "@/components/projects/chosen-table";
import { CELL, ICON, ListCard } from "@/components/projects/project-tables";
import type { GridPreferences } from "@/components/grid/settings";
import { AppLink } from "@/components/ui/app-link";
import { Badge } from "@/components/ui/badge";
import { TableRow } from "@/components/ui/table";
import { formatPercent } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";
import { contextQuery, type ProjectContext } from "@/navigation/context";
import type { NavigationFunction } from "@/navigation/functions";

import { type ComparisonGrid, CompareCommand } from "./compare-command";
import { DescriptionEdit } from "./description-edit";
import { comparisonTargets } from "./comparison-grids";
import { GraphCell, type GraphCellProps, graphWidth, type RevisionPoint } from "./revision-graph";
import {
  type AmendmentWords,
  amendmentWords,
  type GraphRow,
  revisionLanes,
} from "./revision-lanes";

type PermissionCode = components["schemas"]["PermissionCode"];

/** What names a revision: its version name, and its status when it has none. */
export type NamedRevision = Pick<
  components["schemas"]["Revision"],
  "revision_id" | "version_name" | "status"
>;

/** A revision of the history, with the commands it lists. */
export type HistoryRevision = NamedRevision &
  Pick<
    components["schemas"]["Revision"],
    | "available_commands"
    | "is_reference"
    | "marked_at"
    | "reference_year"
    | "description"
    | "lock_version"
    | "source_version_name"
    | "inflation_rate"
    | "win_probability"
    | "differentials"
    | "activity"
  >;

/**
 * How a screen names a revision: by its version name; without one, the draft as the current
 * revision, and anything else by its status.
 */
export function useRevisionName(): (revision: NamedRevision) => string {
  const t = useTranslations();
  return (revision) =>
    revision.version_name ??
    (revision.status === "draft"
      ? t("contextBanner.currentRevision")
      : t(`enums.RevisionStatus.${revision.status}`));
}

/** The history, and the context of the screen whose links it leads to. */
export interface RevisionHistoryProps {
  /** Every revision of the project, read whole (`readEveryPage`). */
  readonly revisions: readonly HistoryRevision[];
  /** The context of the screen: the revision it shows, and the filters its links carry on. */
  readonly context: ProjectContext;
  /**
   * The counter of the project as the page read it, which the designation of the reference carries.
   */
  readonly projectLockVersion: number;
  /** Whether the reference data holds an active activity: the history then has its column. */
  readonly hasActivities: boolean;
  /**
   * The permissions of the session, which the grids « Comparer à la révision lue » offers follow.
   */
  readonly permissions: readonly PermissionCode[];
  /**
   * The opening of the current revision, as the project lists it, which the card offers as its
   * principal command; none, and the card offers none (the caller may not exercise it).
   */
  readonly creation?: RevisionCreation | undefined;
  /** Whether the project is terminal (WF-CYC-0100): the description is then offered to none. */
  readonly closed?: boolean;
  /** What the account kept of the columns of the history; none, it kept nothing (US-5000). */
  readonly preferences?: GridPreferences | undefined;
}

/** The key of the choice of the columns and widths of the history in the account. */
export const REVISION_HISTORY_GRID = "revision_history";

/** What opening the current revision takes: the offer of the project, and its name. */
export interface RevisionCreation {
  readonly offer: CommandOffer;
  readonly project: Pick<Project, "project_id" | "label">;
}

/**
 * The opening of the current revision of a project, when the project lists it — available, or
 * naming what it lacks (WF-IHM-0090) —; `undefined` when the caller may not exercise it.
 */
export function revisionCreation(project: Project): RevisionCreation | undefined {
  const offer = findOffer(project.available_commands, "create_revision");
  return offer === undefined ? undefined : { offer, project };
}

/** The addresses a revision of the history leads to: shown on this screen, or opened. */
function revisionLinks(context: ProjectContext, revisionId: string) {
  const at = { ...context, revisionId };
  const revisions = `/projects/${context.projectId}/revisions`;
  return {
    shown: `${revisions}${contextQuery(at, true)}`,
    opened: `${revisions}/${revisionId}${contextQuery(at, false)}`,
  };
}

/** The grids a session may read that compare, named for the menu of a row (US-2370). */
function comparisonGrids(
  context: ProjectContext,
  base: string,
  permissions: readonly PermissionCode[],
  name: (label: NavigationFunction["label"]) => string,
): ComparisonGrid[] {
  return comparisonTargets(context, base, permissions).map(({ key, label, href }) => ({
    key,
    label: name(label),
    href,
  }));
}

/** A row the graph draws nothing in but the trunk. */
const NO_GRAPH: GraphRow = { lanes: [], hidden: 0 };

/** How the graph draws the point of a revision. */
function pointOf(revision: HistoryRevision): RevisionPoint {
  if (revision.is_reference) {
    return "reference";
  }
  return revision.status === "draft" ? "current" : "marked";
}

/**
 * The amendments of a revision in words (WF-IHM-0070): each by its label, what becomes of it there,
 * and the revisions of its creation and of the end of its course, named as the history names them.
 */
function Amendments({
  words,
  names,
}: {
  readonly words: readonly AmendmentWords[];
  readonly names: ReadonlyMap<string, string>;
}) {
  const t = useTranslations("revisionScreen.history.amendment");
  if (words.length === 0) {
    return null;
  }
  const named = (revision: string | null) =>
    (revision === null ? undefined : names.get(revision)) ?? t("unknownRevision");
  return (
    <ul className="flex flex-col gap-0.5">
      {words.map((one) => (
        <li key={one.lineage} className="inline-flex items-center gap-1.5">
          <GitMerge aria-hidden="true" className={ICON} />
          <span>
            {t(one.state, {
              label: one.label,
              created: named(one.created),
              end: one.end ?? "none",
              ended: named(one.ended),
            })}
          </span>
        </li>
      ))}
    </ul>
  );
}

/**
 * The writing of the description of a revision (WF-REV-0090, US-4610), offered to a draft revision
 * and to whoever may write the revisions, on a project that is not terminal.
 */
function DescriptionOffer({
  revision,
  name,
  projectId,
  offered,
  closed,
}: {
  readonly revision: HistoryRevision;
  readonly name: string;
  readonly projectId: string;
  readonly offered: boolean;
  /** Whether the project is terminal, which refuses it (WF-CYC-0100). */
  readonly closed: boolean;
}) {
  if (revision.status !== "draft" || !offered || closed) {
    return null;
  }
  return (
    <DescriptionEdit
      revision={{
        projectId,
        revisionId: revision.revision_id,
        name,
        lockVersion: revision.lock_version,
        description: revision.description ?? null,
      }}
    />
  );
}

/** A rate the revision keeps; nothing when it is omitted, for want of `project_settings.read`. */
function percentOf(rate: string | undefined, locale: Locale): string | null {
  return rate === undefined ? null : formatPercent(rate, locale);
}

/** A row of the history. */
function HistoryRow({
  revision,
  context,
  projectLockVersion,
  permissions,
  graph,
  words,
  names,
  withActivity,
  closed,
}: {
  readonly withActivity: boolean;
  /** Whether the project is terminal, which refuses every write of its revisions. */
  readonly closed: boolean;
  readonly revision: HistoryRevision;
  readonly context: ProjectContext;
  readonly projectLockVersion: number;
  readonly permissions: readonly PermissionCode[];
  /** What the graph draws in the row, but the point of its revision. */
  readonly graph: Omit<GraphCellProps, "point">;
  /** Its amendments in words. */
  readonly words: readonly AmendmentWords[];
  /** The name of each revision of the history, by its identifier. */
  readonly names: ReadonlyMap<string, string>;
}) {
  const t = useTranslations("revisionScreen.history");
  const status = useTranslations("enums.RevisionStatus");
  const locale = useLocale();
  const name = useRevisionName()(revision);
  const links = revisionLinks(context, revision.revision_id);
  const current = revision.revision_id === context.revisionId;
  const designation = findOffer(revision.available_commands, "designate_reference");
  const global = useTranslations();
  // What a marked revision keeps of its activity, as at the marking; the revision in progress
  // follows the project's, which the history does not present.
  const kept = revision.status === "marked" ? revision.activity : undefined;
  // A marked revision other than the one read, which a grid the user may read can be compared to.
  const grids =
    revision.status === "marked" && !current
      ? comparisonGrids(context, revision.revision_id, permissions, (label) => global(label))
      : [];
  return (
    <TableRow>
      <GraphCell {...graph} point={pointOf(revision)} />
      <ChosenCell column="version" className={CELL}>
        <span className="inline-flex items-center gap-1.5">
          <GitBranch aria-hidden="true" className={ICON} />
          <AppLink
            href={links.shown}
            aria-current={current ? "page" : undefined}
            className="underline-offset-4 hover:underline aria-[current=page]:font-semibold"
          >
            {name}
          </AppLink>
          {revision.is_reference ? (
            <Badge variant="outline">
              <Star aria-hidden="true" />
              {t("reference")}
            </Badge>
          ) : null}
        </span>
      </ChosenCell>
      <ChosenCell column="status" className={CELL}>
        <Badge>{status(revision.status)}</Badge>
      </ChosenCell>
      <ChosenCell column="markedAt" className={CELL}>
        {revision.marked_at == null ? t("notMarked") : <LocalTime value={revision.marked_at} />}
      </ChosenCell>
      <ChosenCell column="referenceYear" className={`${CELL} tabular-nums`}>
        {revision.reference_year}
      </ChosenCell>
      <ChosenCell column="source" className={CELL}>
        {revision.source_version_name ?? t("noSource")}
      </ChosenCell>
      <ChosenCell column="inflationRate" className={`${CELL} tabular-nums`}>
        {percentOf(revision.inflation_rate, locale)}
      </ChosenCell>
      <ChosenCell column="winProbability" className={`${CELL} tabular-nums`}>
        {percentOf(revision.win_probability, locale)}
      </ChosenCell>
      {withActivity ? (
        <ChosenCell column="activity" className={CELL}>
          {kept === undefined ? null : t("activityValue", { code: kept.code, label: kept.label })}
        </ChosenCell>
      ) : null}
      <ChosenCell column="description" className={`${CELL} whitespace-normal`}>
        {revision.description == null ? null : <MarkdownView text={revision.description} />}
        <DescriptionOffer
          revision={revision}
          name={name}
          projectId={context.projectId}
          offered={permissions.includes("revisions.write")}
          closed={closed}
        />
      </ChosenCell>
      <ChosenCell column="amendments" className={`${CELL} whitespace-normal`}>
        <Amendments words={words} names={names} />
      </ChosenCell>
      <ChosenCell column="consult" className={CELL}>
        <AppLink
          href={links.opened}
          aria-label={t("openRevision", { name })}
          className="inline-flex items-center gap-1 underline-offset-4 hover:underline"
        >
          <ArrowUpRight aria-hidden="true" className={ICON} />
          {t("open")}
        </AppLink>
      </ChosenCell>
      <ChosenCell column="commands" className={`${CELL} whitespace-normal`}>
        {grids.length === 0 ? null : (
          <CompareCommand
            label={t("compare")}
            name={t("compareRevision", { name })}
            grids={grids}
          />
        )}
        {revision.status === "marked" && designation !== undefined ? (
          <DesignateCommand
            offer={designation}
            revision={{
              projectId: context.projectId,
              revisionId: revision.revision_id,
              name,
            }}
            projectLockVersion={projectLockVersion}
            names={{ [revision.revision_id]: name }}
          />
        ) : null}
      </ChosenCell>
    </TableRow>
  );
}

/** Render the history of the revisions of a project, or that it has none. */
export function RevisionHistory({
  revisions,
  context,
  projectLockVersion,
  hasActivities,
  permissions,
  creation,
  closed = false,
  preferences,
}: RevisionHistoryProps) {
  const t = useTranslations("revisionScreen.history");
  const name = useRevisionName();
  const graph = revisionLanes(revisions);
  const width = graphWidth(graph.width);
  const names = new Map(revisions.map((revision) => [revision.revision_id, name(revision)]));
  // Neither a column nor a mention while no activity exists and no revision keeps one.
  const withActivity =
    hasActivities || revisions.some(({ status, activity }) => status === "marked" && activity);
  const columns: ChosenColumn[] = [
    { key: "course", label: t("course"), width: width + 16, pinned: true },
    { key: "version", label: t("version"), width: 160, pinned: true },
    { key: "status", label: t("status"), width: 110 },
    { key: "markedAt", label: t("markedAt"), width: 160 },
    { key: "referenceYear", label: t("referenceYear"), width: 120, hidden: true },
    { key: "source", label: t("source"), width: 120, hidden: true },
    { key: "inflationRate", label: t("inflationRate"), width: 120, hidden: true },
    { key: "winProbability", label: t("winProbability"), width: 120, hidden: true },
    ...(withActivity ? [{ key: "activity", label: t("activity"), width: 160 }] : []),
    { key: "description", label: t("description"), width: 280 },
    { key: "amendments", label: t("amendments"), width: 240 },
    { key: "consult", label: t("consult"), width: 120 },
    { key: "commands", label: t("commands"), width: 160, pinned: true },
  ];
  return (
    <ListCard
      title={t("title")}
      icon={GitBranch}
      empty={revisions.length === 0 ? t("none") : undefined}
      principal={
        creation === undefined
          ? undefined
          : {
              does: "create",
              command: (variant) => (
                <CreateRevisionCommand
                  offer={creation.offer}
                  projectId={creation.project.project_id}
                  names={{ [creation.project.project_id]: creation.project.label }}
                  variant={variant}
                />
              ),
            }
      }
    >
      <ChosenTable
        label={t("title")}
        gridKey={REVISION_HISTORY_GRID}
        preferences={preferences}
        columns={columns}
      >
        {revisions.map((revision, at) => (
          <HistoryRow
            key={revision.revision_id}
            revision={revision}
            context={context}
            projectLockVersion={projectLockVersion}
            permissions={permissions}
            graph={{
              row: graph.rows[at] ?? NO_GRAPH,
              above: at > 0,
              below: at < revisions.length - 1,
              width,
            }}
            words={amendmentWords(revision, revisions)}
            names={names}
            withActivity={withActivity}
            closed={closed}
          />
        ))}
      </ChosenTable>
    </ListCard>
  );
}
