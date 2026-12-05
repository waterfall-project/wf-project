// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient, held, type Problem } from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { breakdownItems, type WorkBreakdownReading } from "./planning-attachment";
import { PlanningGrid } from "./planning-grid";

// The entry of a cell left, or composed (US-3930): the server of Next, as far as the grid needs
// it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
const rowOf = (label: string) =>
  estimate.items.findIndex((node) => (node.task?.label ?? node.estimate_line?.label) === label);
// The line of labour « Raccordement des borniers », and the disbursement « Borniers ».
const LABOUR = rowOf("Raccordement des borniers");
const DISBURSEMENT = rowOf("Borniers");

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({ [LINE]: "estimate_line_updated", [TASK]: "task_renamed" });
  server.client = client;
  return client;
}

/** The grid of the estimate, open to entry, in French, over the nodes given. */
function grid(nodes: NodeList = estimate) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={{ sort: undefined, search: undefined, size: undefined }}
        filters={{}}
        preferences={SHOWN}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The writes of a line the grid sent. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === LINE);
}

beforeEach(() => {
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  releaseReading();
  router.refresh.mockReset();
  vi.restoreAllMocks();
});

describe("an entry left or composed", () => {
  it("leaves a cell at its value when an invalid entry is left by a click, and notes the abandon with the text typed [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    const before = cell(LABOUR, "hours").textContent;
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5");
    // A click elsewhere: the focus is not held.
    await userEvent.click(cell(0, "label"));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveTextContent(before);
    expect(written(client)).toEqual([]);
    const [message, ...others] = readMessages().messages;
    expect(others).toEqual([]);
    expect(message?.tone).toBe("refusal");
    expect(message?.sentence).toContain("« 12.5 »");
    expect(message?.sentence).toContain("Charge (h)");
    expect(message?.detail).toMatch(/Ce n’est pas un nombre/u);
  });

  it("notes the abandon of an amount of three decimals left elsewhere, and writes nothing [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "unit_disbursement").focus();
    await userEvent.keyboard("3,456");
    // No reading here: the focus given elsewhere, as a click gives it, closes the field at once.
    await act(async () => {
      cell(0, "label").focus();
      await Promise.resolve();
    });
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(written(client)).toEqual([]);
    expect(readMessages().messages.map((message) => message.sentence)).toEqual([
      expect.stringContaining("« 3,456 »"),
    ]);
  });

  it("notes no abandon of an entry validated by a click, nor of one abandoned by Escape [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{F2}{Escape}");
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    await userEvent.click(cell(0, "label"));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(readMessages().messages).toEqual([]);
  });

  it("opens an empty entry on a dead key, takes the focus, and prevents nothing of the key [WF-IHM-0040-A] [US-3930]", () => {
    serve();
    render(grid());
    cell(LABOUR, "label").focus();
    // The composition itself — « ^ » then « e » making « ê » — is the browser's: jsdom does not
    // replay it (noted in the file of the EPIC); this proves what the grid does of the key.
    expect(fireEvent.keyDown(cell(LABOUR, "label"), { key: "Dead" })).toBe(true);
    const field = screen.getByRole("textbox", { name: "Libellé" });
    expect(field).toHaveFocus();
    expect(field).toHaveValue("");
  });

  /**
   * A write lost once sent has the grid read anew, held; an entry of the days of payment is then
   * left by a click. `focus()` gives the focus as the click does: a click of `userEvent` waits for
   * the render that the reading held suspends.
   */
  async function leftWhileReading() {
    const lost = held();
    server.client = createApiClient({
      address: "http://fake.invalid",
      fetch: () => lost.until.then(() => Promise.reject(new TypeError("fetch failed"))),
    });
    holdReading(router.refresh);
    const view = render(grid(), { wrapper: Reading });
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Tab}3");
    const client = serve();
    await act(async () => {
      lost.release();
      await Promise.resolve();
    });
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalled();
    });
    await act(async () => {
      cell(0, "label").focus();
      await Promise.resolve();
    });
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(written(client)).toEqual([]);
    return { client, view };
  }

  it("keeps a valid entry left by a click while the grid is read anew, and sends it once the reading is back [WF-IHM-0040-A] [US-3910]", async () => {
    // #5607: it was abandoned without a word, where Enter kept it.
    const { client } = await leftWhileReading();
    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    await vi.waitFor(() => {
      expect(written(client).map((call) => call.body)).toEqual([
        expect.objectContaining({ payment_delay_days: 3 }),
      ]);
    });
    expect(readMessages().messages.filter((message) => message.sentence.includes("« 3 »"))).toEqual(
      [],
    );
  });

  /** The abandons the history of the messages notes (the connection lost is another message). */
  const abandons = () =>
    readMessages().messages.filter((message) => message.sentence.startsWith("Saisie abandonnée"));

  it("notes the abandon of a value kept while the grid is read anew, the row gone when the reading is back [WF-IHM-0040-A] [US-3910] [#4438]", async () => {
    const { client, view } = await leftWhileReading();
    const without = { ...estimate, items: estimate.items.filter((_, index) => index !== LABOUR) };
    await act(async () => {
      view.rerender(grid(without));
      await Promise.resolve();
    });
    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    expect(written(client)).toEqual([]);
    const [message, ...others] = abandons();
    expect(others).toEqual([]);
    expect(message?.sentence).toContain("« 3 »");
    expect(message?.detail).toBe("La ligne a disparu pendant la relecture de la grille.");
  });

  it("notes the abandon of a value kept while the grid is read anew, the grid unmounted meanwhile [WF-IHM-0040-A] [US-3910] [#4438]", async () => {
    const { client, view } = await leftWhileReading();
    view.unmount();
    expect(written(client)).toEqual([]);
    const [message, ...others] = abandons();
    expect(others).toEqual([]);
    expect(message?.sentence).toContain("« 3 »");
    expect(message?.detail).toBe("La grille a été fermée pendant la relecture.");
  });

  it("keeps open at Tab an invalid entry, says why, and writes nothing, as at Enter [FGR-11] [WF-IHM-0040-A] [US-3930]", async () => {
    // « Entrée et Tab gardent la saisie et disent pourquoi » (#4438): only a click, or a focus
    // given elsewhere, abandons an entry.
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5{Tab}");
    const field = screen.getByRole("textbox", { name: "Charge (h)" });
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveValue("12.5");
    expect(written(client)).toEqual([]);
    expect(readMessages().messages).toEqual([]);
    // The reason is told where the person reads it, as at Enter.
    expect(field).toHaveAccessibleDescription(
      "Ce n’est pas un nombre : saisissez-le comme 1\u202F234,5.",
    );
  });

  it("notes no abandon of an entry refused at Enter, corrected, then left by a click: the corrected value is written [WF-IHM-0040-A] [US-3930]", async () => {
    // #5610: the reason of a refusal is kept for the abandon that may follow; a later validation
    // forgets it.
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5{Enter}");
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    await userEvent.keyboard("{Control>}a{/Control}15");
    await userEvent.click(cell(0, "label"));
    await vi.waitFor(() => {
      expect(written(client).map((call) => call.body)).toEqual([
        expect.objectContaining({ hours: "15" }),
      ]);
    });
    expect(readMessages().messages).toEqual([]);
  });

  it("notes no abandon of an entry elsewhere, valid, left by a click after a refused entry whose row a reading took away [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    const view = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5{Enter}");
    // The reading anew no longer holds the row: its entry closes, unvalidated, unnoted.
    const without = { ...estimate, items: estimate.items.filter((_, index) => index !== LABOUR) };
    view.rerender(grid(without));
    expect(screen.queryByRole("textbox")).toBeNull();
    const borniers = without.items.findIndex((node) => node.estimate_line?.label === "Borniers");
    cell(borniers, "quantity").focus();
    await userEvent.keyboard("3");
    await userEvent.click(cell(0, "label"));
    await vi.waitFor(() => {
      expect(written(client).map((call) => call.body)).toEqual([
        expect.objectContaining({ quantity: "3" }),
      ]);
    });
    // The answer of the example names another line, which the history may tell; no abandon.
    expect(
      readMessages().messages.filter((message) => message.sentence.startsWith("Saisie abandonnée")),
    ).toEqual([]);
  });

  it("notes the abandon of the picker left by a click without a category, which may not be left blank [WF-IHM-0040-A] [US-3930]", async () => {
    // #5610: `abandon(false)` of the picker notes the validation refused, as the field does.
    const client = serve();
    const read = structuredClone(estimate);
    const line = read.items[DISBURSEMENT]?.estimate_line;
    if (line !== undefined && line !== null) {
      line.cost_category_id = null as unknown as string;
    }
    render(grid(read));
    cell(DISBURSEMENT, "cost_category").focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("group", { name: "Catégorie" })).toBeInTheDocument();
    await userEvent.click(cell(0, "label"));
    expect(screen.queryByRole("group", { name: "Catégorie" })).toBeNull();
    expect(written(client)).toEqual([]);
    const [message, ...others] = readMessages().messages;
    expect(others).toEqual([]);
    expect(message?.tone).toBe("refusal");
    expect(message?.sentence).toContain("Catégorie");
    expect(message?.detail).toBe("Cette cellule ne peut pas rester vide.");
  });

  it("writes an entry open to the row it was typed in when a reading moves the row, at Enter [WF-IHM-0040-A] [US-3910] [#5605]", async () => {
    const client = serve();
    const view = render(grid());
    const id = estimate.items[LABOUR]?.node_id;
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    // A reading anew takes a row before away: the row of the entry moves up, the field stays open.
    const without = { ...estimate, items: estimate.items.filter((_, index) => index !== 0) };
    view.rerender(grid(without));
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("15");
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.path).toContain(id);
    expect(written(client)[0]?.body).toEqual(expect.objectContaining({ hours: "15" }));
    // Enter goes down from the row the entry is in now, one up from where it was typed.
    expect(cell(LABOUR, "hours")).toHaveAttribute("tabindex", "0");
  });

  it("does not validate an entry on the Enter of a composition [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "label").focus();
    await userEvent.keyboard("a");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    fireEvent.keyDown(field, { key: "Enter", isComposing: true });
    expect(screen.getByRole("textbox", { name: "Libellé" })).toBe(field);
    expect(written(client)).toEqual([]);
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
  });
});

