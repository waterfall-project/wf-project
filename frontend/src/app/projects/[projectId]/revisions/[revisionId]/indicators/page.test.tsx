// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SignedOut, UnexpectedAnswer } from "@/api/problem";
import type { ChartProvenance } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import type { components } from "@/api/generated/schema";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
} from "@/test/fixtures";

import IndicatorsPage, { generateMetadata } from "./page";
import { text } from "@/test/markup";

const server = vi.hoisted(
  (): { answers: FakeAnswers; clients: FakeClient[]; timing: FakeTiming } => ({
    answers: {},
    clients: [],
    timing: {},
  }),
);

// One client for the whole of a page, made at its first call: a sequence of answers to a route
// answers the calls of the page in turn, whichever read makes them.
vi.mock("@/api/server", () => ({
  serverClient: () => {
    const made = server.clients.at(-1);
    if (made !== undefined) {
      return made;
    }
    const client = fakeClient(server.answers, server.timing);
    server.clients.push(client);
    return client;
  },
}));
// The charts render as they would, and keep the provenance their exported image names.
const exported = vi.hoisted((): { charts: [string, ChartProvenance][] } => ({ charts: [] }));
// The marks the evolution draws: those of the example, or none. The contract has no example of
// a history without a mark to draw, so `drawnMarks` is emptied here: this case proves only that
// the notice of marks read elsewhere is gone when `drawnMarks` is empty (it is tried apart).
const marks = vi.hoisted(() => ({ none: false }));
vi.mock("@/components/indicators/index-marks", async (original) => {
  const actual = await original<typeof import("@/components/indicators/index-marks")>();
  return {
    ...actual,
    drawnMarks: (...args: Parameters<typeof actual.drawnMarks>) =>
      marks.none ? [] : actual.drawnMarks(...args),
  };
});
vi.mock("@/components/indicators/curve-series-chart", async (original) => {
  const actual = await original<typeof import("@/components/indicators/curve-series-chart")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    CurveSeriesChart: (props: Parameters<typeof actual.CurveSeriesChart>[0]) => {
      exported.charts.push([props.file, props.provenance]);
      return createElement(actual.CurveSeriesChart, props);
    },
  };
});
vi.mock("@/components/indicators/index-chart", async (original) => {
  const actual = await original<typeof import("@/components/indicators/index-chart")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    IndexChart: (props: Parameters<typeof actual.IndexChart>[0]) => {
      exported.charts.push([props.kind, props.provenance]);
      return createElement(actual.IndexChart, props);
    },
  };
});
vi.mock("@/components/indicators/milestone-chart", async (original) => {
  const actual = await original<typeof import("@/components/indicators/milestone-chart")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    MilestoneChart: (props: Parameters<typeof actual.MilestoneChart>[0]) => {
      exported.charts.push(["milestones", props.provenance]);
      return createElement(actual.MilestoneChart, props);
    },
  };
});
// The links that lift a filter of the banner read the address they go on from.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/projects/p/revisions/r/indicators",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const REVISION_ROUTE = "GET /projects/{project_id}/revisions/{revision_id}";
const MARKED = "01926f3a-7c00-7000-8000-000000000101";
const OFFER = "01926f3a-7c00-7000-8000-000000000100";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const SCREEN = `/projects/${PROJECT}/revisions/${REVISION}/indicators`;
type Indicators = components["schemas"]["ProjectIndicators"];
type Curves = components["schemas"]["CurveSeries"];
const NOT_FOUND = { problem: { code: "NOT_FOUND", status: 404 } } as const;

/** Render in English, as the shell hands its texts to a screen. */
function html(page: ReactNode): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {page}
    </NextIntlClientProvider>,
  );
}

/** What Next hands the screen of the indicators, at the query given, in the revision given. */
function at(search: Record<string, string> = {}, revisionId = REVISION) {
  return {
    params: Promise.resolve({ projectId: PROJECT, revisionId }),
    searchParams: Promise.resolve(search),
  };
}

/** The paths of the calls of a route, in their order. */
function pathsOf(route: string): string[] {
  return server.clients
    .flatMap((client) => client.calls)
    .filter((call) => call.route === route)
    .map((call) => call.path);
}

/** Hold the answers of a route until they are let go. */
function heldRoute(late: string): { timing: FakeTiming; release: () => void } {
  const { until, release } = held();
  return { timing: { hold: (route) => (route === late ? until : undefined) }, release };
}

