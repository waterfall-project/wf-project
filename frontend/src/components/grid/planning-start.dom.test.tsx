// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { example, type FakeClient, fakeClient, type Problem } from "@/test/fixtures";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE_ROUTE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}";
// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const LABEL = "Structure principale";
const planning = example("nodes_planning") as NodeList;
const ADVANCED = "volume/structure_planning_start_advanced";

/** The planning on the structure of the witness, whose planning starts on 2 March 2026. */
function grid({
  editable = true,
  locale = "fr",
  startEditable = true,
}: {
  readonly editable?: boolean;
  readonly locale?: Locale;
  readonly startEditable?: boolean;
} = {}) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={STRUCTURE}
        structureVersion={1}
        planningStart={{ on: "2026-03-02", label: LABEL, editable: editable && startEditable }}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        editable={editable}
      />
    </NextIntlClientProvider>
  );
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answer: Parameters<typeof fakeClient>[0]): FakeClient {
  const client = fakeClient(answer);
  server.client = client;
  return client;
}

/** The bodies of the writes of the structure the grid sent. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === STRUCTURE_ROUTE).map((call) => call.body);
}

/** Open the menu « Réglages du planning » of the bar, which holds the date and its command. */
async function openMenu(locale: Locale = "fr") {
  await userEvent.click(
    screen.getByRole("button", {
      name: locale === "fr" ? "Réglages du planning" : "Planning settings",
    }),
  );
  return screen.getByRole("dialog", {
    name: locale === "fr" ? "Réglages du planning" : "Planning settings",
  });
}

/** Open the form of the date, type a date in it and confirm. */
async function change(date: string) {
  if (screen.queryByRole("dialog", { name: "Réglages du planning" }) === null) {
    await openMenu();
  }
  if (screen.queryByRole("form", { name: "Modifier…" }) === null) {
    await userEvent.click(screen.getByRole("button", { name: "Modifier…" }));
  }
  const form = screen.getByRole("form", { name: "Modifier…" });
  fireEvent.change(within(form).getByLabelText("Date de début de planning"), {
    target: { value: date },
  });
  await userEvent.click(within(form).getByRole("button", { name: "Confirmer la date" }));
}