// The row of a number, which the grid asks of the server when it does not know it.
const ROW =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rows/{row_number}";
const NO_ROW = { problem: example("row_number_unknown") as Problem & { readonly status: 404 } };
const UNAVAILABLE = (
  example("system_status_backup_failed") as components["schemas"]["SystemStatus"]
).last_backup?.problem as Problem & { readonly status: 503 };
const nested = example("nodes_nested") as NodeList;
const breakdown = breakdownItems(example("work_breakdown") as WorkBreakdownReading);

describe("an entry of predecessors left by a click", () => {
  /** The grid of the planning, and the row of the task « Montage des armoires sur site ». */
  function planning(): number {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PlanningGrid
          nodes={nested}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{ kinds: ["task"] }}
          query={{ sort: undefined, search: undefined, size: undefined }}
          preferences={{
            hidden_columns: ["timelines", "gantt"],
            known_columns: PLANNING_GRID.columns.map((column) => column.key),
          }}
          undoable
          editable
          breakdown={breakdown}
        />
      </NextIntlClientProvider>,
    );
    return nested.items.findIndex((node) => node.task?.label === "Montage des armoires sur site");
  }

  it("keeps open at Enter an entry whose rows, asked, the server could not name, and notes its abandon once when it is left [WF-IHM-0040-A] [US-3930]", async () => {
    // #5610: the rows asked, still unnamed, the entry is not validated (`askFirst` without asking).
    server.client = fakeClient({ [ROW]: [{ problem: UNAVAILABLE }, { problem: UNAVAILABLE }] });
    const row = planning();
    cell(row, "predecessors").focus();
    await userEvent.keyboard("999{Enter}");
    const field = screen.getByRole("textbox", { name: "Prédécesseurs" });
    await vi.waitFor(() => {
      expect(field).toHaveAttribute("aria-invalid", "true");
    });
    expect(field).not.toHaveAttribute("readonly");
    expect(screen.getByRole("alert")).toHaveTextContent(/n’a pu être vérifié/u);
    expect(readMessages().messages).toEqual([]);
    await userEvent.click(cell(0, "label"));
    await vi.waitFor(() => {
      expect(readMessages().messages).toHaveLength(1);
    });
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(readMessages().messages[0]?.detail).toMatch(/n’a pu être vérifié/u);
  });

  it.each([
    {
      name: "a row the server says does not exist",
      answers: { [ROW]: NO_ROW },
      detail: /Aucune tâche de la structure ne porte l’un de ces numéros/u,
    },
    {
      name: "a row the server could not be asked for",
      answers: { [ROW]: { problem: UNAVAILABLE } },
      detail: /n’a pu être vérifié/u,
    },
  ])(
    "notes the abandon of « 999 » with its reason, $name [WF-IHM-0040-A] [US-3930]",
    async ({ answers, detail }) => {
      server.client = fakeClient(answers);
      const row = planning();
      cell(row, "predecessors").focus();
      await userEvent.keyboard("999");
      await userEvent.click(cell(0, "label"));
      await vi.waitFor(() => {
        expect(readMessages().messages).toHaveLength(1);
      });
      expect(screen.queryByRole("textbox")).toBeNull();
      const [message] = readMessages().messages;
      expect(message?.tone).toBe("refusal");
      expect(message?.sentence).toContain("« 999 »");
      expect(message?.sentence).toContain("Prédécesseurs");
      expect(message?.detail).toMatch(detail);
    },
  );
});