/** The query of the call of a route, as the client serialized it. */
function queryOf(route: string): Record<string, string> | undefined {
  const call = server.clients.flatMap((client) => client.calls).find((c) => c.route === route);
  return call === undefined ? undefined : Object.fromEntries(call.query);
}

beforeEach(() => {
  marks.none = false;
  server.timing = {};
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /reference/settings": "reference_settings",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/indicators": "project_indicators",
    "GET /projects/{project_id}/indicators/index-history": "index_history",
    "GET /projects/{project_id}/indicators/milestone-tracking": "milestone_tracking",
    "GET /projects/{project_id}/indicators/cost-curve": "cost_curve",
    "GET /projects/{project_id}/indicators/earned-value-curves": "earned_value_curves",
  };
});

describe("the screen of the indicators of a project", () => {
  it("names its function in the tab, with the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toMatch(/^Project indicators/);
  });

  it("shows its reading context above one card for each indicator FBS-4.8.1 to FBS-4.8.5", async () => {
    const page = html(await IndicatorsPage(at()));
    expect(page).toContain('<section aria-label="Reading context"');
    expect(page).toMatch(
      /<h1[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Project indicators<\/h1>/,
    );
    const headings = [...page.matchAll(/<h2[^>]*>(.*?)<\/h2>/g)].map((m) => m[1]);
    expect(headings).toEqual([
      "Financial progress",
      "Projection at completion",
      "Physical progress",
      "Cost performance index (CPI)",
      "Schedule performance index (SPI)",
      "Earned value curves",
      "Cumulative costs",
      "Milestone tracking",
    ]);
  });

  it("lays the cards out in the order they are read: the financial figures and the projections in half width, the physical progress across the width on one line, the indices side by side, then the curves and the milestones [WF-IHM-0140-A]", async () => {
    const page = html(await IndicatorsPage(at()));
    const regions = [...page.matchAll(/<div[^>]*role="region" aria-label="([^"]*)"([^>]*)>/g)];
    expect(regions.map((m) => m[1])).toEqual([
      "Financial progress",
      "Projection at completion",
      "Physical progress",
      "Cost performance index (CPI)",
      "Schedule performance index (SPI)",
    ]);
    // Only the physical progress takes the two columns of the grid; its figures are one flex row.
    const wide = regions.filter((m) => m[0].includes("lg:col-span-2")).map((m) => m[1]);
    expect(wide).toEqual(["Physical progress"]);
    expect(page).toMatch(/<dl class="flex flex-wrap[^"]*"><div[^>]*><dt[^>]*>Earned value/);
    // The cards stack in this order in a narrow window: one column, the same sequence.
    expect(page).toMatch(/<div class="grid grid-cols-1 gap-6 lg:grid-cols-2">/);
  });

  it("gives the card of each chart a help button in its header, named after the chart [WF-IHM-0140-A]", async () => {
    const page = html(await IndicatorsPage(at()));
    const names = [...page.matchAll(/<span class="sr-only">(Help for the chart: [^<]*)</g)];
    expect(names.map((m) => m[1])).toEqual([
      "Help for the chart: Cost performance index (CPI)",
      "Help for the chart: Schedule performance index (SPI)",
      "Help for the chart: Earned value curves",
      "Help for the chart: Cumulative costs",
      "Help for the chart: Milestone tracking",
    ]);
  });

  it("gives each indicator the date it is computed at [WF-IHM-0020-A]", async () => {
    const page = text(html(await IndicatorsPage(at())));
    // One date under the title of each of the five cards, which holds the date of the values in
    // it, one under the caption of each evolution of an index, and one under the caption of each
    // chart below: the milestones, the cumulative costs, the earned value.
    expect(page.match(/Computed on/g)).toHaveLength(5 + 2 + 3);
    expect(page).toContain(
      "Financial progress Computed on Financial progress 2.05% Budget consumption 2.06% Actual cost",
    );
    expect(page).toContain("Evolution of the cost index Export as PNG Computed on");
    expect(page).toContain("Evolution of the schedule index Export as PNG Computed on");
  });

  it("shows the amounts as the API gives them, nothing summed nor divided", async () => {
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain(
      "Actual cost €1,446,508.58 Remaining to commit €69,226,636.25 Reference budget €70,316,396.56",
    );
    expect(page).toContain(
      "At budget €70,269,550.95 -€46,845.61 Project manager’s €70,673,144.83 €356,748.27",
    );
    expect(page).toContain(
      "Schedule variance -€228,231.40 Earned value €1,493,354.19 Planned value €1,721,585.59",
    );
  });

  it("says an index the API cannot compute not computable, with its reason, never zero", async () => {
    // The indicators the reference kept at its marking, before any actual cost.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain("Cost index Not computable No actual cost at the calculation date.");
    expect(page).toContain(
      "Projection at the observed rate Not computable No actual cost at the calculation date.",
    );
  });

  it("shows the zone of an index by the one signal [WF-IHM-0070-A]", async () => {
    const page = html(await IndicatorsPage(at()));
    const schedule = page.slice(
      page.indexOf("Schedule performance index"),
      page.indexOf("Evolution of the schedule index"),
    );
    // The drawn tasks under way have planned value and no earned value yet: the schedule index of
    // the whole structure is in watch (EP-14/L45a).
    expect(text(schedule)).toContain("Schedule index 0.8674 Watch Schedule variance");
    expect(schedule).toMatch(
      /class="[^"]*text-signal-watch[^"]*"><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg><span>Watch<\/span>/,
    );
  });

  it("shows no zone where the API gives none [WF-IHM-0070-A]", async () => {
    // The indicators the reference kept: an index not computable has no zone.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const page = html(await IndicatorsPage(at()));
    const cost = page.slice(
      page.indexOf("Cost performance index"),
      page.indexOf("Schedule performance index"),
    );
    expect(cost.slice(0, cost.indexOf("Evolution"))).not.toContain("text-signal-");
  });

  it("shows the sub-project and the date its indicators are read for as chips, each with a link that lifts it [WF-IHM-0020-A]", async () => {
    // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres : the screen reads its
    // indicators for both, and its banner shows both (#302).
    const page = html(await IndicatorsPage(at({ subproject_id: SUBPROJECT, as_of: "2026-05-31" })));
    const banner = page.slice(0, page.indexOf("</section>"));
    expect(text(banner)).toContain(
      "Subproject: PRJ-001/SP-CMD — Poste de commande, except the milestone tracking Calculation date: 31 May 2026",
    );
    // The address each link leads to is the client's, from the address shown
    // (`context-banner.dom.test.tsx`).
    expect(
      [...banner.matchAll(/aria-label="(Remove the filter [^"]*)"/g)].map((m) => m[1]),
    ).toEqual([
      "Remove the filter “Subproject: PRJ-001/SP-CMD — Poste de commande, except the milestone tracking”",
      "Remove the filter “Calculation date: 31 May 2026”",
    ]);
  });

  it("reads the evolution of the indices and the cumulative costs for the sub-project the banner shows, and says the tracking of the milestones covers the whole project [WF-IHM-0020-A]", async () => {
    // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres : every figure the API
    // computes for a sub-project is read for the one the banner shows (`scope`, WF-IND-0020); the
    // time/time diagram, computed for the project alone — it follows milestones, which a
    // sub-project does not have —, says so where it stands.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/index-history": "index_history_subproject",
      "GET /projects/{project_id}/indicators/cost-curve": "cost_curve_subproject",
    };
    const page = html(await IndicatorsPage(at({ subproject_id: SUBPROJECT })));
    expect(queryOf("GET /projects/{project_id}/indicators/index-history")).toEqual({
      scope: SUBPROJECT,
    });
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toEqual({
      revision_id: REVISION,
      scope: SUBPROJECT,
    });
    expect(queryOf("GET /projects/{project_id}/indicators/earned-value-curves")).toEqual({
      revision_id: REVISION,
      scope: SUBPROJECT,
    });
    expect(queryOf("GET /projects/{project_id}/indicators/milestone-tracking")).toEqual({});
    const said = text(page);
    // The marks of each index are those of the one scope the API gives: the sub-project, which
    // names the table of the evolution.
    expect(said.match(/Poste de commande Date Index Zone/g)).toHaveLength(2);
    expect(said).not.toContain("Whole project Date Index Zone");
    expect(said.match(/covers the whole project/g)).toHaveLength(1);
    expect(said).toMatch(
      /Milestone tracking This tracking covers the whole project: it follows milestones, which a subproject does not have\./,
    );
    // No sub-project filtered, nothing said, every scope of the evolution read.
    server.clients = [];
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/index-history": "index_history",
      "GET /projects/{project_id}/indicators/cost-curve": "cost_curve",
    };
    expect(text(html(await IndicatorsPage(at())))).not.toContain("covers the whole project");
    expect(queryOf("GET /projects/{project_id}/indicators/index-history")).toEqual({});
  });

  it("asks the indicators for the sub-project and the date the address filters, the evolution of the indices dated by the calculation of its curves [WF-IHM-0020-A]", async () => {
    const page = html(await IndicatorsPage(at({ subproject_id: SUBPROJECT, as_of: "2026-02-01" })));
    expect(queryOf("GET /projects/{project_id}/indicators")).toEqual({
      scope: SUBPROJECT,
      as_of: "2026-02-01",
    });
    // The marks run to the current day whatever the address asks: they take no date, but the
    // sub-project. The curve of the indices is read with the earned value curves, and says their
    // date of calculation beside that of the indicators.
    expect(queryOf("GET /projects/{project_id}/indicators/index-history")).toEqual({
      scope: SUBPROJECT,
    });
    const dated = (heading: string) => {
      const from = page.indexOf(heading);
      return /Computed on <time dateTime="([^"]+)">/.exec(page.slice(from))?.[1];
    };
    expect(dated("Cost performance index")).toBe(
      (example("project_indicators") as Indicators).context.computed_at,
    );
    expect(dated("Evolution of the cost index")).toBe(
      (example("earned_value_curves") as Curves).context.computed_at,
    );
    server.clients = [];
    await IndicatorsPage(at());
    expect(queryOf("GET /projects/{project_id}/indicators")).toEqual({ revision_id: REVISION });
  });

  it("draws the evolution of each index with the values of each point", async () => {
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain("Evolution of the cost index");
    expect(page).toContain("Evolution of the schedule index");
    // The curve of each index is that of the scope read, with a row a month.
    expect(page.match(/Whole project Date Index Zone/g)).toHaveLength(2);
  });

  it("reads the earned value curves once for the evolution of the indices and for the curves, both the same answer [US-4700]", async () => {
    await IndicatorsPage(at());
    // One read for the curves of the screen: the indices of each month come with them, the
    // revision, the date and the sub-project of the reading.
    expect(pathsOf("GET /projects/{project_id}/indicators/earned-value-curves")).toHaveLength(1);
  });

  it("names the revision under way, not unnamed, in the notice of the marks read on another revision, when a date reads the indicators on a marked one [US-4130]", async () => {
    // The revision shown is the one under way, the date reads the indicators on the last marked
    // revision before it: the marks are read on the revision shown, which has no version
    // name and which the screen does not read again (FCO-07).
    server.answers = {
      ...server.answers,
      [REVISION_ROUTE]: ["revision", "revision_marked"],
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const page = text(html(await IndicatorsPage(at({ as_of: "2026-03-16" }))));
    expect(page).toContain(
      "The marks of the marked revisions are read at the current day, on the revision “Current revision”, not on the one of the indicators;",
    );
    expect(page).not.toContain("“unnamed”");
  });

  it("names the marked revisions of a project without a revision under way in the table of the marks, and draws no point of the day [WF-IND-0130-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": "project_indicators_without_current_revision",
      "GET /projects/{project_id}/indicators/index-history":
        "index_history_without_current_revision",
    };
    const page = text(html(await IndicatorsPage(at())));
    expect(page.match(/Marked revisions No\. Revision Date Index Zone 1 Référence/g)).toHaveLength(
      2,
    );
    expect(page).not.toContain("At the current day");
    expect(page).not.toContain("Current revision Date");
  });

  it("reads the indicators and the curves of a marked revision, as its marking kept them, and says only the marks read on the revision under way [WF-IHM-0020-A]", async () => {
    // The reference, marked, is read: its indicators and its curves — the evolution of the indices
    // with them — are its own; the marks of the marked revisions are read today, on the revision
    // under way, which the screen reads then by its identifier.
    server.answers = {
      ...server.answers,
      [REVISION_ROUTE]: ["revision_marked", "revision"],
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const markup = html(await IndicatorsPage(at({}, MARKED)));
    const page = text(markup);
    for (const route of ["", "/cost-curve", "/earned-value-curves"]) {
      expect(queryOf(`GET /projects/{project_id}/indicators${route}`)).toEqual({
        revision_id: MARKED,
      });
    }
    expect(page).toContain(
      "Project indicators Help Computed on another revision The marks of the marked revisions are read at the current day, on the revision “Current revision”, not on the one of the indicators; the curve of the indices follows the revision and the date of the indicators. Financial progress",
    );
    // The evolution of the indices is not said computed elsewhere: its curve carries its own note
    // of calculation, that of the curves it is read from (`curves.context`).
    expect(page).not.toContain("The evolution of the indices is computed on");
    const from = markup.indexOf("Evolution of the cost index");
    expect(/Computed on <time dateTime="([^"]+)">/.exec(markup.slice(from))?.[1]).toBe(
      (example("earned_value_curves") as Curves).context.computed_at,
    );
    // The indicators are those of the revision shown: the banner names no other revision.
    expect(page).not.toContain("Revision of the calculation");
    expect(page).toMatch(/Revision Référence/);
    expect(pathsOf(REVISION_ROUTE)).toEqual([
      `/projects/${PROJECT}/revisions/${MARKED}`,
      `/projects/${PROJECT}/revisions/${REVISION}`,
    ]);
  });

  it("names in its banner the revision the indicators of a date are computed on, read once, and no other at its head when the evolution of the indices shares it [WF-IHM-0020-A]", async () => {
    // A date chooses the revision itself: the API computes on the revision under way, which the
    // screen reads once, though the indicators and the evolution of the indices both name it. The
    // banner names the revision of the calculation, not the one of the address alone (#363).
    server.answers = { ...server.answers, [REVISION_ROUTE]: ["revision_marked", "revision"] };
    const page = text(html(await IndicatorsPage(at({ as_of: "2026-03-16" }, MARKED))));
    // The date alone chooses the revision, of the indicators as of the curves: never with it.
    for (const route of ["", "/cost-curve", "/earned-value-curves"]) {
      expect(queryOf(`GET /projects/{project_id}/indicators${route}`)).toEqual({
        as_of: "2026-03-16",
      });
    }
    expect(page).toContain(
      "Revision Référence read only reference Revision of the calculation Current revision",
    );
    // The marks are read on the revision of the indicators, which the banner names: the head of the
    // screen says nothing that would contradict it.
    expect(page).not.toContain("Computed on another revision");
    expect(pathsOf(REVISION_ROUTE)).toHaveLength(2);
  });

  it("says unnamed a revision of the calculation the API does not find, and stays [WF-IHM-0020-A]", async () => {
    server.answers = {
      ...server.answers,
      [REVISION_ROUTE]: ["revision_marked", NOT_FOUND],
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const page = text(html(await IndicatorsPage(at({}, MARKED))));
    expect(page).toContain(
      "The marks of the marked revisions are read at the current day, on the revision “unnamed”, not on the one of the indicators; the curve of the indices follows the revision and the date of the indicators. Financial progress",
    );
  });

  it("says the marks read on another revision only when a mark is drawn, and keeps silent when none is [WF-IHM-0020-A][US-4700]", async () => {
    server.answers = {
      ...server.answers,
      [REVISION_ROUTE]: ["revision_marked", "revision"],
      "GET /projects/{project_id}/indicators": "project_indicators_marked",
    };
    const notice = "The marks of the marked revisions are read at the current day";
    // With a mark on the axis, that of the example: the notice.
    expect(text(html(await IndicatorsPage(at({}, MARKED))))).toContain(notice);
    // Without one drawn (no revision marked, or all off the axis: `drawnMarks`, tried apart in
    // `index-marks.test.ts`): the notice would speak of marks absent from the screen.
    marks.none = true;
    server.clients = [];
    const page = text(html(await IndicatorsPage(at({}, MARKED))));
    expect(page).not.toContain(notice);
    expect(page).not.toContain("Computed on another revision");
  });

  it("says nothing of another revision when its figures are computed on its own, nor reads the revisions", async () => {
    const page = text(html(await IndicatorsPage(at())));
    expect(page).not.toContain("Computed on another revision");
    expect(pathsOf(REVISION_ROUTE)).toEqual([`/projects/${PROJECT}/revisions/${REVISION}`]);
  });

  it("says the indicators unavailable before the state In progress, the rest of the screen shown [WF-IND-0010-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": {
        // The refusal the contract gives as its example: a project in pricing.
        problem: example("project_indicators_not_in_progress") as Problem & { status: 409 },
      },
      // The same refusal for the tracking of the milestones (WF-IND-0010, #5493).
      "GET /projects/{project_id}/indicators/milestone-tracking": {
        problem: example("project_indicators_not_in_progress") as Problem & { status: 409 },
      },
    };
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain(
      "Indicators unavailable The indicators of a project are computed from the In progress state",
    );
    expect(page).not.toContain("Financial progress");
    // The evolution of the indices, asked with the indicators (US-5430), is not shown though it
    // answers; the cumulative curves are not asked, and the tracking of the milestones is left
    // out: there are none before the state In progress.
    expect(page).not.toContain("Evolution of the cost index");
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toBeUndefined();
    expect(queryOf("GET /projects/{project_id}/indicators/earned-value-curves")).toBeUndefined();
    expect(page).not.toContain("Cumulative costs");
    expect(page).not.toContain("Milestone tracking");
    expect(page).not.toContain("Unexpected error");
  });

  it("says the indicators unavailable on an offer marked before the state In progress, which kept none, with no notice of another revision [WF-DAT-0040-A]", async () => {
    server.answers = {
      ...server.answers,
      [REVISION_ROUTE]: ["revision_offer", "revision"],
      // The refusal of the contract for a revision marked before the state In progress.
      "GET /projects/{project_id}/indicators": {
        problem: example("project_indicators_offer") as Problem & { status: 409 },
      },
    };
    const page = text(html(await IndicatorsPage(at({}, OFFER))));
    expect(queryOf("GET /projects/{project_id}/indicators")).toEqual({ revision_id: OFFER });
    expect(page).toContain(
      "Indicators unavailable The indicators of a project are computed from the In progress state",
    );
    expect(page).not.toContain("Computed on another revision");
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toBeUndefined();
  });

  it("says the indicators unavailable for a sub-project the project does not have, never figures of nothing, the milestones shown", async () => {
    const unknown = "01926f3a-7c00-7000-8000-000000000899";
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": {
        problem: example("indicators_scope_unknown") as Problem & { status: 422 },
      },
    };
    const page = text(html(await IndicatorsPage(at({ subproject_id: unknown }))));
    expect(queryOf("GET /projects/{project_id}/indicators")).toMatchObject({ scope: unknown });
    expect(page).toContain(
      "Indicators unavailable The subproject asked for does not exist in this project",
    );
    expect(page).not.toContain("Financial progress");
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toBeUndefined();
    expect(page).toContain("Milestone tracking");
  });

  it("does not take another refusal of the parameters as a sub-project the project does not have", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [{ pointer: "/query/revision_id", code: "VALUE_OUT_OF_RANGE" }],
        },
      },
    };
    await expect(IndicatorsPage(at())).rejects.toBeInstanceOf(UnexpectedAnswer);
  });

  it("says a cumulative curve with nothing to draw rather than drawing a zero", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/cost-curve": "cost_curve_subproject_empty",
    };
    exported.charts = [];
    const page = text(
      html(await IndicatorsPage(at({ subproject_id: "01926f3a-7c00-7000-8000-000000000802" }))),
    );
    // Nothing to draw, nothing to shift: the command is not offered.
    expect(page).toContain(
      "Cumulative costs Nothing to draw: no line and no actual cost belong to this scope.",
    );
    expect(page).not.toContain("Shift by the payment delays");
    // The whole curve empty, no sentence for each of its series is added.
    expect(page).not.toContain("nothing to draw for this scope");
    expect(exported.charts.map(([chart]) => chart)).not.toContain("s-curve");
  });

  it("keeps the way out of the shift by the payment delays of a curve with nothing to draw", async () => {
    const essays = "01926f3a-7c00-7000-8000-000000000802";
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/cost-curve":
        "cost_curve_subproject_empty_payment_delays",
    };
    const page = html(await IndicatorsPage(at({ subproject_id: essays, payment_delays: "true" })));
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toEqual({
      scope: essays,
      revision_id: REVISION,
      payment_delays: "true",
    });
    expect(text(page)).toContain(
      "Cumulative costs Remove the shift by the payment delays Help for the chart: Cumulative costs Nothing to draw: no line and no actual cost belong to this scope.",
    );
    // The link keeps the sub-project, and lifts the shift alone.
    expect(page).toContain(`href="${SCREEN}?subproject_id=${essays}"`);
  });

  it("says under the chart each series without a point among others that have some, rather than drawing a zero", async () => {
    // The reference budget of a scope no reference budgets has nothing to draw; the actual cost
    // and the projection are drawn.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/cost-curve": "cost_curve_subproject_unbudgeted",
    };
    exported.charts = [];
    const said = text(html(await IndicatorsPage(at({ subproject_id: SUBPROJECT }))));
    expect(exported.charts.map(([chart]) => chart)).toContain("s-curve");
    expect(said).toContain("Reference budget: nothing to draw for this scope.");
    expect(said.match(/nothing to draw/gi)).toHaveLength(1);
    expect(said).not.toContain("Actual cost: nothing to draw");
  });

  it("does not take a refusal of the same status for another reason as the state of the project", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators": {
        problem: { code: "ALREADY_EXISTS", status: 409 },
      },
    };
    await expect(IndicatorsPage(at())).rejects.toBeInstanceOf(UnexpectedAnswer);
  });

  it("is not found when the API does not find the indicators of the project", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}/indicators": NOT_FOUND };
    await expect(IndicatorsPage(at())).rejects.toThrow("NEXT_HTTP_ERROR_FALLBACK;404");
  });

  it("is not found when the API does not find the project", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": NOT_FOUND };
    await expect(IndicatorsPage(at())).rejects.toThrow("NEXT_HTTP_ERROR_FALLBACK;404");
  });

  it("leads to the sign-in when the session is lost while the evolution of the indices is read", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/index-history": {
        problem: { code: "SESSION_REQUIRED", status: 401 },
      },
    };
    await expect(IndicatorsPage(at())).rejects.toBeInstanceOf(SignedOut);
  });

  it("asks the evolution of the indices with the indicators, without waiting for them [US-5430]", async () => {
    const { timing, release } = heldRoute("GET /projects/{project_id}/indicators");
    server.timing = timing;
    const page = IndicatorsPage(at());
    await vi.waitFor(() => {
      expect(pathsOf("GET /projects/{project_id}/indicators/index-history")).toHaveLength(1);
    });
    expect(pathsOf("GET /projects/{project_id}/indicators/cost-curve")).toHaveLength(0);
    release();
    expect(text(html(await page))).toContain("Evolution of the cost index");
  });

  it.each([
    ["says the indicators unavailable", "project_indicators_not_in_progress"],
    ["fails as the indicators do", undefined],
  ])(
    "%s when both are refused, whatever the evolution of the indices answered first, which is left unsaid and unhandled by nobody [US-5430]",
    async (_, refusal) => {
      const unhandled = vi.fn();
      process.on("unhandledRejection", unhandled);
      const { timing, release } = heldRoute("GET /projects/{project_id}/indicators");
      server.timing = timing;
      server.answers = {
        ...server.answers,
        "GET /projects/{project_id}/indicators":
          refusal === undefined
            ? NOT_FOUND
            : { problem: example(refusal) as Problem & { status: 409 } },
        "GET /projects/{project_id}/indicators/index-history": {
          problem: { code: "SESSION_REQUIRED", status: 401 },
        },
      };
      try {
        const page = IndicatorsPage(at());
        page.catch(() => undefined);
        await vi.waitFor(() => {
          expect(pathsOf("GET /projects/{project_id}/indicators/index-history")).toHaveLength(1);
        });
        // A macrotask runs after Node reported the rejections of the turn.
        await new Promise((resolve) => setImmediate(resolve));
        release();
        if (refusal === undefined) {
          await expect(page).rejects.toThrow("NEXT_HTTP_ERROR_FALLBACK;404");
        } else {
          expect(text(html(await page))).toContain("Indicators unavailable");
        }
        expect(unhandled).not.toHaveBeenCalled();
      } finally {
        process.off("unhandledRejection", unhandled);
      }
    },
  );
});

