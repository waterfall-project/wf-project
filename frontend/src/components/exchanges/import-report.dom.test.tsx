// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

import { ImportList } from "./import-list";
import { ImportReport } from "./import-report";

// The server of Next, as far as the report needs it: the fake back behind serverClient, which the
// report asks nothing of while it is only read.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => `/projects/${PROJECT}/revisions/${REVISION}/exchanges`,
  useSearchParams: () => new URLSearchParams(),
}));

type Import = components["schemas"]["ImportDetail"];
type Listed = components["schemas"]["Import"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const START = `/projects/${PROJECT}/revisions/${REVISION}/exchanges?as_of=2026-05-31`;

/** Render the report of an import of the contract, as the screen shows it, in French. */
function open(entry: Import, locale: "fr" | "en" = "fr") {
  server.client = fakeClient({});
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <TaskTracker>
        <ImportReport projectId={PROJECT} entry={entry} start={START} />
      </TaskTracker>
    </NextIntlClientProvider>,
  );
}

describe("the report of an import, what the file dates otherwise", () => {
  it("names each task the file dates otherwise than Waterfall computes it, with the columns that differ, as information and not a reason to confirm", () => {
    open(example("import_planning_mismatch") as Import);
    const table = screen.getByRole("table", { name: "Tâches datées autrement par le fichier" });
    expect(
      within(table)
        .getAllByRole("row")
        .map((row) => row.textContent),
    ).toEqual(["TâcheChamps", "ÉtudesFin", "Revue de conceptionFin"]);
    expect(screen.getByText(/^2 tâches datées autrement par le fichier/)).toBeVisible();
  });

  it("names no such task for a file Waterfall dates alike, an estimate", () => {
    open(example("import_analysed") as Import);
    expect(
      screen.queryByRole("table", { name: "Tâches datées autrement par le fichier" }),
    ).toBeNull();
  });
});

describe("the report of an import, the WBS elements unknown to the project", () => {
  it("names each element the file carries and the number of its lines, the empty one too, and no longer asks a confirmation for an unknown subproject [WF-CRE-0020-A] [US-3270]", () => {
    // Une ligne d'élément A.ABC.26001/10002, une ligne d'élément 10001, une ligne d'élément
    // A.ABC.26002 et une ligne d'élément vide sont rejetées, et le compte rendu nomme chacun de ces
    // éléments et le nombre de ses lignes.
    const entry = example("import_actual_costs_unknown_elements") as Import;
    expect(entry.report?.unknown_wbs_elements).toHaveLength(4);
    open(entry);
    const table = screen.getByRole("table", { name: "Éléments d’OTP inconnus du projet" });
    const rows = within(table).getAllByRole("row");
    expect(rows.map((row) => Array.from(row.children, (cell) => cell.textContent))).toEqual([
      ["Élément d’OTP", "Lignes"],
      ["A.ABC.26001/10002", "2"],
      ["10001", "1"],
      ["A.ABC.26002", "1"],
      ["Sans élément d’OTP", "1"],
    ]);
    expect(screen.getByText(/^4 éléments d’OTP ne sont ni le code du projet/)).toBeVisible();
    expect(screen.getByText("Lignes hors du projet")).toBeVisible();
    expect(screen.queryByText(/sous-projet inconnu/i)).toBeNull();
  });

  it("names them in English [WF-CRE-0020-A] [US-3270]", () => {
    open(example("import_actual_costs_unknown_elements") as Import, "en");
    const table = screen.getByRole("table", { name: "WBS elements unknown to the project" });
    expect(within(table).getByText("No WBS element")).toBeVisible();
    expect(screen.getByText(/^4 WBS elements are neither the code of the project/)).toBeVisible();
  });

  it("names none for an extraction whose elements are all known [US-3270]", () => {
    open(example("import_actual_costs_analysed") as Import);
    expect(screen.queryByRole("table", { name: "Éléments d’OTP inconnus du projet" })).toBeNull();
  });
});

describe("the report of an import without a task", () => {
  it("reads an import whose task was deleted, and follows none [US-3250]", () => {
    const purged = example("import_actual_costs_task_purged") as Import;
    expect(purged.task).toBeNull();
    open(purged);
    expect(screen.getByText(/4 lignes lues/)).toBeVisible();
  });

  it("signals a rounded amount of a remaining to commit, the line and both amounts: 1 234,56 typed on a quantity of 1 000 write 1 230,00 [US-3230] [WF-INTF-0120-A]", () => {
    open(example("import_remaining_amount_rounded") as Import);
    expect(screen.getByText("Montant arrondi")).toBeVisible();
    const row = screen.getByRole("row", { name: /Borniers.*Montant arrondi/ });
    expect(row).toHaveTextContent(/Montant du fichier\s: 1\s234,56/);
    expect(row).toHaveTextContent(/montant écrit\s: 1\s230,00/);
  });
});

// The head of the sentence, read from the catalogue: a wording that changes moves it along, so that
// the absence asserted below cannot pass for want of a phrase to find.
const FILE_CONSTANTS = CATALOGUES.fr.exchanges.report.unitConstants.split("{", 1).join("").trim();

