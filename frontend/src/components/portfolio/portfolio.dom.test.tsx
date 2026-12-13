// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, startTransition } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { ApiClient } from "@/api/client";
import type { Problem } from "@/api/problem";
import {
  type ChartPalette,
  type ChartProps,
  monthTicks,
  planningInstant,
} from "@/components/chart/chart";
import { ListPages } from "@/components/grid/list-pages";
import { ROW_REM } from "@/components/grid/grid-floor";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { CurrencyProvider } from "@/currency/context";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { closeMenu, openMenu, pick } from "@/test/check-menu";
import { roomForCharts } from "@/test/chart-room";
import { example, fakeClient } from "@/test/fixtures";

import {
  type Perimeter,
  PROJECTS_LIST,
  type ProjectState,
  readPerimeter,
  readProjectFilters,
  type Takes,
} from "./address";

import { type NodeChoice, PerimeterBar, type ViewParameters } from "./perimeter";
import { CashOutChart, monthAfter, PortfolioCurveChart, QuarterlyChart } from "./portfolio-charts";
import type { ProjectPage, ProjectRow } from "./portfolio-grid";
import { PortfolioValueView } from "./portfolio-value";
import { ProjectFilterPanel } from "./project-filters";
import { ProjectsGrid } from "./projects-grid";
import { ZoneFilter } from "./zone-filter";

// The server of Next, as far as the screen needs it: the preferences it writes, the address it
// reads.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));
const PATHNAME = "/portfolio/projects";

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// The charts render as they would, and keep what they were handed: their option among it.
const charts = vi.hoisted((): { props: ChartProps[] } => ({ props: [] }));
vi.mock("@/components/chart/chart", async (original) => {
  const actual = await original<typeof import("@/components/chart/chart")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    Chart: (props: ChartProps) => {
      charts.props.push(props);
      return createElement(actual.Chart, props);
    },
  };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(page.search),
}));

type Schemas = components["schemas"];

/** A list of the projects of the portfolio, as the server answers it. */
interface ProjectList {
  readonly scope: Schemas["PortfolioScope"];
  readonly items: ProjectRow[];
  readonly meta: ProjectPage;
}

/** The projects of the portfolio the fake back serves: three hundred, in one page. */
const LIST = example("volume/portfolio_projects") as ProjectList;
/** Its second page of fifty, as the server pages it. */
const PAGE = example("volume/portfolio_projects_page") as ProjectList;
const NARROW = " ";
/** The height of a row of the grid, as the grid computes it on the default font of the browsers. */
const ROW_HEIGHT = ROW_REM * 16;
/** The colours and the font a chart is drawn in, as the probes would read them. */
const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)", "rgb(2, 2, 2)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "sans-serif",
  patterns: false,
};

/** A part of the screen, in a language, under the address of the screen. */
function inLanguage(children: ReactNode, locale: Locale = "fr") {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PendingAddress>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The grid of the projects, as the page hands it a list. */
function projectsGrid(list: ProjectList = LIST) {
  return inLanguage(
    <ProjectsGrid
      projects={list.items}
      page={list.meta}
      query={{ sort: undefined, search: undefined, size: undefined }}
      preferences={undefined}
    />,
  );
}

/** The grid of the projects. */
function grid(): HTMLElement {
  return screen.getByRole("grid", { name: "Projets du portefeuille" });
}

/** The cells of the row of a project, by its code. */
function cellsOf(code: string): HTMLElement[] {
  const row = within(grid())
    .getAllByRole("row")
    .find((candidate) =>
      [...candidate.querySelectorAll("td")].some((cell) => cell.textContent === code),
    );
  return [...(row?.querySelectorAll("td") ?? [])];
}

/** The nodes of organisation of the reference, as the page hands them to the perimeter. */
const NODES: readonly NodeChoice[] = (example("org_nodes") as Schemas["OrgNode"][]).map((node) => ({
  id: node.org_node_id,
  label: node.label,
  code: node.code,
  level: node.level,
}));
const DESIGN_OFFICE = "01926f3a-7c00-7000-8000-000000000471";

/** The perimeter bar of a view, the address at `search`. */
function perimeterBar(
  search: string,
  takes: Takes = { period: true, node: false },
  nodes: readonly NodeChoice[] = NODES,
  view?: ViewParameters,
) {
  page.search = search;
  const perimeter: Perimeter = readPerimeter(new URLSearchParams(search));
  return inLanguage(
    <PerimeterBar
      perimeter={perimeter}
      retained={LIST.scope.states}
      takes={takes}
      nodes={nodes}
      {...(view === undefined ? {} : { view })}
    />,
  );
}

/** The address the last navigation asked for. */
async function lastAddress(): Promise<string> {
  await waitFor(() => {
    expect(router.push).toHaveBeenCalled();
  });
  return String(router.push.mock.lastCall?.[0]);
}

beforeEach(() => {
  router.push.mockReset();
  page.search = "";
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1400);
});

afterEach(() => {
  vi.restoreAllMocks();
});

// Each drawing has the room a page gives it: ECharts measures it as it draws.
roomForCharts();

