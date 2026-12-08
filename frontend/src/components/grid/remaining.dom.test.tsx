// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { Problem } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import type { NodeFilters, NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";
import { REMAINING_GRID, REMAINING_SORT_COLUMNS } from "./remaining";
import { RemainingGrid } from "./remaining-grid";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
const push = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push, refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/remaining",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const REMAINING =
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/remaining";
const NODES = "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The rows of the estimate of the witness, by their index: the wiring of the cabinets, started,
// its line of labour, its disbursement and its provision; the factory acceptance, a milestone not
// started; a line of a task completed.
const WIRING = 1;
const LABOUR = 2;
const DISBURSEMENT = 3;
const PROVISION = 4;
const ACCEPTANCE = 5;
const COMPLETED_LINE = 8;
// A line the occurrence of a risk merged into the current revision after its previous review.
const MERGED_LINE = 10;
// The rows of the studies of the witness: the operator desks, started and past their finish.
const DESKS = 3;
// The columns of the task alone the grid shows: the contract accepts a sort by them, but the sort
// of the server, of the lines under each task, would change nothing there (WF-IHM-0060, #526).
const TASK_ALONE = ["progress", "finish"];

/** Serve the fake back, and give it back to read its calls. */
function serve(
  answer: Parameters<typeof fakeClient>[0][typeof REMAINING] = "remaining_reestimated",
): FakeClient {
  const client = fakeClient({
    [REMAINING]: answer,
    [NODES]: "nodes_estimate",
    // A header that sorts keeps the sort in the preferences of the account.
    "PATCH /me/preferences": "preferences",
  });
  server.client = client;
  return client;
}