describe("the report of an import, the unit constants of the file", () => {
  it("signals the constants of an MS Project file that differ from those of the installation, the file's and the installation's [WF-PLA-0160-A]", () => {
    open(example("import_planning_other_constants") as Import);
    expect(
      screen.getByText(
        "Constantes du fichier : heures par jour 7, heures par semaine 35, jours par mois 20 ; constantes de l’installation : heures par jour 8, heures par semaine 40, jours par mois 20 — les durées et les décalages gardent leurs heures, lues aux constantes de l’installation.",
      ),
    ).toBeVisible();
    expect(screen.getByText(new RegExp(FILE_CONSTANTS))).toBeVisible();
    expect(screen.queryByText("Confirmation explicite demandée")).toBeNull();
  });

  it("signals them in English [WF-PLA-0160-A]", () => {
    open(example("import_planning_other_constants") as Import, "en");
    expect(
      screen.getByText(
        "File constants: hours per day 7, hours per week 35, days per month 20; installation constants: hours per day 8, hours per week 40, days per month 20 — the durations and the lags keep their hours, read at the constants of the installation.",
      ),
    ).toBeVisible();
  });

  it.each(["import_planning_mismatch", "import_analysed"] as const)(
    "signals nothing when the report bears no constants, %s",
    (name) => {
      open(example(name) as Import);
      expect(screen.queryByText(new RegExp(FILE_CONSTANTS))).toBeNull();
    },
  );
});

describe("the report of an import, a line that puts a task under a milestone", () => {
  it("is rejected with the sentence of the catalogue, by its place in the file [WF-PLA-0050-A]", () => {
    const analysed = example("import_analysed") as Import & {
      report: NonNullable<Import["report"]>;
    };
    const [line] = analysed.report.rejected;
    expect(line).toBeDefined();
    open({
      ...analysed,
      report: {
        ...analysed.report,
        rejected:
          line === undefined ? [] : [{ ...line, code: "MILESTONE_HAS_NO_SUBTASK", params: {} }],
      },
    });
    const table = screen.getByRole("table", { name: /Lignes rejetées/i });
    expect(within(table).getByText("Un jalon ne porte pas de sous-tâches.")).toBeVisible();
  });
});

describe("the report of an import, a file that would leave a line of provision without a task", () => {
  it("is rejected whole, naming the risks whose line of provision would have no task, in both languages [WF-RIS-0010-A]", () => {
    const rejected = example("import_planning_rejected") as Import & {
      report: NonNullable<Import["report"]>;
    };
    const entry: Import = {
      ...rejected,
      report: {
        ...rejected.report,
        refusals: [
          {
            code: "PROVISION_WITHOUT_TASK",
            params: {
              risks: [
                {
                  risk_id: "01926f3a-7c00-7000-8000-000000000751",
                  label: "Risque de reprise du câblage",
                },
              ],
            },
          },
        ],
      },
    };
    const { unmount } = open(entry);
    expect(screen.getByRole("alert")).toHaveTextContent(
      /ligne de provision se range sous une tâche\.\s*Risque concerné\s:\s*«\s*Risque de reprise du câblage\s*»\./,
    );
    unmount();
    open(entry, "en");
    expect(screen.getByRole("alert")).toHaveTextContent(
      /stands under a task\.\s*Risk at issue\s*:\s*“Risque de reprise du câblage”\./,
    );
  });
});

/**
 * An import applied, read whole: both commands it lists are unavailable, each with its condition.
 */
function applied(): Import {
  const { items } = example("imports") as { items: Listed[] };
  const listed = items.find((entry) => entry.status === "applied");
  if (listed === undefined) {
    throw new Error("the example of the imports holds one applied");
  }
  return {
    ...listed,
    report: null,
    task: (example("import_analysed") as Import).task,
    available_commands: [
      { command: "apply", is_available: false, missing_conditions: ["import_awaiting_decision"] },
      { command: "abandon", is_available: false, missing_conditions: ["import_not_applied"] },
    ],
  };
}

/** The journal of the imports, in a language. */
function openList(entries: Listed[], locale: "fr" | "en" = "fr") {
  // The grid renders the rows its frame has the room for.
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <ImportList imports={entries} total={entries.length} current={undefined} start={START} />
    </NextIntlClientProvider>,
  );
}