describe("the list of the projects of the portfolio", () => {
  it("presents each column the requirement names, the indices with their zone [WF-PTF-0040-A]", () => {
    render(projectsGrid());
    expect(
      within(grid())
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual([
      "Libellé",
      "Code",
      "État",
      "Budget de référence",
      "Devis courant",
      "Probabilité de gain",
      "Projection du chef de projet",
      "Écart à la référence",
      "Indice de coût",
      "Indice de délai",
      "Dernière révision marquée",
    ]);
    const witness = cellsOf("PRJ-001");
    expect(witness[2]).toHaveTextContent("En cours");
    // The indices of the witness, the cost index nominal and the schedule index in watch, its
    // whole structure summed (EP-14/L45a); the schedule index of another in alert, by its shape.
    expect(within(witness[8] ?? document.body).getByRole("img", { name: "Nominal" })).toBeVisible();
    expect(
      within(witness[9] ?? document.body).getByRole("img", { name: "Vigilance" }),
    ).toBeVisible();
    const lyon = cellsOf("PRJ-003");
    expect(within(lyon[9] ?? document.body).getByRole("img", { name: "Alerte" })).toBeVisible();
  });

  it("says an index the API cannot compute not computable, its reason seen once", () => {
    // The witness as its reference was marked, before any actual cost: its cost index not
    // computable (project_indicators_marked).
    const marked = example("project_indicators_marked") as Schemas["ProjectIndicators"];
    render(
      projectsGrid({
        ...LIST,
        items: LIST.items.map((project) =>
          project.code === "PRJ-001" ? { ...project, cost_index: marked.cost_index } : project,
        ),
      }),
    );
    const witness = cellsOf("PRJ-001");
    expect(witness[8]).toHaveTextContent("Non calculable — Aucun coût réel à la date de calcul.");
    // Its reason seen, in a secondary text, and read once: no title would describe it again.
    const reason = within(witness[8] ?? document.body).getByText(/Aucun coût réel/);
    expect(reason).not.toHaveClass("sr-only");
    expect(witness[8]?.querySelector("[title], [aria-describedby]")).toBeNull();
    expect(witness[8]?.textContent.match(/Aucun coût réel/g)).toHaveLength(1);
  });

  it("shows the estimate and the probability of an offer where a project in progress shows its budget [WF-PTF-0040-A]", () => {
    render(projectsGrid());
    const offer = cellsOf("PRJ-010");
    expect(offer[2]).toHaveTextContent("Chiffrage");
    expect(offer[3]?.textContent).toBe("");
    expect(offer[4]).toHaveTextContent(`4${NARROW}596${NARROW}900,00`);
    expect(offer[5]).toHaveTextContent("30 %");
    const progressing = cellsOf("PRJ-003");
    expect(progressing[3]).toHaveTextContent(`4${NARROW}570${NARROW}900,00`);
    expect(progressing[4]?.textContent).toBe("");
    expect(progressing[7]).toHaveTextContent(`502${NARROW}799,00`);
  });

  it("leaves the win probability of a project that is not an offer empty, as the contract has it null, and says it for the offers [WF-PTF-0040-A] [US-4530]", () => {
    // The example of the volume carries many projects that are no offer, their probability null
    // (#4137): the cell is empty, like any other null column, never "0 %" or a dash.
    const others = LIST.items.filter((project) => project.state !== "pricing");
    expect(others.length).toBeGreaterThan(0);
    expect(others.every((project) => project.win_probability === null)).toBe(true);
    render(projectsGrid());
    expect(cellsOf("PRJ-003")[5]?.textContent).toBe("");
    expect(cellsOf("PRJ-001")[5]?.textContent).toBe("");
    expect(cellsOf("PRJ-002")[5]).toHaveTextContent("40 %");
    expect(within(grid()).queryByText("0 %")).toBeNull();
  });

  it("makes of the activity of a project neither a column nor a filter of the grid [US-4170] [US-4180]", () => {
    // Un projet qui porte une activité : sans lui, ce test négatif n'aurait aucune sonde.
    const carrying = {
      ...LIST,
      items: LIST.items.map((project) => ({
        ...project,
        activity: {
          activity_id: "01926f3a-7c00-7000-8000-000000003100",
          code: "NUC",
          label: "Nucléaire",
          is_active: true,
        },
      })),
    };
    render(projectsGrid(carrying));
    expect(screen.queryByRole("columnheader", { name: /activité/i })).toBeNull();
    expect(within(grid()).queryByText(/activité/i)).toBeNull();
    expect(within(grid()).queryByText(/Nucléaire/)).toBeNull();
  });

  it("opens each project from its label [WF-PTF-0030-A]", () => {
    render(projectsGrid());
    expect(
      within(grid()).getByRole("link", { name: "Modernisation du poste de commande" }),
    ).toHaveAttribute("href", "/projects/01926f3a-7c00-7000-8000-000000000001");
  });

  it("says in its totals row how many projects the server retained, never a count of the page, and is accessible", async () => {
    // A window of two rows — some fourteen rendered, with the overscan of the grid —: the rules of
    // axe hold for each row alike, and a screenful took as long to check as to render — past its
    // time under load (#315).
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(2 * ROW_HEIGHT);
    const { container } = render(projectsGrid(PAGE));
    expect(PAGE.items).toHaveLength(50);
    expect(within(grid()).getAllByRole("row").at(-1)).toHaveTextContent("300 projets retenus");
    await expectAccessible(container);
  });

  it("asks the server to sort by the cost index", async () => {
    render(projectsGrid());
    const heading = within(grid()).getByRole("columnheader", { name: /Indice de coût/ });
    await userEvent.click(within(heading).getByRole("button"));
    expect(await lastAddress()).toBe(`${PATHNAME}?sort_by=cost_index&sort_order=asc`);
  });

  it("asks the server to search the labels, back to the first page", async () => {
    page.search = "sort_by=label&offset=50";
    render(projectsGrid(PAGE));
    const search = screen.getByRole("search", { name: "Rechercher un libellé" });
    await userEvent.type(within(search).getByRole("searchbox"), "poste{Enter}");
    expect(await lastAddress()).toBe(`${PATHNAME}?sort_by=label&search=poste`);
  });

  it("leads to the pages before and after the one shown, from the address", () => {
    page.search = "states=in_progress&offset=50";
    render(
      inLanguage(
        <ListPages
          list={PROJECTS_LIST}
          texts="portfolio.pages"
          page={PAGE.meta}
          shown={PAGE.items.length}
        />,
      ),
    );
    const pages = screen.getByRole("navigation", { name: "Pages des projets" });
    expect(within(pages).getByRole("link", { name: /^Précédent/ })).toHaveAttribute(
      "href",
      `${PATHNAME}?states=in_progress`,
    );
    expect(within(pages).getByRole("link", { name: /^Suivant/ })).toHaveAttribute(
      "href",
      `${PATHNAME}?states=in_progress&offset=100`,
    );
  });
  it("turns a page from a filter under way to the first page of the projects", async () => {
    page.search = "offset=50";
    render(
      inLanguage(
        <>
          <ZoneFilter zones={[]} />
          <ListPages
            list={PROJECTS_LIST}
            texts="portfolio.pages"
            page={PAGE.meta}
            shown={PAGE.items.length}
          />
        </>,
      ),
    );
    await pick("Filtre par zone des indices", "Alerte");
    expect(await lastAddress()).toBe(`${PATHNAME}?zones=alert`);
    // The zone asked and not arrived: the projects read otherwise start from their first page.
    await userEvent.click(screen.getByRole("link", { name: /^Suivant/ }));
    expect(await lastAddress()).toBe(`${PATHNAME}?zones=alert`);
  });
});

describe("the filter of the list of the projects by zone", () => {
  it("offers each zone of the contract by its signal, every zone checked when the address names none, and asks the server for a zone chosen, back to the first page", async () => {
    // #313, WF-IHM-0130: the zones `getPortfolioProjects` filters on, offered like the states.
    page.search = "states=in_progress&offset=50";
    const { container } = render(inLanguage(<ZoneFilter zones={[]} />));
    const list = await openMenu("Filtre par zone des indices");
    expect(within(list).getByRole("checkbox", { name: "Toutes les zones" })).toBeChecked();
    expect(
      within(list)
        .getAllByRole("checkbox")
        .slice(1)
        .map((box) => box.closest("label")?.textContent),
    ).toEqual(["Nominal", "Vigilance", "Alerte"]);
    await userEvent.click(within(list).getByRole("checkbox", { name: "Alerte" }));
    expect(await lastAddress()).toBe(`${PATHNAME}?states=in_progress&zones=alert`);
    await closeMenu();
    await expectAccessible(container);
  });

  it("adds a zone to those asked, and releases one checked", async () => {
    page.search = "zones=watch,alert";
    render(inLanguage(<ZoneFilter zones={["watch", "alert"]} />));
    await openMenu("Filtre par zone des indices");
    const alert = screen.getByRole("checkbox", { name: "Alerte" });
    expect(alert).toBeChecked();
    await userEvent.click(alert);
    expect(await lastAddress()).toBe(`${PATHNAME}?zones=watch`);
    await userEvent.click(screen.getByRole("checkbox", { name: "Toutes les zones" }));
    expect(await lastAddress()).toBe(PATHNAME);
  });

  it("is folded into the bar of the grid: a chip tells the zones asked, lifted by its cross [WF-IHM-0130-A] (#2916)", async () => {
    page.search = "states=in_progress&zones=watch,alert";
    render(
      inLanguage(
        <ProjectsGrid
          projects={LIST.items}
          page={LIST.meta}
          query={{ sort: undefined, search: undefined, size: undefined }}
          preferences={undefined}
          filters={readProjectFilters(new URLSearchParams("zones=watch,alert"))}
          panel={<ZoneFilter zones={["watch", "alert"]} />}
        />,
      ),
    );
    expect(screen.getByRole("list", { name: "Filtres actifs" })).toHaveTextContent(
      "Zone des indices : Vigilance, Alerte",
    );
    await userEvent.click(
      screen.getByRole("button", {
        name: "Retirer le filtre Zone des indices : Vigilance, Alerte",
      }),
    );
    expect(await lastAddress()).toBe(`${PATHNAME}?states=in_progress`);
  });
});

describe("the filters of the columns of the list of the projects", () => {
  it.each([
    ["the code", "code=PRJ", "Code : PRJ"],
    ["the budget of reference", "reference_budget_min=1000", "Budget de référence"],
    ["the current estimate", "current_estimate_max=5000", "Devis courant"],
    [
      "the projection of the project manager",
      "project_manager_projection_min=100",
      "Projection du chef de projet",
    ],
    ["the delta to the reference", "delta_to_reference_max=50", "Écart à la référence"],
    ["the win probability", "win_probability_min=0.5", "Probabilité de gain"],
    ["the cost index", "cost_index_max=0.9", "Indice de coût"],
    ["the schedule index", "schedule_index_min=0.8", "Indice de délai"],
    [
      "the period of the last marking",
      "last_marked_at_from=2026-03-01T00:00:00Z",
      "Dernière révision marquée",
    ],
    ["the zones", "zones=alert", "Zone des indices : Alerte"],
  ])(
    "are folded into the bar of the grid, %s told by its chip, the panel closed [WF-IHM-0130-A]",
    (_filter, search, chip) => {
      page.search = search;
      const filters = readProjectFilters(new URLSearchParams(search));
      render(
        inLanguage(
          <ProjectsGrid
            projects={LIST.items}
            page={LIST.meta}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            filters={filters}
            panel={<ProjectFilterPanel filters={filters} fields={[]} />}
          />,
        ),
      );
      expect(screen.getByRole("list", { name: "Filtres actifs" })).toHaveTextContent(chip);
      expect(screen.queryByRole("searchbox", { name: "Filtre par code" })).not.toBeInTheDocument();
    },
  );

  it("offers the bounds of the columns of figures and says at its field a bound the server refused [WF-IHM-0130-A]", () => {
    const refused = example("portfolio_projects_bounds_inverted") as Problem;
    page.search = "reference_budget_min=10000&reference_budget_max=1000";
    render(
      inLanguage(
        <ProjectFilterPanel
          filters={readProjectFilters(new URLSearchParams(page.search))}
          fields={refused.fields ?? []}
        />,
      ),
    );
    expect(screen.getByRole("group", { name: "Indice de coût" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Probabilité de gain" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Budget de référence" })).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Filtre par code" })).toBeInTheDocument();
    expect(screen.getByLabelText("Budget de référence, au")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });
});

describe("the value of the portfolio", () => {
  it("says the period its statistics are computed on, and is accessible", async () => {
    const value = example("volume/portfolio_value") as Schemas["PortfolioValue"];
    const { container } = render(inLanguage(<PortfolioValueView value={value} />));
    const section = screen.getByRole("region", { name: "Valeur du portefeuille" });
    expect(section).toHaveTextContent(
      "Réalisé et taux de transformation sur la période du 4 juin 2025 au 3 juin 2026",
    );
    expect(section).toHaveTextContent("Taux de transformation40 %");
    await expectAccessible(container);
  });
});

describe("the perimeter of a view of the portfolio", () => {
  it("says at its field the start the server refused for following the end it completed, the end named, which takes the focus", () => {
    page.search = "from=2026-09-01";
    render(
      inLanguage(
        <PerimeterBar
          perimeter={readPerimeter(new URLSearchParams(page.search))}
          retained={[]}
          refused={{ from: { code: "VALUE_OUT_OF_RANGE", maximum: "2026-06-03" } }}
        />,
      ),
    );
    const start = screen.getByDisplayValue("2026-09-01");
    expect(start).toHaveAttribute("aria-invalid", "true");
    expect(start).toHaveFocus();
    // No end in the address: the server completed it with the date of calculation, which is said.
    expect(start).toHaveAccessibleDescription(
      "Le début de la période ne peut suivre sa fin par défaut, la date de calcul, 3 juin 2026.",
    );
  });

  it("says at its field the end the server refused for preceding the start it completed, the start named its default", () => {
    page.search = "to=2025-01-01";
    render(
      inLanguage(
        <PerimeterBar
          perimeter={readPerimeter(new URLSearchParams(page.search))}
          retained={[]}
          refused={{ to: { code: "VALUE_OUT_OF_RANGE", minimum: "2024-06-04" } }}
        />,
      ),
    );
    const end = screen.getByDisplayValue("2025-01-01");
    expect(end).toHaveAttribute("aria-invalid", "true");
    expect(end).toHaveFocus();
    // No start in the address: the server completed it with its default, which is said.
    expect(end).toHaveAccessibleDescription(
      "La fin de la période ne peut précéder son début par défaut, 4 juin 2024.",
    );
  });

  it("says at its field the end of a period the server refused, the start named, which takes the focus", () => {
    page.search = "from=2026-03-31&to=2026-01-01";
    render(
      inLanguage(
        <PerimeterBar
          perimeter={readPerimeter(new URLSearchParams(page.search))}
          retained={[]}
          refused={{ to: { code: "VALUE_OUT_OF_RANGE", minimum: "2026-03-31" } }}
        />,
      ),
    );
    const period = screen.getByRole("form", { name: "Période et date de calcul" });
    const ends = within(period).getAllByDisplayValue("2026-01-01");
    expect(ends).toHaveLength(1);
    const [end] = ends;
    expect(end).toHaveAttribute("aria-invalid", "true");
    expect(end).toHaveFocus();
    expect(end).toHaveAccessibleDescription(
      "La fin de la période ne peut précéder son début, 31 mars 2026.",
    );
    expect(within(period).getByDisplayValue("2026-03-31")).not.toHaveAttribute("aria-invalid");
  });

  describe("the notice that a project completed has no effect", () => {
    const NOTE = {
      workload: "Les projets terminés sont sans effet sur le plan de charge.",
      pilotHealth: "Les projets terminés sont sans effet sur la santé du pilotage.",
    } as const;

    function bar(
      retained: readonly ProjectState[] | undefined,
      view: "workload" | "pilotHealth" | undefined,
    ) {
      page.search = "";
      return render(
        inLanguage(
          <PerimeterBar
            perimeter={readPerimeter(new URLSearchParams(page.search))}
            retained={retained}
            {...(view === undefined ? {} : { completedWithoutEffect: view })}
          />,
        ),
      );
    }

    it.each(["workload", "pilotHealth"] as const)(
      "is said on the %s, accessibly, when the server retains completed alone or among other states [WF-PTF-0010-A] [WF-PTF-0060-A] [WF-PTF-0110-A]",
      async (view) => {
        for (const retained of [["completed"], ["in_progress", "completed"]] as const) {
          const { container, unmount } = bar(retained, view);
          expect(screen.getByRole("note")).toHaveTextContent(NOTE[view]);
          await expectAccessible(container);
          unmount();
        }
      },
    );

    it.each(["workload", "pilotHealth"] as const)(
      "is not said on the %s when the server retains no completed project, or none is known [WF-PTF-0010-A]",
      (view) => {
        for (const retained of [["in_progress", "pricing"], undefined] as const) {
          const { unmount } = bar(retained, view);
          expect(screen.queryByRole("note")).toBeNull();
          unmount();
        }
      },
    );

    it("is not said by a view that does not ask it, whatever it retains [WF-PTF-0010-A]", () => {
      bar(["completed"], undefined);
      expect(screen.queryByRole("note")).toBeNull();
    });

    it("is read from the states the server retained, not from the address [WF-PTF-0010-A]", () => {
      page.search = "states=completed";
      render(
        inLanguage(
          <PerimeterBar
            perimeter={readPerimeter(new URLSearchParams(page.search))}
            retained={["in_progress"]}
            completedWithoutEffect="workload"
          />,
        ),
      );
      expect(screen.queryByRole("note")).toBeNull();
    });
  });

  it("shows the states the server retained when the address asks none, and adds one to them [WF-IHM-0130-A]", async () => {
    const { container } = render(perimeterBar("", { period: true, node: true }));
    await expectAccessible(container);
    const list = await openMenu("États retenus");
    expect(within(list).getByRole("checkbox", { name: "En cours" })).toBeChecked();
    expect(within(list).getByRole("checkbox", { name: "Terminé" })).not.toBeChecked();
    await userEvent.click(within(list).getByRole("checkbox", { name: "Terminé" }));
    expect(await lastAddress()).toBe(`${PATHNAME}?states=in_progress%2Cpricing%2Ccompleted`);
  });

  it("shows the states asked checked while the server computes the view anew, and the address once it has answered", async () => {
    let arrive: () => void = () => undefined;
    const navigation = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    // A navigation of Next stays pending until the server has answered for the new address.
    router.push.mockImplementation(() => {
      startTransition(() => navigation);
    });
    const { rerender } = render(perimeterBar(""));
    const list = await openMenu("États retenus");
    const completed = within(list).getByRole("checkbox", { name: "Terminé" });
    await userEvent.click(completed);
    expect(await lastAddress()).toBe(`${PATHNAME}?states=in_progress%2Cpricing%2Ccompleted`);
    // The address has not changed yet: the state asked shows checked, never the address before it.
    expect(completed).toBeChecked();
    // The server answers: the address names the states, which the menu goes on showing checked.
    await act(async () => {
      arrive();
      await navigation;
    });
    rerender(perimeterBar("states=in_progress,pricing,completed"));
    expect(screen.getByRole("checkbox", { name: "Terminé" })).toBeChecked();
  });

  it("keeps the last state retained, which cannot be released", async () => {
    render(perimeterBar("states=pricing"));
    const list = await openMenu("États retenus");
    const last = within(list).getByRole("checkbox", { name: "Chiffrage" });
    expect(last).toBeChecked();
    // Disabled, not ignored in silence.
    expect(last).toBeDisabled();
    expect(within(list).getByRole("checkbox", { name: "En cours" })).toBeEnabled();
    await userEvent.click(last);
    expect(router.push).not.toHaveBeenCalled();
    expect(last).toBeChecked();
  });

  it("checks « Par défaut » while the address names no state, unchecks it once a state is chosen, and checks it again when lifted [WF-IHM-0130-A] (#2916)", async () => {
    let arrive: () => void = () => undefined;
    const navigation = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    router.push.mockImplementation(() => {
      startTransition(() => navigation);
    });
    render(perimeterBar(""));
    const list = await openMenu("États retenus");
    const byDefault = () => within(list).getByRole("checkbox", { name: "Par défaut" });
    // The states the server retained are checked beside it, and the button says the default.
    expect(byDefault()).toBeChecked();
    expect(within(list).getByRole("checkbox", { name: "En cours" })).toBeChecked();
    // Lifted already: a click asks nothing.
    await userEvent.click(byDefault());
    expect(router.push).not.toHaveBeenCalled();
    await userEvent.click(within(list).getByRole("checkbox", { name: "Terminé" }));
    expect(byDefault()).not.toBeChecked();
    await userEvent.click(byDefault());
    expect(byDefault()).toBeChecked();
    await act(async () => {
      arrive();
      await navigation;
    });
  });

  it("removes a state the address asks, back to the first page, the sort kept", async () => {
    render(perimeterBar("states=in_progress,pricing&sort_by=label&offset=50"));
    const list = await openMenu("États retenus");
    await userEvent.click(within(list).getByRole("checkbox", { name: "Chiffrage" }));
    expect(await lastAddress()).toBe(`${PATHNAME}?states=in_progress&sort_by=label`);
  });

  it("lifts the states by « Par défaut », the server then choosing [WF-IHM-0130-A]", async () => {
    render(perimeterBar("states=in_progress,pricing&sort_by=label"));
    const list = await openMenu("États retenus");
    await userEvent.click(within(list).getByRole("checkbox", { name: "Par défaut" }));
    expect(await lastAddress()).toBe(`${PATHNAME}?sort_by=label`);
  });

  it("asks the period and the date of calculation together", async () => {
    render(perimeterBar("from=2025-01-01"));
    const form = screen.getByRole("form", { name: "Période et date de calcul" });
    expect(within(form).getByLabelText("Du")).toHaveValue("2025-01-01");
    await userEvent.type(within(form).getByLabelText("Calculé au"), "2026-03-16");
    await userEvent.click(within(form).getByRole("button", { name: "Appliquer" }));
    expect(await lastAddress()).toBe(`${PATHNAME}?from=2025-01-01&as_of=2026-03-16`);
  });

  it("keeps the focus on the button that applied the dates once the address arrives, and shows anew dates the address changes", async () => {
    const { rerender } = render(perimeterBar(""));
    const form = screen.getByRole("form", { name: "Période et date de calcul" });
    await userEvent.type(within(form).getByLabelText("Calculé au"), "2026-03-16");
    const apply = within(form).getByRole("button", { name: "Appliquer" });
    await userEvent.click(apply);
    expect(await lastAddress()).toBe(`${PATHNAME}?as_of=2026-03-16`);
    // The address applied arrives: the form stays, and the button with the focus (#537).
    rerender(perimeterBar("as_of=2026-03-16"));
    expect(within(form).getByRole("button", { name: "Appliquer" })).toBe(apply);
    expect(apply).toHaveFocus();
    // Back in the history to the address the entry was made over: it shows that address, the
    // entry given up.
    rerender(perimeterBar(""));
    expect(within(form).getByLabelText("Calculé au")).toHaveValue("");
    // Back in the history: the address names another date, which the field shows.
    rerender(perimeterBar("as_of=2026-01-31"));
    expect(within(form).getByLabelText("Calculé au")).toHaveValue("2026-01-31");
    expect(apply).toHaveFocus();
  });

  it("never lets the period start after its end", () => {
    render(perimeterBar("from=2025-01-01&to=2025-12-31"));
    const form = screen.getByRole("form", { name: "Période et date de calcul" });
    expect(within(form).getByLabelText("Du")).toHaveAttribute("max", "2025-12-31");
    expect(within(form).getByLabelText("Au")).toHaveAttribute("min", "2025-01-01");
  });

  it("keeps shown a node the address filters on when no node can be read, to be cleared", async () => {
    render(perimeterBar(`org_node_id=${DESIGN_OFFICE}`, { period: false, node: true }, []));
    const node = screen.getByLabelText("Nœud d’organisation et ses descendants");
    expect(node).toHaveValue(DESIGN_OFFICE);
    await userEvent.selectOptions(node, "Tous les nœuds");
    expect(await lastAddress()).toBe(PATHNAME);
  });

  it("restricts the labour to a node of organisation and its descendants, offered as the tree; the date alone where the view takes no period", async () => {
    render(perimeterBar("", { period: false, node: true }));
    expect(screen.queryByLabelText("Du")).toBeNull();
    const node = screen.getByLabelText("Nœud d’organisation et ses descendants");
    expect(
      within(node)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "Tous les nœuds",
      "DT · Direction technique",
      "\u2003BE-ELEC · Bureau d'études électricité",
      "\u2003\u2003AT-CABL · Atelier de câblage",
      "\u2003ACHATS · Service des achats",
    ]);
    await userEvent.selectOptions(node, "\u2003BE-ELEC · Bureau d'études électricité");
    expect(await lastAddress()).toBe(`${PATHNAME}?org_node_id=${DESIGN_OFFICE}`);
  });

  it("offers the horizon and the threshold of a view", async () => {
    render(
      perimeterBar("", { period: false, node: false }, NODES, {
        horizon: undefined,
        threshold: "0.5",
      }),
    );
    expect(screen.getByLabelText("Seuil de sous-charge")).toHaveValue("0.5");
    await userEvent.selectOptions(screen.getByLabelText("Horizon"), "12 mois");
    expect(await lastAddress()).toBe(`${PATHNAME}?horizon_months=12`);
  });
});

describe("the charts of the portfolio", () => {
  it("lists the two indices of each quarter, as the server computes them", () => {
    const performance = example("volume/portfolio_performance") as Schemas["PortfolioPerformance"];
    render(
      inLanguage(
        <QuarterlyChart quarters={performance.quarterly} scope={performance.scope} />,
        "en",
      ),
    );
    const figure = screen.getByRole("figure", { name: "Quarterly evolution of the indices" });
    const rows = within(figure).getAllByRole("row");
    expect(rows.map((row) => row.textContent)).toEqual([
      "QuarterCost indexSchedule index",
      "Q2 2025Not computable — No actual cost at the calculation date.Not computable — No planned value at the calculation date.",
      "Q3 2025Not computable — No actual cost at the calculation date.Not computable — No planned value at the calculation date.",
      "Q4 20250.93920.9272",
      "Q1 20260.93860.9426",
      "Q2 20260.9410.9088",
    ]);
  });

  it("lists the points of the three curves of the S-curve, as the server summed them [WF-PTF-0100-A]", () => {
    const curves = example("portfolio_cost_curve") as Schemas["PortfolioCostCurve"];
    charts.props = [];
    render(inLanguage(<PortfolioCurveChart curves={curves} scope={curves.scope} />));
    const figure = screen.getByRole("figure", { name: "Coûts cumulés du portefeuille" });
    const rows = within(figure).getAllByRole("row");
    expect(rows[0]).toHaveTextContent("CourbeDateMontant");
    expect(rows[1]).toHaveTextContent("Budget de référence30 juin 20250,00");
    // One row of heading, then every point of the three curves: the past year and the horizon.
    expect(rows).toHaveLength(1 + curves.series.reduce((sum, each) => sum + each.points.length, 0));
    expect(rows.at(-1)).toHaveTextContent(
      `Projection du chef de projet30 nov. 20262${NARROW}143${NARROW}937${NARROW}566,92`,
    );
    // Three curves in the order of the API, the actual cost by steps, the others by lines; an axis
    // of amounts that reaches down to the lowest value drawn.
    const option = charts.props.at(-1)?.option(PALETTE);
    const series = [option?.series].flat() as { name: string; step?: string }[];
    expect(series.map((each) => [each.name, each.step])).toEqual([
      ["Budget de référence", undefined],
      ["Coût réel", "end"],
      ["Projection du chef de projet", undefined],
    ]);
    expect(option?.yAxis).not.toHaveProperty("min");
  });

  it("names the S-curve read as cash-out as the server says it is", () => {
    const curves = example("portfolio_cost_curve_payment_delays") as Schemas["PortfolioCostCurve"];
    render(inLanguage(<PortfolioCurveChart curves={curves} scope={curves.scope} />, "en"));
    expect(
      screen.getByRole("figure", { name: "Cumulative cash-out of the portfolio" }),
    ).toBeInTheDocument();
  });

  it("lists each month of cash-out, the past and the forecast", () => {
    const cashOut = example("portfolio_cost_curve_payment_delays") as Schemas["PortfolioCostCurve"];
    render(
      inLanguage(<CashOutChart months={cashOut.cash_out_by_month ?? []} scope={cashOut.scope} />),
    );
    const figure = screen.getByRole("figure", { name: "Décaissements par mois" });
    // The month of the calculation bears both: what was spent up to it, what is to come after.
    expect(within(figure).getByRole("row", { name: /juin 2026/ })).toHaveTextContent(
      `juin 202619${NARROW}716${NARROW}716,5731${NARROW}417${NARROW}246,59`,
    );
  });

  it.each([
    ["EUR", { name: "EUR", nameLocation: "end" }],
    [undefined, undefined],
  ] as const)(
    "titles the axis of the amounts of both charts with the currency (%s), none when it is unknown [WF-REF-0140-A]",
    (currency, title) => {
      const curves = example(
        "portfolio_cost_curve_payment_delays",
      ) as Schemas["PortfolioCostCurve"];
      charts.props = [];
      render(
        <CurrencyProvider currency={currency}>
          {inLanguage(
            <>
              <PortfolioCurveChart curves={curves} scope={curves.scope} />
              <CashOutChart months={curves.cash_out_by_month ?? []} scope={curves.scope} />
            </>,
          )}
        </CurrencyProvider>,
      );
      expect(charts.props).toHaveLength(2);
      for (const props of charts.props) {
        const axis = props.option(PALETTE).yAxis;
        if (title === undefined) {
          expect(axis).not.toHaveProperty("name");
        } else {
          expect(axis).toMatchObject(title);
        }
      }
    },
  );

  it("reads the curves of the portfolio across the plot by light dashes, their ordinate without line nor tick [US-2160]", () => {
    const curves = example("portfolio_cost_curve") as Schemas["PortfolioCostCurve"];
    charts.props = [];
    render(inLanguage(<PortfolioCurveChart curves={curves} scope={curves.scope} />));
    expect(charts.props.at(-1)?.option(PALETTE).yAxis).toMatchObject({
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: PALETTE.grid, type: "dashed" } },
    });
  });

  it("ends the step of the last month at the first of the next", () => {
    expect(monthAfter("2026-09")).toBe("2026-10");
    expect(monthAfter("2026-12")).toBe("2027-01");
  });

  it("draws the last month of each part to the first of the next, unmarked, on an axis that runs there", () => {
    const curves = example("portfolio_cost_curve_payment_delays") as Schemas["PortfolioCostCurve"];
    const months = curves.cash_out_by_month ?? [];
    charts.props = [];
    render(inLanguage(<CashOutChart months={months} scope={curves.scope} />));
    const option = charts.props.at(-1)?.option(PALETTE);
    const last = months.at(-1);
    const series = [option?.series].flat() as { data: unknown[] }[];
    expect(series.map((each) => each.data.at(-1))).toEqual([
      { value: ["2026-12-01T00:00:00Z", last?.past], symbol: "none" },
      { value: ["2026-12-01T00:00:00Z", last?.forecast], symbol: "none" },
    ]);
    // The axis is that of the months alone, whose ticks run past the first of the month after
    // the latest already: the end of the last step is not added to them.
    const ticks = monthTicks(
      months.map((month) => planningInstant(month.month)),
      true,
    );
    expect(option?.xAxis).toMatchObject({ min: ticks[0], max: ticks.at(-1) });
    expect(ticks.at(-1)).toBeGreaterThanOrEqual(Date.UTC(2026, 11, 1));
  });

  it("reaches down to a month of net negative cash-out, where the indices start from zero", () => {
    const credit = example("portfolio_cost_curve_credit") as Schemas["PortfolioCostCurve"];
    const performance = example("volume/portfolio_performance") as Schemas["PortfolioPerformance"];
    charts.props = [];
    render(
      inLanguage(<CashOutChart months={credit.cash_out_by_month ?? []} scope={credit.scope} />),
    );
    render(
      inLanguage(<QuarterlyChart quarters={performance.quarterly} scope={performance.scope} />),
    );
    const [cashOut, quarterly] = charts.props.map((props) => props.option(PALETTE));
    expect(cashOut?.yAxis).not.toHaveProperty("min");
    expect(quarterly?.yAxis).toMatchObject({ min: 0 });
    const figure = screen.getByRole("figure", { name: "Décaissements par mois" });
    expect(within(figure).getByRole("row", { name: /décembre 2025/ })).toHaveTextContent(
      `-2${NARROW}546${NARROW}166,40`,
    );
  });

  it("exports each chart as a PNG image that names the perimeter the server retained and its date of calculation (#312)", () => {
    const performance = example("volume/portfolio_performance") as Schemas["PortfolioPerformance"];
    const curves = example("portfolio_cost_curve_payment_delays") as Schemas["PortfolioCostCurve"];
    const value = example("volume/portfolio_value") as { scope: Schemas["PortfolioScope"] };
    const workload = example("portfolio_workload_org_node") as Schemas["PortfolioWorkload"];
    charts.props = [];
    render(inLanguage(<QuarterlyChart quarters={performance.quarterly} scope={value.scope} />));
    render(inLanguage(<PortfolioCurveChart curves={curves} scope={workload.scope} />));
    render(
      inLanguage(
        <CashOutChart months={curves.cash_out_by_month ?? []} scope={curves.scope} />,
        "en",
      ),
    );
    expect(charts.props.map((props) => props.exported?.())).toEqual([
      {
        title: "Évolution trimestrielle des indices du portefeuille",
        subtitle: `En cours et Chiffrage · 300${NARROW}projets · période du 4 juin 2025 au 3 juin 2026 · calculé au 3 juin 2026`,
        fileName: "evolution-des-indices-portefeuille-2026-06-03.png",
      },
      {
        title: "Décaissements cumulés du portefeuille",
        subtitle: `En cours et Chiffrage · 300${NARROW}projets · calculé au 3 juin 2026 · Main-d’œuvre de Direction technique et de ses descendants`,
        fileName: "decaissements-cumules-portefeuille-2026-06-03.png",
      },
      {
        title: "Cash-out of the portfolio by month",
        subtitle:
          "In progress and Pricing · 300 projects · period from 4 Jun 2025 to 3 Jun 2026 · calculated on 3 Jun 2026",
        fileName: "cash-out-by-month-portfolio-2026-06-03.png",
      },
    ]);
    expect(
      screen.getAllByRole("button", { name: /^(Exporter en PNG|Export as PNG)$/ }),
    ).toHaveLength(3);
  });
});