/** The grid of the remaining to commit on an answer, in French. */
function grid(
  nodes: NodeList = example("nodes_estimate") as NodeList,
  {
    editable = true,
    filters = { progress: ["started"] },
  }: { editable?: boolean; filters?: NodeFilters } = {},
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RemainingGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={filters}
        editable={editable}
        query={NO_QUERY}
        preferences={undefined}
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

/** The re-estimations the grid sent: what was written. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === REMAINING).map((call) => call.body);
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("the grid of the remaining to commit", () => {
  it("keeps the sort of the columns of the lines, a tree whose lines the server sorts under each task, unlike the planning", () => {
    // The planning sorts none of its columns (WF-IHM-0060-A, #525); the remaining to commit, as the
    // estimate, sorts each column of the lines the contract names, and none of the task alone.
    expect(REMAINING_SORT_COLUMNS).toEqual(
      REMAINING_GRID.columns.flatMap((column) =>
        column.contract === undefined || TASK_ALONE.includes(column.key) ? [] : [column.contract],
      ),
    );
    expect(REMAINING_SORT_COLUMNS).toContain("reestimated_amount");
    serve();
    render(grid());
    const table = screen.getByRole("treegrid", { name: "Grille de reste à engager" });
    const header = within(table).getByRole("columnheader", { name: "Calculé Montant réestimé" });
    expect(within(header).getByRole("button")).toBeInTheDocument();
  });

  it("offers no sort on the progress nor the finish of a task, which the server leaves in the order of the tree (#526)", async () => {
    // The server sorts the lines under each task alone (WF-IHM-0060): a sort by a column of the
    // task alone would change nothing, and the grid does not present it. The columns keep the
    // column of the contract they show where the contract names one (WF-PLA-0080: the state is a
    // visual mark, not a column, so the progress names none).
    push.mockClear();
    const client = serve();
    render(grid());
    const table = screen.getByRole("treegrid", { name: "Grille de reste à engager" });
    for (const name of ["Avancement", "Fin"]) {
      const header = within(table).getByRole("columnheader", { name });
      expect(within(header).queryByRole("button")).toBeNull();
      expect(header).not.toHaveAttribute("aria-sort");
      expect(header.getAttribute("aria-keyshortcuts") ?? "").not.toContain("Enter");
      header.focus();
      await userEvent.keyboard("{Enter} ");
    }
    expect(push).not.toHaveBeenCalled();
    expect(client.calls).toEqual([]);
    // Enter on a column of the lines sorts it.
    const budgeted = within(table).getByRole("columnheader", { name: "Calculé Montant budgété" });
    budgeted.focus();
    await userEvent.keyboard("{Enter}");
    expect(push).toHaveBeenCalledTimes(1);
    expect(String(push.mock.calls[0]?.[0])).toContain("sort_by=budgeted_amount");
    const taskAlone = REMAINING_GRID.columns.filter((column) => TASK_ALONE.includes(column.key));
    expect(taskAlone.map((column) => column.contract)).toEqual([undefined, "finish"]);
  });

  it("shows no sort by a column of the task alone the address would still ask", () => {
    // A sort by the finish handed down anyway is shown on no header.
    serve();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <RemainingGrid
          nodes={example("nodes_estimate") as NodeList}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{ progress: ["started"] }}
          editable
          query={{
            sort: { column: "finish", order: "desc" },
            search: undefined,
            size: undefined,
          }}
          preferences={undefined}
        />
      </NextIntlClientProvider>,
    );
    const table = screen.getByRole("treegrid", { name: "Grille de reste à engager" });
    for (const header of within(table).getAllByRole("columnheader")) {
      expect(header).not.toHaveAttribute("aria-sort");
    }
  });

  it("presents of each line its budgeted amount, its figures and its amount re-estimated before and now, the amounts computed [WF-RAE-0040-A]", async () => {
    // Les montants et les grandeurs sont présents pour chaque ligne, au reste à engager précédent
    // et courant: the figures at the previous one first, then those of now (#424).
    serve();
    const { container } = render(grid());
    const table = screen.getByRole("treegrid", { name: "Grille de reste à engager" });
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((header) => header.textContent);
    expect(headers.filter((name) => /Montant|Qté|Charge|Débours|Réestimé/.test(name))).toEqual([
      expect.stringMatching(/Montant budgété$/),
      "Qté à la revue précédente",
      "Charge (h) à la revue précédente",
      "Débours unit. à la revue précédente",
      expect.stringMatching(/Réestimé à la revue précédente$/),
      "Qté",
      "Charge (h)",
      "Débours unit.",
      expect.stringMatching(/Montant réestimé$/),
    ]);
    for (const name of [
      "Libellé",
      "Avancement",
      "Fin",
      "Fin dépassée",
      "Calculé Montant budgété",
      "Qté à la revue précédente",
      "Charge (h) à la revue précédente",
      "Débours unit. à la revue précédente",
      "Calculé Réestimé à la revue précédente",
      "Qté",
      "Charge (h)",
      "Débours unit.",
      "Calculé Montant réestimé",
    ]) {
      expect(within(table).getByRole("columnheader", { name })).toBeInTheDocument();
    }
    // The figures at the previous remaining to commit, kept by the server and never computed nor
    // entered: those of the reference marked on 1 February, the previous review — the hours of
    // the labour, the unit disbursements of the terminal blocks and of the provision, the latter
    // the one figure the review has changed since, 250 000 then, 500 000 now.
    expect(cell(LABOUR, "previous_quantity")).toHaveTextContent(/^1$/);
    expect(cell(LABOUR, "previous_hours")).toHaveTextContent(/^12,5$/);
    expect(cell(LABOUR, "previous_unit_disbursement")).toHaveTextContent(/^$/);
    expect(cell(DISBURSEMENT, "previous_unit_disbursement")).toHaveTextContent(/^1\s271,60$/);
    expect(cell(PROVISION, "previous_unit_disbursement")).toHaveTextContent(/^250\s000,00$/);
    expect(cell(PROVISION, "unit_disbursement")).toHaveTextContent(/^500\s000,00$/);
    // A line merged by the occurrence of a risk after that review has none.
    expect(cell(MERGED_LINE, "unit_disbursement")).toHaveTextContent(/^80,00$/);
    for (const column of ["previous_quantity", "previous_hours", "previous_unit_disbursement"]) {
      expect(cell(MERGED_LINE, column)).toHaveTextContent(/^$/);
      expect(cell(LABOUR, column)).toHaveAttribute("aria-readonly", "true");
    }
    // The provision of the risk of rewiring: budgeted at the 250 000 the reference knew,
    // re-estimated at its 500 000 now, at its 250 000 by the previous review, the reference marked
    // on 1 February — an amount as the grid writes one, computed.
    expect(cell(PROVISION, "budgeted_amount")).toHaveTextContent(/250\s000,00$/);
    expect(cell(PROVISION, "reestimated_amount")).toHaveTextContent(/500\s000,00$/);
    expect(cell(PROVISION, "previous_reestimated_amount")).toHaveAccessibleName(
      /^Calculé 250\s000,00$/,
    );
    expect(cell(LABOUR, "previous_reestimated_amount")).toHaveTextContent(/^1\s000,00$/);
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    expect(cell(DISBURSEMENT, "unit_disbursement")).toHaveTextContent(/^1\s271,60$/);
    // A task: its progress named, its finish shown; no figure of a line.
    expect(within(cell(WIRING, "progress")).getByRole("img", { name: "Démarrée" })).toBeVisible();
    expect(cell(WIRING, "finish")).toHaveTextContent("30/06/2026");
    expect(within(cell(ACCEPTANCE, "progress")).getByRole("img", { name: "Non démarrée" })).toBe(
      within(cell(ACCEPTANCE, "progress")).getByRole("img"),
    );
    // The totals of the answer, never a sum of the rows.
    expect(within(table).getAllByRole("row").at(-1)).toHaveTextContent(
      /^Total — 6 tâches, 5 lignes.*252\s271,60.*12,5.*502\s471,60$/,
    );
    await expectAccessible(container);
  });

  it("re-estimates a figure of a line, the amount following as the server answers it and never entered [WF-RAE-0040-A]", async () => {
    // La saisie d'une charge de 80 heures sur une ligne budgétée à 100 heures donne un montant
    // réestimé de 80 fois le taux ; le montant n'est pas saisissable. Here 10 h on a line budgeted
    // at 12.5 h, the same ratio of four fifths: 10 times the rate of 80.00, 800.00, as the server
    // answers it.
    const client = serve();
    render(grid());
    expect(cell(LABOUR, "reestimated_amount")).toHaveAttribute("aria-readonly", "true");
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    const field = screen.getByRole("textbox", { name: "Charge (h)" });
    expect(field).toHaveValue("12,5");
    await userEvent.clear(field);
    await userEvent.keyboard("10{Enter}");
    await vi.waitFor(() => {
      expect(cell(LABOUR, "reestimated_amount")).toHaveTextContent(/800,00$/);
    });
    expect(written(client)).toEqual([
      { reestimated_amount_basis: { hours: "10" }, lock_version: 1 },
    ]);
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^10$/);
    // The previous review stays as it was read: what is entered now never rewrites it
    // (WF-RAE-0040).
    expect(cell(LABOUR, "previous_hours")).toHaveTextContent(/^12,5$/);
    expect(cell(LABOUR, "previous_reestimated_amount")).toHaveTextContent(/^1\s000,00$/);
    expect(cell(WIRING, "reestimated_amount")).toHaveTextContent(/502\s071,60$/);
    // The totals of the reading, narrowed to the tasks started, read anew by the same request —
    // never those of the whole structure the write answered.
    await vi.waitFor(() => {
      expect(client.calls.filter((call) => call.route === NODES)).toHaveLength(1);
    });
    const read = client.calls.find((call) => call.route === NODES);
    expect(Object.fromEntries(read?.query ?? [])).toEqual({
      progress: "started",
      fields: "node_id",
    });
    expect(screen.getByRole("treegrid").querySelector("tfoot")).not.toHaveTextContent(
      /121\s334,56/,
    );
  });

  it("marks the lines that bear a deactivated object, as the server says it, and keeps them readable [WF-REF-0010-A]", () => {
    // Après désactivation d'un rôle de ressource, les lignes qui le portent sont signalées dans la
    // grille de reste à engager, et restent lisibles.
    serve();
    const read = structuredClone(example("nodes_estimate") as NodeList);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      labour.uses_inactive_object = true;
    }
    render(grid(read));
    expect(screen.getByRole("columnheader", { name: "Objet désactivé" })).toBeInTheDocument();
    expect(
      within(cell(LABOUR, "inactive_object")).getByRole("img", {
        name: "Emploie un objet désactivé",
      }),
    ).toBeInTheDocument();
    expect(cell(DISBURSEMENT, "inactive_object")).toBeEmptyDOMElement();
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
  });

  it("asks the date when the entry completes the task, and replays it with the date given [WF-RAE-0040-A]", async () => {
    // La saisie d'un reste à engager nul sur toutes les lignes d'une tâche non démarrée la
    // termine : the service refuses it without the date (`COMPLETION_DATE_REQUIRED`), nothing
    // written; the grid asks the date and replays the entry from the same version.
    const problem = example("remaining_completion_date_required") as Problem & {
      readonly status: 422;
    };
    const client = serve([{ problem }, "remaining_reestimated"]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Charge (h)" }));
    await userEvent.keyboard("0{Enter}");
    const dialog = await screen.findByRole("dialog", { name: "Terminer la tâche" });
    const date = within(dialog).getByLabelText("Date de terminaison");
    await userEvent.clear(date);
    await userEvent.type(date, "2026-07-02");
    await userEvent.click(within(dialog).getByRole("button", { name: "Terminer la tâche" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)).toEqual([
      { reestimated_amount_basis: { hours: "0" }, lock_version: 1 },
      {
        reestimated_amount_basis: { hours: "0" },
        lock_version: 1,
        completed_on: "2026-07-02",
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks the date on a page without `crypto.randomUUID`, served over HTTP outside a secure context [WF-RAE-0040-A]", async () => {
    // #2818: the dialog of the date is named by a counter, not by an identifier a secure context
    // alone provides.
    vi.stubGlobal("crypto", {});
    const problem = example("remaining_completion_date_required") as Problem & {
      readonly status: 422;
    };
    serve([{ problem }, "remaining_reestimated"]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Charge (h)" }));
    await userEvent.keyboard("0{Enter}");
    expect(await screen.findByRole("dialog", { name: "Terminer la tâche" })).toBeInTheDocument();
  });

  it("gives the entry up when the date is not given, and tells the refusal at the cell [WF-RAE-0040-A]", async () => {
    const problem = example("remaining_completion_date_required") as Problem & {
      readonly status: 422;
    };
    const client = serve({ problem });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Charge (h)" }));
    await userEvent.keyboard("0{Enter}");
    const dialog = await screen.findByRole("dialog", { name: "Terminer la tâche" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Abandonner la saisie" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Cette saisie termine la tâche : indiquez la date de sa terminaison.",
    );
    expect(written(client)).toHaveLength(1);
  });

  it("tells at the cell the second refusal, a date before the start of the task, and asks no second date [WF-PLA-0130-A]", async () => {
    // A completion never precedes the start of its task: the service refuses the date given on
    // `/completed_on` (`VALUE_OUT_OF_RANGE`, `minimum` the start), which is not a missing date.
    const missing = example("remaining_completion_date_required") as Problem & {
      readonly status: 422;
    };
    const before: Problem & { readonly status: 422 } = {
      ...missing,
      fields: [
        { pointer: "/completed_on", code: "VALUE_OUT_OF_RANGE", params: { minimum: "2026-06-15" } },
      ],
    };
    const client = serve([{ problem: missing }, { problem: before }]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Charge (h)" }));
    await userEvent.keyboard("0{Enter}");
    const dialog = await screen.findByRole("dialog", { name: "Terminer la tâche" });
    const date = within(dialog).getByLabelText("Date de terminaison");
    await userEvent.clear(date);
    await userEvent.type(date, "2026-06-01");
    await userEvent.click(within(dialog).getByRole("button", { name: "Terminer la tâche" }));
    // The refusal of the second write, not the first (`COMPLETION_DATE_REQUIRED`): the sentence of
    // the code the service gave, said once in the alert of the grid, beside the grid, which a
    // replay that kept the first refusal would say otherwise (#2817).
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("La valeur sort des limites admises.");
    expect(alert).not.toHaveTextContent("indiquez la date de sa terminaison");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    // Above the grid, which it does not replace: the alert comes before the treegrid, both on the
    // page.
    const treegrid = screen.getByRole("treegrid", { name: "Grille de reste à engager" });
    expect(alert.compareDocumentPosition(treegrid) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(written(client)).toHaveLength(2);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("resolves the entry waiting for a date when the grid goes while the dialog is open, without a call nor an alert [WF-RAE-0040-A]", async () => {
    const problem = example("remaining_completion_date_required") as Problem & {
      readonly status: 422;
    };
    const client = serve({ problem });
    const { unmount } = render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Charge (h)" }));
    await userEvent.keyboard("0{Enter}");
    await screen.findByRole("dialog", { name: "Terminer la tâche" });
    unmount();
    await Promise.resolve();
    expect(written(client)).toHaveLength(1);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("re-estimates a quantity, and a unit disbursement emptied, each figure alone", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "quantity").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Qté" }));
    await userEvent.keyboard("2{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    cell(DISBURSEMENT, "unit_disbursement").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.clear(screen.getByRole("textbox", { name: "Débours unit." }));
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)).toEqual([
      { reestimated_amount_basis: { quantity: "2" }, lock_version: 1 },
      { reestimated_amount_basis: { unit_disbursement: null }, lock_version: 1 },
    ]);
  });

  it("offers no re-estimation of a line of a task completed, nor of the figures of a provision, which the server computes [WF-RAE-0040-A]", () => {
    // La modification d'une ligne portée par une tâche terminée est refusée : the line says it
    // takes none (`remaining_entry`), and the grid offers none.
    serve();
    render(grid());
    expect(cell(COMPLETED_LINE, "unit_disbursement")).toHaveAttribute("aria-readonly", "true");
    expect(cell(COMPLETED_LINE, "quantity")).toHaveAttribute("aria-readonly", "true");
    expect(cell(PROVISION, "unit_disbursement")).toHaveAccessibleName(/^Calculé 500\s000,00$/);
    expect(cell(LABOUR, "unit_disbursement")).toHaveAttribute("aria-readonly", "true");
    expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-readonly");
  });

  it("marks a task started whose finish is past, as the server says it, and enters no finish [WF-RAE-0040-A]", () => {
    // Une tâche démarrée dont la fin est dépassée est signalée ; sa date n'est pas modifiable
    // depuis cette grille.
    serve();
    render(grid(example("nodes") as NodeList));
    expect(
      within(cell(DESKS, "finish_overdue")).getByRole("img", {
        name: "Tâche démarrée dont la fin est dépassée",
      }),
    ).toBeInTheDocument();
    expect(cell(DESKS - 1, "finish_overdue")).toBeEmptyDOMElement();
    expect(cell(DESKS, "finish")).toHaveTextContent("24/04/2026");
    expect(cell(DESKS, "finish")).toHaveAttribute("aria-readonly", "true");
  });

  it("marks the task the server says awaits its own lines, and its lines but the provisions, and no other row [WF-PLA-0040-A]", () => {
    // Une récapitulative dont toutes les subordonnées sont terminées et dont une ligne propre porte
    // un reste à engager de 500 est démarrée et signalée : la tâche et sa ligne propre portent la
    // marque, par une icône et un texte, et la tâche voisine et sa ligne ne la portent pas.
    serve();
    const read = example("nodes_awaiting_own_lines") as NodeList;
    render(grid(read));
    // The rows are found by what they say, not by their index: the answer carries the own lines of
    // the studies, a provision among them, before the detailed studies.
    const rowOf = (label: string) =>
      read.items.findIndex(
        (node) => node.task?.label === label || node.estimate_line?.label === label,
      );
    const studies = rowOf("Études");
    const own = rowOf("Reprographie des dossiers d'études");
    const detail = rowOf("Études de détail");
    const detailLine = rowOf("Ingénierie de détail");
    for (const row of [studies, own]) {
      const mark = cell(row, "own_lines_open");
      expect(mark).toHaveTextContent("Lignes propres ouvertes");
      expect(mark.querySelector("svg")).not.toBeNull();
    }
    expect(detail).toBeGreaterThan(own);
    expect(cell(detail, "own_lines_open")).toBeEmptyDOMElement();
    expect(cell(detailLine, "own_lines_open")).toBeEmptyDOMElement();
  });

  it("marks no row of a task the reading does not say awaits its own lines, provision included [WF-PLA-0040-A]", () => {
    // Une récapitulative dont la seule ligne propre est une provision de 40 est terminée et n'est
    // pas signalée : sans le signal du serveur, rien n'est marqué.
    serve();
    render(grid(example("nodes_estimate") as NodeList));
    // Une cellule bien rendue, pour qu'un rendu vide ne fasse pas passer le test.
    expect(cell(WIRING, "finish")).toHaveTextContent("30/06/2026");
    for (const row of [WIRING, LABOUR, DISBURSEMENT, PROVISION]) {
      expect(cell(row, "own_lines_open")).toBeEmptyDOMElement();
    }
  });

  it("never marks the line of provision under the task that awaits its own lines, the line beside it marked [WF-PLA-0040-A]", () => {
    // Une récapitulative dont toutes les subordonnées sont terminées et dont la seule ligne propre
    // est une provision de 40 est terminée et n'est pas signalée : l'exemple porte la provision de
    // 40 sous la récapitulative signalée, lue telle quelle. La tâche et sa ligne propre de 500 sont
    // marquées, la provision ne l'est jamais.
    serve();
    const read = example("nodes_awaiting_own_lines") as NodeList;
    render(grid(read));
    const provision = read.items.findIndex(
      (node) => node.estimate_line?.label === "Provision — aléas de reprographie",
    );
    const own = read.items.findIndex(
      (node) => node.estimate_line?.label === "Reprographie des dossiers d'études",
    );
    expect(read.items[provision]?.estimate_line?.unit_disbursement).toBe("40.00");
    expect(cell(own, "own_lines_open")).toHaveTextContent("Lignes propres ouvertes");
    expect(cell(provision, "own_lines_open")).toBeEmptyDOMElement();
  });

  it("places undo and redo where the remaining to commit may be entered, and enters nothing elsewhere", () => {
    serve();
    const { unmount } = render(grid());
    expect(screen.getByRole("button", { name: "Annuler" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(screen.getByRole("button", { name: "Rétablir" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    unmount();
    render(grid(undefined, { editable: false }));
    expect(screen.queryByRole("button", { name: "Annuler" })).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-readonly", "true");
  });
});
