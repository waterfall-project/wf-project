// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The indicators of a project (FBS-4.8, US-0240), at the route of their function
 * (`functions.json`): the banner of the reading context (WF-IHM-0020); the indicators FBS-4.8.1 to
 * FBS-4.8.5 as the API computes them for the sub-project the address filters, on the revision of
 * the address — a marked one as its marking kept them (WF-DAT-0040) —, or at the date the address
 * asks, which chooses the revision itself (`getProjectIndicators`, `scope`, `revision_id`,
 * `as_of`), with the evolution of the indices for the same sub-project (`getIndexHistory`, `scope`,
 * WF-IND-0130); the tracking of the milestones (`getMilestoneTracking`, WF-IND-0090); the
 * cumulative costs for the same sub-project, on the same revision or at the same date, shifted by
 * the payment delays when the address asks it (`getCostCurve`, `scope`, `payment_delays`,
 * WF-IND-0100), and the curves of earned value for the same sub-project too
 * (`getEarnedValueCurves`, WF-IND-0110) — each of the three exported as
 * a PNG image that names the project, the revision of its calculation and its date (WF-IHM-0130).
 *
 * When a date `as_of` computes the indicators on another revision than the one the address names,
 * the banner names the revision of the calculation (#363). The evolution of the indices — the
 * curve and its table — is read with the earned value curves, for that same revision and date; only
 * the marks of the marked revisions (`getIndexHistory`) are read up to the current day, on the
 * revision under way, which the head of the screen says when it is another one. The sub-project the
 * address filters — the one the banner shows (WF-IHM-0020) — restricts what the API reads for it
 * (`scope`, WF-IND-0020): the indicators, the evolution of the indices, the cumulative costs and
 * the curves of earned value. The tracking of the milestones is computed for the project alone: it
 * follows milestones, which a sub-project does not have (WF-IND-0020); the banner says so on its
 * chip, and the tracking that it covers the whole project.
 *
 * The indicators of a project are computed from the state In progress only (WF-IND-0010): before,
 * the API refuses them (409, `STATE_FORBIDS_OPERATION`), and the screen says so rather than coming
 * down, the cumulative curves left unasked; so too of a
 * sub-project the project does not have (422, `UNKNOWN_SUBPROJECT` on `/query/scope`), never read
 * as figures of nothing. A curve with nothing to draw says so rather than drawing a zero. Any other
 * answer follows the rule of the reads (`readOrFail`): the screen never shows a figure it did not
 * read, and computes none.
 */
import { Info, TriangleAlert } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import {
  type Problem,
  readOrFail,
  readOrRefused,
  readUnlessRefused,
  refusalOf,
} from "@/api/problem";
import { requestCurrency } from "@/currency/request";
import { serverClient } from "@/api/server";
import {
  type ComputedRevision,
  ContextBanner,
  type Restrictions,
  useSubprojectName,
} from "@/components/context/context-banner";
import {
  type ContextFilter,
  type ProjectReading,
  readProjectContext,
} from "@/components/context/reading";
import {
  CostCurveSection,
  EarnedValueSection,
  MilestoneSection,
  PAYMENT_DELAYS,
  type ScreenAddress,
} from "@/components/indicators/indicator-sections";
import { drawnMarks } from "@/components/indicators/index-marks";
import type { MilestoneTracking } from "@/components/indicators/milestone-chart";
import { ProjectIndicatorCards } from "@/components/indicators/project-indicators";
import { FUNCTION_DENSITY, FUNCTION_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { startReading } from "@/components/start-reading";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { PageSearchParams } from "@/navigation/context";

import { screenMetadata } from "../../../../../title";
import { type GridAddress, gridAddress } from "../grid-screen";
import type { RevisionParams } from "../page";

/** Title the tab with the function, and with the project. */
export async function generateMetadata({
  params,
}: {
  params: Promise<RevisionParams>;
}): Promise<Metadata> {
  const { projectId } = await params;
  return screenMetadata("functions.projectIndicators", projectId);
}

/**
 * The sub-project the screen filters restricts every figure of it but the tracking of the
 * milestones, computed for the project alone (WF-IND-0020).
 */
const RESTRICTS: Restrictions = { subproject_id: "exceptMilestones" };

/** The filter of a sub-project. */
type SubprojectFilter = Extract<ContextFilter, { name: "subproject_id" }>;

/** The sub-project the reading filters, if any. */
function subprojectFilter(reading: ProjectReading): SubprojectFilter | undefined {
  return reading.filters.find(
    (filter): filter is SubprojectFilter => filter.name === "subproject_id",
  );
}

/**
 * The refusals of the indicators the screen says rather than coming down: a project not yet in
 * progress (409, WF-IND-0010), and a sub-project the project does not have (422, `/query/scope`).
 */
const REFUSED = [
  { status: 409, code: "STATE_FORBIDS_OPERATION" },
  { status: 422, code: "VALIDATION_FAILED" },
] as const;

/** Why the screen reads no indicator: the key of what it says in the catalogue. */
type IndicatorsRefusal = "notInProgress" | "unknownScope";

/**
 * Why the API refused the indicators: a project not yet in progress, or a sub-project it does not
 * have; any other refusal of a parameter is the screen's fault, thrown as an unexpected answer.
 */
function indicatorsRefusal(status: number, problem: Problem): IndicatorsRefusal {
  if (status === 409) {
    return "notInProgress";
  }
  const scope = (problem.fields ?? []).some(
    (field) => field.pointer === "/query/scope" && field.code === "UNKNOWN_SUBPROJECT",
  );
  if (!scope) {
    throw refusalOf("getProjectIndicators", status, problem);
  }
  return "unknownScope";
}

/**
 * The indicators of the project for the sub-project the address filters, on its revision or at the
 * date it asks — the API refuses both together —, the evolution of its indices for the same
 * sub-project, asked with them (US-5430), and its cumulative curves — the costs and the earned
 * value for the same sub-project, on the same revision or at the same date, the costs shifted by
 * the payment delays when the address asks it —; or why the API refused the indicators — a project
 * not yet in progress, a sub-project it does not have —, the curves left unasked and the evolution,
 * refused as they are, left unsaid: whatever the indicators are refused for prevails over its own
 * answer.
 */
async function readIndicators({ revision, context, address }: GridAddress) {
  const client = serverClient();
  const path = { project_id: revision.projectId };
  const scope = context.parameters.get("subproject_id");
  const asOf = context.parameters.get("as_of");
  const dated = asOf === null ? { revision_id: revision.revisionId } : { as_of: asOf };
  const scoped = scope === null ? {} : { scope };
  const query = { ...scoped, ...dated };
  // The two longest reads of the screen, which share nothing worth waiting for (US-5430).
  const evolution = startReading(
    readOrFail("getIndexHistory", () =>
      client.GET("/projects/{project_id}/indicators/index-history", {
        params: { path, query: scoped },
      }),
    ),
  );
  const read = await readOrRefused("getProjectIndicators", REFUSED, () =>
    client.GET("/projects/{project_id}/indicators", { params: { path, query } }),
  );
  if (read.kind === "refused") {
    return { refused: indicatorsRefusal(read.refusal.status, read.problem) } as const;
  }
  const indicators = read.data;
  const delays = address.get(PAYMENT_DELAYS) === "true" ? { payment_delays: true } : {};
  const [history, costs, earnedValue] = await Promise.all([
    evolution,
    readOrFail("getCostCurve", () =>
      client.GET("/projects/{project_id}/indicators/cost-curve", {
        params: { path, query: { ...query, ...delays } },
      }),
    ),
    readOrFail("getEarnedValueCurves", () =>
      client.GET("/projects/{project_id}/indicators/earned-value-curves", {
        params: { path, query },
      }),
    ),
  ]);
  return { indicators, history, costs, earnedValue };
}

/**
 * The tracking of the milestones for the project alone — a sub-project has no milestones
 * (WF-IND-0020) —, or nothing before the state In progress: like the indicators, the API refuses it
 * then (409, `STATE_FORBIDS_OPERATION`, WF-IND-0010), and the screen says the state of the project
 * through the indicators it does not have, with no chart of the milestones.
 */
async function readMilestones({ revision }: GridAddress) {
  return readUnlessRefused(
    "getMilestoneTracking",
    [{ status: 409, code: "STATE_FORBIDS_OPERATION" }],
    () =>
      serverClient().GET("/projects/{project_id}/indicators/milestone-tracking", {
        params: { path: { project_id: revision.projectId } },
      }),
  );
}

/** The figures of the screen: the indicators, the evolution of the indices, the curves. */
type Figures = Exclude<Awaited<ReturnType<typeof readIndicators>>, { readonly refused: unknown }>;

/**
 * What the screen says when the API does not compute the indicators: not yet, the project not in
 * progress; or not for the sub-project the address names, which the project does not have.
 */
function IndicatorsRefused({ reason }: { readonly reason: IndicatorsRefusal }) {
  const t = useTranslations(`projectIndicators.${reason}`);
  return (
    <Alert>
      <TriangleAlert aria-hidden="true" />
      <AlertTitle>{t("title")}</AlertTitle>
      <AlertDescription>{t("explanation")}</AlertDescription>
    </Alert>
  );
}

/** The cards of the indicators and the evolution of their indices, or why the API computes none. */
function IndicatorsOrWhy({
  read,
  currency,
  reading,
  nameOf,
}: {
  readonly reading: ProjectReading;
  readonly nameOf: RevisionName;
  readonly read: Awaited<ReturnType<typeof readIndicators>>;
  readonly currency: string | undefined;
}) {
  const provenance = useProvenanceOf(reading, nameOf);
  return "refused" in read ? (
    <IndicatorsRefused reason={read.refused} />
  ) : (
    <ProjectIndicatorCards
      indicators={read.indicators}
      history={read.history}
      curves={read.earnedValue}
      currency={currency}
      provenance={provenance(read.earnedValue.context.revision_id, true)}
    />
  );
}

/** A revision of the project, as the API reads it. */
type Revision = components["schemas"]["Revision"];

/**
 * The revisions the figures and the charts are computed on, when it is not the revision of the
 * address: the marks of the marked revisions, read today on the revision under way, and the
 * figures of the last marked revision before the date `as_of` asks; an exported chart names its
 * revision. Each is read once by its identifier
 * (`getRevision`), only then, for its version name; one the API does not find is said unnamed,
 * never left out, and the screen stays. Any other answer follows the rule of the reads.
 */
async function readRevisionsOf(
  projectId: string,
  shown: string | undefined,
  ids: readonly string[],
): Promise<ReadonlyMap<string, Revision | undefined>> {
  const elsewhere = [...new Set(ids)].filter((id) => id !== shown);
  const client = serverClient();
  const read = await Promise.all(
    elsewhere.map((id) =>
      readUnlessRefused("getRevision", [{ status: 404 }], () =>
        client.GET("/projects/{project_id}/revisions/{revision_id}", {
          params: { path: { project_id: projectId, revision_id: id } },
        }),
      ),
    ),
  );
  return new Map(elsewhere.map((id, index) => [id, read[index]]));
}

/**
 * What the screen says, at its head, when the marks of the marked revisions are read on another
 * revision than the indicators — always today, on the revision under way —: never in silence
 * (WF-IHM-0020). The revision of the indicators is the one the banner names: the revision of the
 * address, or the revision of the calculation a date `as_of` chose (`computedOn`, #363).
 */
function ComputedElsewhere({ history }: { readonly history: Revision | undefined }) {
  const t = useTranslations();
  const revision =
    history === undefined
      ? t("contextBanner.unnamedRevision")
      : (history.version_name ?? t("contextBanner.currentRevision"));
  return (
    <Alert>
      <Info aria-hidden="true" />
      <AlertTitle>{t("projectIndicators.elsewhere.title")}</AlertTitle>
      <AlertDescription>
        <p>{t("projectIndicators.elsewhere.history", { revision })}</p>
      </AlertDescription>
    </Alert>
  );
}

/** The name of a revision: its version name, the revision under way, or unnamed. */
function useRevisionLabel() {
  const t = useTranslations();
  return (name: string | null | undefined) =>
    name === undefined
      ? t("contextBanner.unnamedRevision")
      : (name ?? t("contextBanner.currentRevision"));
}

/** The parameters of the address as Next hands them, the first value of each. */
function parametersOf(search: PageSearchParams): ScreenAddress["parameters"] {
  return Object.entries(search).flatMap(([name, value]) => {
    const first = typeof value === "string" ? value : value?.[0];
    return first === undefined ? [] : [[name, first] as const];
  });
}

/** The version name of a revision: `null` for the one under way, `undefined` when unnamed. */
type RevisionName = (revisionId: string) => string | null | undefined;

/**
 * What the image of a chart says of where it comes from: the project, the revision it is computed
 * on and, under a filtered sub-project, whether the chart is restricted to it — the tracking of the
 * milestones has no sub-project.
 */
function useProvenanceOf(reading: ProjectReading, nameOf: RevisionName) {
  const t = useTranslations("projectIndicators.provenance");
  const label = useRevisionLabel();
  const subprojectName = useSubprojectName();
  const { project } = reading;
  const filtered = subprojectFilter(reading);
  return (revisionId: string, restricted: boolean) => ({
    project: project.label,
    code: project.code ?? project.project_id,
    revision: label(nameOf(revisionId)),
    ...(filtered === undefined
      ? {}
      : {
          detail: restricted
            ? t("subproject", { subproject: subprojectName(filtered.value, filtered.subproject) })
            : t("wholeProject"),
        }),
  });
}

/**
 * What the screen shows below the cards of the indicators, each chart with its provenance: the
 * curves of earned value, the cumulative costs, then the tracking of the milestones (US-4680).
 */
function Sections({
  reading,
  figures,
  milestones,
  address,
  nameOf,
}: {
  readonly reading: ProjectReading;
  readonly figures: Figures | undefined;
  readonly milestones: MilestoneTracking | undefined;
  readonly address: ScreenAddress;
  readonly nameOf: RevisionName;
}) {
  const provenance = useProvenanceOf(reading, nameOf);
  const filtered = subprojectFilter(reading);
  return (
    <>
      {figures === undefined ? null : (
        <>
          <EarnedValueSection
            curves={figures.earnedValue}
            provenance={provenance(figures.earnedValue.context.revision_id, true)}
          />
          <CostCurveSection
            curves={figures.costs}
            address={address}
            provenance={provenance(figures.costs.context.revision_id, true)}
          />
        </>
      )}
      {milestones === undefined ? null : (
        <MilestoneSection
          tracking={milestones}
          provenance={provenance(milestones.context.revision_id, false)}
          wholeProject={filtered !== undefined}
        />
      )}
    </>
  );
}

/** The header of the screen: the name and the icon of the function. */
function IndicatorsHeader() {
  const t = useTranslations();
  return (
    <PageHeader title={t("functions.projectIndicators")} icon={FUNCTION_ICONS.project_indicators} />
  );
}

/** The revisions the charts are computed on: the milestones, when tracked, and the curves. */
function chartedRevisions(milestones: MilestoneTracking | undefined, figures: Figures | undefined) {
  return [
    ...(milestones === undefined ? [] : [milestones.context.revision_id]),
    ...(figures === undefined
      ? []
      : [figures.costs.context.revision_id, figures.earnedValue.context.revision_id]),
  ];
}

/**
 * Whether the screen says its marks read on another revision: they are, and at least one is drawn
 * — the notice would else speak of marks absent from the screen (#6717).
 */
function marksReadElsewhere(
  figures: Figures | undefined,
  shown: string | undefined,
): string | undefined {
  if (figures === undefined) return undefined;
  const { revision_id: on } = figures.history.context;
  return on !== shown && drawnMarks(figures.earnedValue, figures.history).length > 0
    ? on
    : undefined;
}

/** Render the indicators of a project, its curves and its milestones. */
export default async function IndicatorsPage({
  params,
  searchParams,
}: {
  params: Promise<RevisionParams>;
  searchParams: Promise<PageSearchParams>;
}) {
  const [revision, search] = await Promise.all([params, searchParams]);
  const at = gridAddress(revision, search, "indicators");
  const [reading, read, milestones, currency] = await Promise.all([
    readProjectContext(at.pathname, at.context, ["subproject_id", "as_of"]),
    readIndicators(at),
    readMilestones(at),
    requestCurrency(),
  ]);
  const figures = "refused" in read ? undefined : read;
  if (reading === "not_found") {
    notFound();
  }
  const shown = reading.revision;
  const computedOn = figures?.indicators.context.revision_id;
  const history = figures?.history.context.revision_id;
  const charted = chartedRevisions(milestones, figures);
  const named = await readRevisionsOf(revision.projectId, shown?.revision_id, [
    ...(computedOn === undefined ? [] : [computedOn]),
    ...(history === undefined ? [] : [history]),
    ...charted,
  ]);
  // The revision shown is not read again: the marks read on it name it too (FCO-07).
  const revisionOf = (id: string) => (id === shown?.revision_id ? shown : named.get(id));
  const nameOf: RevisionName = (id) =>
    id === shown?.revision_id ? shown.version_name : named.get(id)?.version_name;
  // The banner names the revision the indicators are computed on when it is not the one shown;
  // the marks of the marked revisions, read on their own, are said at the head of the screen.
  const indicatorsOn: ComputedRevision | undefined =
    computedOn === undefined
      ? undefined
      : { revisionId: computedOn, versionName: nameOf(computedOn) };
  const elsewhere = marksReadElsewhere(figures, computedOn ?? shown?.revision_id);
  return (
    <>
      <ContextBanner reading={reading} computedOn={indicatorsOn} restricts={RESTRICTS} />
      <Screen density={FUNCTION_DENSITY.project_indicators}>
        <IndicatorsHeader />
        {elsewhere === undefined ? null : <ComputedElsewhere history={revisionOf(elsewhere)} />}
        <IndicatorsOrWhy read={read} currency={currency} reading={reading} nameOf={nameOf} />
        <Sections
          reading={reading}
          figures={figures}
          milestones={milestones}
          address={{ pathname: at.pathname, parameters: parametersOf(search) }}
          nameOf={nameOf}
        />
      </Screen>
    </>
  );
}