describe("the curves and the milestones of the screen", () => {
  it("draws the tracking of the milestones the API gives [WF-IND-0090-A]", async () => {
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain("Milestone tracking Time/time diagram Export as PNG Computed on");
    expect(page).toContain("Réception usine");
  });

  it("says that no milestone is tracked when the API gives none, its date of calculation left with the chart", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/milestone-tracking": "milestone_tracking_none",
    };
    const page = text(html(await IndicatorsPage(at())));
    expect(page).toContain(
      "Milestone tracking Help for the chart: Milestone tracking No milestone is tracked.",
    );
  });

  it("asks the cumulative costs and the earned value at the date and for the sub-project the address filters [WF-IND-0100-A] [WF-IND-0110-A]", async () => {
    await IndicatorsPage(at({ subproject_id: SUBPROJECT, as_of: "2026-02-01" }));
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toEqual({
      scope: SUBPROJECT,
      as_of: "2026-02-01",
    });
    expect(queryOf("GET /projects/{project_id}/indicators/earned-value-curves")).toEqual({
      scope: SUBPROJECT,
      as_of: "2026-02-01",
    });
  });

  it("shifts the cumulative costs by the payment delays when the address asks it, and names them as the API says [WF-IND-0100-A]", async () => {
    let page = html(await IndicatorsPage(at({ subproject_id: SUBPROJECT })));
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toEqual({
      scope: SUBPROJECT,
      revision_id: REVISION,
    });
    // The command keeps the other parameters of the address.
    expect(page).toContain(
      `href="/projects/${PROJECT}/revisions/${REVISION}/indicators?subproject_id=${SUBPROJECT}&amp;payment_delays=true"`,
    );
    expect(text(page)).toContain(
      "Shift by the payment delays Help for the chart: Cumulative costs S-curve",
    );

    server.clients = [];
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/indicators/cost-curve": "cost_curve_payment_delays",
    };
    page = html(await IndicatorsPage(at({ payment_delays: "true" })));
    expect(queryOf("GET /projects/{project_id}/indicators/cost-curve")).toEqual({
      revision_id: REVISION,
      payment_delays: "true",
    });
    expect(page).toContain(`href="/projects/${PROJECT}/revisions/${REVISION}/indicators"`);
    expect(text(page)).toContain(
      "Remove the shift by the payment delays Help for the chart: Cumulative costs Cash-out Export as PNG Computed on",
    );
    expect(text(page)).toContain("Cash-out by month");
  });
});