describe("the report of an import, its commands and its refusal", () => {
  it("presents application and abandonment of an import applied as the import lists them, unavailable with their condition [WF-IHM-0090-A]", async () => {
    open(applied());
    const apply = screen.getByRole("button", { name: "Appliquer l’import" });
    const abandon = screen.getByRole("button", { name: "Abandonner l’import" });
    expect(apply).toHaveAttribute("aria-disabled", "true");
    expect(apply).toHaveAccessibleDescription(
      "Condition non remplie\u00A0: import en attente de décision.",
    );
    expect(abandon).toHaveAttribute("aria-disabled", "true");
    expect(abandon).toHaveAccessibleDescription(
      "Condition non remplie\u00A0: import non appliqué.",
    );
    await userEvent.click(apply);
    expect(screen.queryByRole("form")).toBeNull();
    expect(screen.getByText("Cet import n’a pas de compte rendu.")).toBeVisible();
  });

  it("reads the commands from the import and not from its status: an analysed import that lists no command offers none [WF-IHM-0090-A]", () => {
    open({ ...(example("import_analysed") as Import), available_commands: [] });
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("offers the abandonment of an import whose application was refused, by what the import lists, with the explanation of the refusal [WF-IHM-0090-A]", () => {
    open({
      ...(example("import_apply_refused_permission") as Import),
      available_commands: [
        { command: "apply", is_available: false, missing_conditions: ["import_awaiting_decision"] },
        { command: "abandon", is_available: true, missing_conditions: [] },
      ],
    });
    expect(screen.getByText("Refusé")).toBeVisible();
    expect(screen.getByRole("note")).toHaveTextContent(
      "Refusé à l’application, le fichier est supprimé : relancez l’import pour le reprendre.",
    );
    expect(screen.getByRole("button", { name: "Appliquer l’import" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(screen.getByRole("button", { name: "Abandonner l’import" })).not.toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("says the label and the explanation of the refused status in English, on the report [WF-IHM-0090-A]", () => {
    open(example("import_apply_refused_permission") as Import, "en");
    expect(screen.getByText("Refused")).toBeVisible();
    expect(screen.getByRole("note")).toHaveTextContent(
      "Refused at the application, the file is deleted: restart the import to take it up again.",
    );
  });

  it("says the explanation of the refused status in the journal of the imports, in both languages [WF-IHM-0090-A]", () => {
    const refused = example("import_apply_refused_permission") as Import;
    const { unmount } = openList([refused]);
    expect(screen.getByText("Refusé")).toBeVisible();
    expect(screen.getByText(/^Refusé à l’application, le fichier est supprimé/)).toBeVisible();
    unmount();
    openList([refused], "en");
    expect(screen.getByText("Refused")).toBeVisible();
    expect(screen.getByText(/^Refused at the application, the file is deleted/)).toBeVisible();
  });
});

/** The first of the items, which the test knows to be there. */
function first<T>(items: readonly T[]): T {
  const [item] = items;
  if (item === undefined) {
    throw new Error("no item to repeat");
  }
  return item;
}

describe("the tables of a long report [US-3280]", () => {
  /** The report of the contract, with as many lines rejected and differences as asked. */
  function long(count: number): Import {
    const entry = example("import_analysed") as Import;
    const report = entry.report;
    if (report == null) {
      throw new Error("the example of the import analysed has no report");
    }
    const rejected = Array.from({ length: count }, (_, index) => ({
      ...first(report.rejected),
      row: index + 1,
    }));
    const differences = Array.from({ length: count }, (_, index) => ({
      ...first(report.differences),
      label: `Ligne ${String(index + 1)}`,
    }));
    return { ...entry, report: { ...report, rejected, differences } };
  }

  it("draws the first 200 rows of each table, says how many are left, and draws them all on demand [WF-INTF-0080-A]", async () => {
    open(long(250));
    const rejected = screen.getByRole("table", { name: "Lignes rejetées" });
    const differences = screen.getByRole("table", { name: "Écarts avec les données existantes" });
    // A header row, and 200 rows of each.
    expect(within(rejected).getAllByRole("row")).toHaveLength(201);
    expect(within(differences).getAllByRole("row")).toHaveLength(201);
    expect(screen.getAllByText("50 rangées de plus ne sont pas affichées.")).toHaveLength(2);
    expect(within(differences).queryByText("Ligne 201")).toBeNull();
    // The heading counts the report received, not the rows drawn.
    expect(screen.getByText("250 lignes rejetées")).toBeVisible();
    const buttons = screen.getAllByRole("button", { name: "Tout afficher" });
    // The two buttons bear one name: each is told apart by the title of its table.
    expect(buttons.map((button) => button.getAttribute("aria-describedby"))).toEqual([
      screen.getByText("250 lignes rejetées").id,
      screen.getByText("250 écarts avec les données existantes").id,
    ]);
    const all = first(buttons);
    await userEvent.click(all);
    expect(within(rejected).getAllByRole("row")).toHaveLength(251);
    expect(within(differences).getAllByRole("row")).toHaveLength(201);
    expect(screen.getByText("Les 250 rangées sont affichées.")).toHaveFocus();
    expect(screen.getAllByText("50 rangées de plus ne sont pas affichées.")).toHaveLength(1);
  });

  it("says nothing of rows left, and offers nothing, for a table within its window", () => {
    open(long(200), "en");
    expect(screen.queryByRole("button", { name: "Show all" })).toBeNull();
    expect(screen.queryByText(/more rows? (is|are) not shown/)).toBeNull();
    const rejected = screen.getByRole("table", { name: "Rejected lines" });
    expect(within(rejected).getAllByRole("row")).toHaveLength(201);
  });

  it("says one row left in the singular, in English", () => {
    open(long(201), "en");
    expect(screen.getAllByText("1 more row is not shown.")).toHaveLength(2);
  });
});