beforeEach(() => {
  forgetMessages();
  refresh.mockReset();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the planning start date of the grid of the planning", () => {
  it.each([
    { locale: "fr", said: "02/03/2026" },
    { locale: "en", said: "02/03/2026" },
  ] as const)(
    "presents the date of the structure as the server gives it, in the menu of the bar, in $locale [US-4280] [WF-PLA-0020-A]",
    async ({ locale, said }) => {
      serve({});
      render(grid({ locale, editable: false }));
      const menu = await openMenu(locale);
      expect(menu).toHaveTextContent(said);
      expect(within(menu).getByText(said)).toHaveAttribute("datetime", "2026-03-02");
      // Read only: the structure does not list `edit_planning`, and no command is offered.
      expect(within(menu).queryByRole("button")).toBeNull();
    },
  );

  it("offers no change of the date on a structure the page says has none of its own, the grid being entered [US-4280] [US-3140] [WF-PLA-0020-A]", async () => {
    serve({});
    render(grid({ editable: true, startEditable: false }));
    const menu = await openMenu();
    expect(menu).toHaveTextContent("02/03/2026");
    expect(within(menu).queryByRole("button")).toBeNull();
  });

  it("holds no line of its own above the grid: the date is in the menu of the bar, and in the tooltip of its button [US-4280]", async () => {
    serve({});
    render(grid());
    expect(screen.queryByRole("region", { name: "Date de début de planning" })).toBeNull();
    expect(screen.queryByText("Date de début de planning", { exact: false })).toBeNull();
    const button = screen.getByRole("button", { name: "Réglages du planning" });
    // The bar holds it, among its other menus.
    expect(button.closest("[data-grid-toolbar]")).not.toBeNull();
    await userEvent.hover(button);
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Date de début de planning : 02/03/2026",
    );
  });

  it.each([
    { locale: "fr", name: "Début" },
    { locale: "en", name: "Start" },
  ] as const)(
    "marks the start date « $name » on the axis of the Gantt, at the place of its day, in $locale [US-4280]",
    ({ locale, name }) => {
      serve({});
      const { container } = render(grid({ locale, editable: false }));
      const mark = container.querySelector("[data-start-mark]");
      expect(mark).not.toBeNull();
      expect(mark).toHaveTextContent(new RegExp(`^${name}$`));
      const line = mark?.querySelector("line");
      const x = Number(line?.getAttribute("x1"));
      // The axis of the witness runs from 1 March to 1 May (61 days): the stroke stands at the
      // start of 2 March, a day after the axis begins, and the name beside it.
      expect(line?.getAttribute("x2")).toBe(line?.getAttribute("x1"));
      expect(x).toBeGreaterThan(0);
      expect(mark?.querySelector("text")).toHaveAttribute("x", String(x));
      // The axis of the test is drawn 400 pixels wide: one day of its 61.
      expect(x).toBeCloseTo(400 / 61, 3);
    },
  );

  it("names the command of the menu « Modifier… », its form too [US-4280]", async () => {
    serve({});
    render(grid());
    const menu = await openMenu();
    await userEvent.click(within(menu).getByRole("button", { name: "Modifier…" }));
    expect(within(menu).getByRole("form", { name: "Modifier…" })).toBeInTheDocument();
  });

  it("names the command « Change… » in English [US-4280]", async () => {
    serve({});
    render(grid({ locale: "en" }));
    const menu = await openMenu("en");
    expect(within(menu).getByRole("button", { name: "Change…" })).toBeInTheDocument();
  });

  it("keeps the status of the change in the menu while it stays open, the confirmation closed [US-4280] [WF-PLA-0020-A]", async () => {
    serve({ [STRUCTURE_ROUTE]: ADVANCED });
    render(grid());
    await change("2026-02-23");
    const menu = screen.getByRole("dialog", { name: "Réglages du planning" });
    expect(
      await within(menu).findByText("La date de début de planning est le 23/02/2026."),
    ).toBeVisible();
    expect(within(menu).queryByRole("form")).toBeNull();
  });

  it("shows the date written in the tooltip once the menu is closed, whose status goes with it [US-4280] [WF-PLA-0020-A]", async () => {
    serve({ [STRUCTURE_ROUTE]: ADVANCED });
    render(grid());
    await change("2026-02-23");
    await screen.findByText("La date de début de planning est le 23/02/2026.");
    // The menu is modal: while it is open, it hides the rest of the page from the tree of access.
    const button = screen.getByRole("button", { name: "Réglages du planning", hidden: true });
    // What proves it modal, and not merely open (#6081): the page around it is hidden.
    expect(button.closest('[aria-hidden="true"]')).not.toBeNull();
    // Escape closes the form first, the menu then.
    await userEvent.keyboard("{Escape}{Escape}");
    // Radix unmounts the content: the status goes, the date written stays where the menu says it.
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Réglages du planning" })).toBeNull();
    });
    expect(button.closest('[aria-hidden="true"]')).toBeNull();
    expect(screen.queryByText("La date de début de planning est le 23/02/2026.")).toBeNull();
    await userEvent.unhover(button);
    await userEvent.hover(button);
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Date de début de planning : 23/02/2026",
    );
    await userEvent.click(button);
    expect(screen.getByRole("dialog", { name: "Réglages du planning" })).toHaveTextContent(
      "23/02/2026",
    );
  });

  it("writes the date with the version of the structure read, and shows the date the server answered [WF-PLA-0020-A]", async () => {
    const client = serve({ [STRUCTURE_ROUTE]: ADVANCED });
    render(grid());
    // The week before, as the example of the witness advances it.
    await change("2026-02-23");
    expect(
      await screen.findByText("La date de début de planning est le 23/02/2026."),
    ).toBeVisible();
    expect(written(client)).toEqual([{ planning_start_on: "2026-02-23", lock_version: 1 }]);
    // The page is read anew, for the tasks the server redates; meanwhile the date answered shows.
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(
      within(screen.getByRole("dialog", { name: "Réglages du planning" })).getByText("23/02/2026"),
    ).toBeInTheDocument();
  });

  it("sends nothing for the date it already bears, and none that is not a date [US-4280] [WF-PLA-0020-A]", async () => {
    const client = serve({ [STRUCTURE_ROUTE]: ADVANCED });
    render(grid());
    await change("2026-03-02");
    await change("");
    expect(written(client)).toEqual([]);
  });

  it("says a day without a working hour, naming the next working day, and writes nothing [US-4280] [WF-PLA-0020-A]", async () => {
    const problem = example("structure_start_non_working_day") as Problem & {
      readonly status: 422;
    };
    const client = serve({ [STRUCTURE_ROUTE]: { problem } });
    render(grid());
    // The Saturday of the example.
    await change("2026-12-19");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(
      /^Les données saisies ne sont pas valides\. Le samedi 19 décembre n’est pas travaillé sur le calendrier par défaut ; saisis le lundi 21 décembre\./,
    );
    // Said with the field: in the form that holds it, the field and the refusal together.
    const form = screen
      .getByLabelText("Date de début de planning", { selector: "input" })
      .closest("form");
    expect(form).toContainElement(alert);
    expect(written(client)).toEqual([{ planning_start_on: "2026-12-19", lock_version: 1 }]);
    // Nothing is applied: the date read stays, and the page is not read anew.
    expect(
      within(screen.getByRole("dialog", { name: "Réglages du planning" })).getByText("02/03/2026"),
    ).toBeInTheDocument();
    expect(refresh).not.toHaveBeenCalled();
  });
});