describe("the provenance of the charts the screen exports", () => {
  it("offers each chart below the cards for export, under its caption", async () => {
    const page = text(html(await IndicatorsPage(at())));
    // The two evolutions of the indices, in their cards, then the three charts below.
    expect(page.match(/Export as PNG/g)).toHaveLength(2 + 3);
    expect(page).toContain("Time/time diagram Export as PNG Computed on");
    expect(page).toContain("S-curve Export as PNG Computed on");
  });

  it("names in the image of each chart the sub-project it is computed on, or the project whole, when the address filters one (#495)", async () => {
    exported.charts = [];
    html(await IndicatorsPage(at({ subproject_id: SUBPROJECT })));
    expect(exported.charts.map(([chart, provenance]) => [chart, provenance.detail])).toEqual([
      ["cost", "Subproject: PRJ-001/SP-CMD — Poste de commande"],
      ["schedule", "Subproject: PRJ-001/SP-CMD — Poste de commande"],
      ["earned-value", "Subproject: PRJ-001/SP-CMD — Poste de commande"],
      ["s-curve", "Subproject: PRJ-001/SP-CMD — Poste de commande"],
      ["milestones", "Whole project, not restricted to the filtered subproject"],
    ]);
    // No sub-project filtered: every chart is the project whole, and says nothing more.
    exported.charts = [];
    server.clients = [];
    html(await IndicatorsPage(at()));
    expect(exported.charts.map(([, provenance]) => provenance.detail)).toEqual([
      undefined,
      undefined,
      undefined,
      undefined,
      undefined,
    ]);
  });

  it("reads the revision a chart is computed on when it is not the one of the address, once [WF-IHM-0020-A]", async () => {
    server.answers = { ...server.answers, [REVISION_ROUTE]: ["revision_marked", "revision"] };
    await IndicatorsPage(at({}, MARKED));
    // The indicators, the evolution and the three charts are all computed on the revision under
    // way.
    expect(pathsOf(REVISION_ROUTE)).toEqual([
      `/projects/${PROJECT}/revisions/${MARKED}`,
      `/projects/${PROJECT}/revisions/${REVISION}`,
    ]);
  });
});
