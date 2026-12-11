// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of a project (FBS-4.2, US-0210), under the banner of its reading context
 * (WF-IHM-0020), not found to a session that does not read them (`project_settings.read`, US-3520):
 * the state of the project, by its badge, in its header; its inflation rate and its probability of
 * winning, its work breakdown, its sub-projects and its contributors, each list a
 * section of the screen under its own title — the ergonomics gathers the leaves of the function on
 * one screen —, and a dense grid (#301), each with its settings and its own names in the address,
 * asked under the names of the contract: the sub-projects searched, sorted and filtered on their
 * actual costs by the server (`subproject_search`, `subproject_sort_by`, `subproject_sort_order`,
 * `subproject_has_actual_costs`), the contributors searched, sorted and filtered by it on their
 * capacity and the state of their account (`contributor_search`, `contributor_sort_by`,
 * `contributor_sort_order`, `contributor_kinds`, `contributor_is_active`) — WF-IHM-0060,
 * WF-IHM-0130 —, the sort each grid keeps in the settings of the account serving when the address
 * names none. The work breakdown is a tree in the order entered, searched on its labels and
 * filtered on its kinds by the server (`breakdown_search`, `breakdown_kinds`), and edited in its
 * grid as the project lists `update_work_breakdown` (EP-14/L44c) — a work breakdown read narrowed
 * is never the whole one to write back (`setWorkBreakdown`): the page then reads it whole besides.
 * The identity and the facts of the project are modified in their form, as the project lists the
 * command (`ProjectIdentity`, EP-02/L44a); the sub-projects offer their commands as the project
 * lists `update` — a deletion the estimate lines of the revision in progress hold leading to its
 * estimate, to a session that reads it (EP-14/L53) —, the contributors theirs as it lists
 * `manage_contributors` (EP-02/L44b): to a session that may write them, the page reads the accounts
 * the server proposes (`listContributorSuggestions`, WF-PRJ-0070), and the list whole when the grid
 * reads it filtered — a reading filtered has no counter to write from. The service keeps what these
 * commands write and applies the searches, sorts and filters above: a success is what it kept, the
 * page read anew.
 */
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { readOrFail } from "@/api/problem";
import { serverClient } from "@/api/server";
import { isTerminalState } from "@/components/commands/exits";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import { ContextBanner } from "@/components/context/context-banner";
import type { Project, ProjectReading } from "@/components/context/reading";
import { readBoolean, readValues } from "@/components/grid/filters";
import { PendingAddress } from "@/components/grid/pending-address";
import { asked, readGridQuery, searched } from "@/components/grid/query";
import type { ContributorReading, Suggestion } from "@/components/projects/contributor-commands";
import { estimatedRevision } from "@/components/projects/estimate-lead";
import { GeneratePlanning } from "@/components/projects/generate-planning";
import { ProjectIdentity } from "@/components/projects/project-form";
import { ProjectStateBadge } from "@/components/projects/project-state-badge";
import { OPENED_REVISION } from "@/components/projects/start-offers";
import {
  BREAKDOWN_ADDRESS,
  BREAKDOWN_GRID_KEY,
  BREAKDOWN_KIND_FILTER,
  BREAKDOWN_KINDS,
  CONTRIBUTOR_ACTIVE,
  CONTRIBUTOR_ADDRESS,
  CONTRIBUTOR_GRID_KEY,
  CONTRIBUTOR_KINDS,
  CONTRIBUTOR_SORT_COLUMNS,
  KINDS,
  SUBPROJECT_ACTUAL_COSTS,
  SUBPROJECT_ADDRESS,
  SUBPROJECT_GRID_KEY,
  SUBPROJECT_SORT_COLUMNS,
  type WorkBreakdown,
} from "@/components/projects/settings-grids";
import {
  ContributorList,
  SubprojectList,
  WorkBreakdownList,
} from "@/components/projects/settings-lists";
import { FUNCTION_DENSITY, FUNCTION_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { pageSearch } from "@/navigation/context";
import { functionHref, functionOf } from "@/navigation/functions";
import { requestSession } from "@/session/request";

import { readActiveActivities } from "../../../read-activities";
import { screenMetadata } from "../../../title";
import {
  type ProjectParams,
  type ProjectPageProps,
  projectAddress,
  readCurrentRevision,
  readProjectScreen,
} from "../screen";

/** Title the tab with the settings, and the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<ProjectParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.projectSettings", projectId);
}

/**
 * The title of the screen, with the icon of its function, and the state of the project.
 */
function SettingsHeader({ project }: { readonly project: Project }) {
  const t = useTranslations();
  return (
    <PageHeader
      title={t("functions.projectSettings")}
      icon={FUNCTION_ICONS.project_settings}
      subtitle={
        <span className="inline-flex items-center gap-2">
          {t("projectFacts.state")}
          <ProjectStateBadge state={project.state} />
        </span>
      }
    />
  );
}

/** Whether the project is terminal — completed, lost or abandoned (WF-CYC-0080, WF-CYC-0100). */
function isTerminal(project: Project): boolean {
  return isTerminalState(project.state);
}

/**
 * The commands the project lists: `update` for its identity and its sub-projects,
 * `update_work_breakdown` for its work breakdown — unavailable besides while a background task runs
 * (EP-14/L42s) —, `manage_contributors` for its contributors.
 */
function offersOf(project: Project) {
  const update = findOffer(project.available_commands, "update");
  const breakdown = findOffer(project.available_commands, "update_work_breakdown");
  const manage = findOffer(project.available_commands, "manage_contributors");
  return {
    update,
    breakdown,
    manage,
  };
}

/**
 * What the list of the contributors is written from, to a session the project lets write it: the
 * accounts the server proposes (WF-PRJ-0070), and the list read whole — the one shown, unless it is
 * filtered, without a counter to write from; nothing to any other session.
 */
async function readWritable(
  client: ReturnType<typeof serverClient>,
  projectId: string,
  manage: CommandOffer | undefined,
  shown: ContributorReading,
): Promise<readonly [readonly Suggestion[], ContributorReading | undefined]> {
  if (manage?.is_available !== true) {
    return [[], undefined];
  }
  const path = { project_id: projectId };
  return Promise.all([
    readOrFail("listContributorSuggestions", () =>
      client.GET("/projects/{project_id}/contributors/suggestions", { params: { path } }),
    ),
    shown.lock_version === null
      ? readOrFail("listContributors", () =>
          client.GET("/projects/{project_id}/contributors", { params: { path } }),
        )
      : shown,
  ]);
}

/**
 * What the work breakdown is written from, to a session the project lets write it: the reading the
 * grid shows when it is whole, the one read whole besides when it is filtered — without a counter
 * to write from —; nothing to any other session.
 */
async function readWholeBreakdown(
  client: ReturnType<typeof serverClient>,
  projectId: string,
  offer: CommandOffer | undefined,
  shown: WorkBreakdown,
): Promise<WorkBreakdown | undefined> {
  if (offer?.is_available !== true) {
    return undefined;
  }
  if (shown.lock_version !== null) {
    return shown;
  }
  return readOrFail("getWorkBreakdown", () =>
    client.GET("/projects/{project_id}/work-breakdown", {
      params: { path: { project_id: projectId } },
    }),
  );
}

/**
 * What « Engendrer le planning » is given (WF-PRJ-0030): the revision in progress, as it lists
 * `generate_skeleton`, and the grid of its planning where the generation leads — or, for a project
 * without revision, the generation as the project lists it, which opens the revision first (#1358).
 * Shown to the user who comes from the encart of the project (`start=skeleton`), whatever the offer
 * says, and to any other as long as the offer is available; none when nothing lists the skeleton.
 */
async function readGeneration(read: ProjectReading, fromStart: boolean): Promise<ReactNode> {
  const revision = await readCurrentRevision(read.project);
  const offer =
    revision === undefined
      ? findOffer(read.project.available_commands, "generate_skeleton")
      : findOffer(revision.available_commands, "generate_skeleton");
  if (offer === undefined || !(fromStart || offer.is_available)) {
    return null;
  }
  const planningHref = functionHref(functionOf("planning"), {
    ...read.context,
    revisionId: revision?.revision_id ?? OPENED_REVISION,
    revisionInPath: true,
  });
  return planningHref === undefined ? null : (
    <GeneratePlanning
      key={`${read.project.project_id}:generate`}
      projectId={read.project.project_id}
      revisionId={revision?.revision_id}
      offer={offer}
      planningHref={planningHref}
    />
  );
}

/**
 * A session that does not read the settings of a project (`project_settings.read`) finds the screen
 * as it finds an object that does not exist (WF-ADM-0110, US-3520), before anything is read.
 */
function refuseWithoutSettings(session: Awaited<ReturnType<typeof requestSession>>): void {
  if (session !== undefined && !session.permissions.includes("project_settings.read")) {
    notFound();
  }
}

/** Whether the session may modify the settings of a project, its activity included (US-4180). */
function mayWriteSettings(session: Awaited<ReturnType<typeof requestSession>>): boolean {
  return session?.permissions.includes("project_settings.write") === true;
}

/** Render the settings of a project, its work breakdown, its sub-projects and its contributors. */
export default async function SettingsPage(props: ProjectPageProps) {
  // An address that names no project is not found before anything is asked.
  const address = await projectAddress(props, "settings");
  const [search, session] = await Promise.all([
    props.searchParams.then((asked) => pageSearch(asked)),
    requestSession(),
  ]);
  refuseWithoutSettings(session);
  const grids = session?.display_preferences?.grids ?? undefined;
  const breakdownQuery = readGridQuery<never>(search, [], undefined, BREAKDOWN_ADDRESS);
  const breakdownKinds = readValues(search, BREAKDOWN_KIND_FILTER, BREAKDOWN_KINDS);
  const subprojectQuery = readGridQuery(
    search,
    SUBPROJECT_SORT_COLUMNS,
    grids?.[SUBPROJECT_GRID_KEY]?.sort,
    SUBPROJECT_ADDRESS,
  );
  const actualCosts = readBoolean(search, SUBPROJECT_ACTUAL_COSTS);
  const contributorQuery = readGridQuery(
    search,
    CONTRIBUTOR_SORT_COLUMNS,
    grids?.[CONTRIBUTOR_GRID_KEY]?.sort,
    CONTRIBUTOR_ADDRESS,
  );
  const kinds = readValues(search, CONTRIBUTOR_KINDS, KINDS);
  const active = readBoolean(search, CONTRIBUTOR_ACTIVE);
  const path = { project_id: address.projectId };
  const client = serverClient();
  const [read, breakdown, subprojects, contributors, activities] = await Promise.all([
    readProjectScreen(address),
    readOrFail("getWorkBreakdown", () =>
      client.GET("/projects/{project_id}/work-breakdown", {
        params: {
          path,
          query: {
            ...searched(breakdownQuery),
            ...(breakdownKinds.length === 0 ? {} : { kinds: [...breakdownKinds] }),
          },
        },
      }),
    ),
    readOrFail("listSubprojects", () =>
      client.GET("/projects/{project_id}/subprojects", {
        params: {
          path,
          query: {
            ...asked(subprojectQuery),
            ...(actualCosts === undefined ? {} : { has_actual_costs: actualCosts }),
          },
        },
      }),
    ),
    readOrFail("listContributors", () =>
      client.GET("/projects/{project_id}/contributors", {
        params: {
          path,
          query: {
            ...asked(contributorQuery),
            ...(kinds.length === 0 ? {} : { kinds: [...kinds] }),
            ...(active === undefined ? {} : { is_active: active }),
          },
        },
      }),
    ),
    readActiveActivities(client),
  ]);
  const offers = offersOf(read.project);
  const { update, manage } = offers;
  const [[suggestions, whole], wholeBreakdown, generation] = await Promise.all([
    readWritable(client, address.projectId, manage, contributors),
    readWholeBreakdown(client, address.projectId, offers.breakdown, breakdown),
    readGeneration(read, search.get("start") === "skeleton"),
  ]);
  return (
    // The banner, the searches, the sorts and the filters of the grids compose their changes.
    <PendingAddress>
      <ContextBanner reading={read} />
      <Screen density={FUNCTION_DENSITY.project_settings}>
        <SettingsHeader project={read.project} />
        {/* Keyed by the project: an answer of the server never outlives its project. */}
        <ProjectIdentity
          key={read.project.project_id}
          project={read.project}
          activities={activities}
          changesActivity={mayWriteSettings(session)}
        />
        <WorkBreakdownList
          breakdown={breakdown}
          project={address.projectId}
          kinds={breakdownKinds}
          shown={{
            query: breakdownQuery,
            preferences: grids?.[BREAKDOWN_GRID_KEY] ?? undefined,
          }}
          editing={{
            project: address.projectId,
            offer: offers.breakdown,
            counter: breakdown.lock_version,
            whole: wholeBreakdown,
          }}
        />
        {generation}
        <SubprojectList
          subprojects={subprojects}
          actualCosts={actualCosts}
          editing={{
            project: address.projectId,
            offer: update,
            estimated: estimatedRevision(read.project, session),
          }}
          shown={{
            query: subprojectQuery,
            preferences: grids?.[SUBPROJECT_GRID_KEY] ?? undefined,
          }}
        />
        <ContributorList
          contributors={contributors.items}
          kinds={kinds}
          active={active}
          editing={{
            project: address.projectId,
            label: read.project.label,
            offer: manage,
            counter: contributors.lock_version,
            whole,
            suggestions,
            terminal: isTerminal(read.project),
          }}
          shown={{
            query: contributorQuery,
            preferences: grids?.[CONTRIBUTOR_GRID_KEY] ?? undefined,
          }}
        />
      </Screen>
    </PendingAddress>
  );
}
