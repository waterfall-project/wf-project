// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { forgetMessages, readMessages } from "@/components/notices/message-history";

import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example, type Problem } from "@/test/fixtures";
import { ROW, UNKNOWN } from "@/test/paste-grid";

import type { PastePlan, PasteRejection } from "./columns";
import type { NodesWritten } from "./nodes";
import type { Pasting, PasteReport } from "./paste";
import { PasteAppliedNotice, PasteDialog } from "./paste-dialog";

/** What a confirmation that wrote two rows of three answers, as the contract gives it. */
type PasteApplied = NodesWritten & { readonly rejected: PasteReport["rejected"] };

/** A component in a language. */
function inLanguage(node: ReactNode, locale: Locale = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      {node}
    </NextIntlClientProvider>,
  );
}

/**
 * What the confirmation of the block whose second row names an unknown category did not write,
 * pasted on the label of its first row (`paste_applied_partial`).
 */
const partial = example("paste_applied_partial") as PasteApplied;
const report: PasteReport = {
  target: { row: ROW, column: { label: "label" } },
  written: partial.nodes.length,
  rejected: partial.rejected,
  block: UNKNOWN,
};

describe("the report of a paste", () => {
  it("offers only to abandon a plan that writes no row", () => {
    // A counterfactual variant of `paste_plan_unknown_category`: each row of the block naming the
    // unknown category, one value a row, and so each refused as its second is, none accepted.
    const unknown = example("paste_plan_unknown_category") as PastePlan;
    const block = UNKNOWN.map((cells) => cells.map((cell, at) => (at === 1 ? "Essais" : cell)));
    const [refusal] = unknown.rejected;
    const plan: PastePlan = {
      ...unknown,
      accepted: 0,
      rejected: refusal === undefined ? [] : block.map((_, row) => ({ ...refusal, row })),
    };
    const onApply = vi.fn();
    inLanguage(
      <PasteDialog
        pasting={{
          block,
          width: 4,
          mode: "replace",
          target: report.target,
          plan,
          shown: [],
          source: undefined,
          foreign: false,
          applying: false,
        }}
        onApply={onApply}
        onAbandon={vi.fn()}
        onMode={vi.fn()}
        onClosed={vi.fn()}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Coller depuis un tableur" });
    expect(within(dialog).getByRole("status")).toHaveTextContent(
      /Aucune ligne ne sera écrite\.3 lignes sont refusées :/,
    );
    expect(
      within(dialog)
        .getAllByRole("listitem")
        .map((item) => item.firstElementChild?.textContent),
    ).toEqual(
      [1, 2, 3].map((row) => `Ligne ${row.toString()} du bloc — Catégorie de coût inconnue.`),
    );
    expect(within(dialog).queryByText(/^Confirmé/)).toBeNull();
    expect(
      within(dialog)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["Abandonner"]);
    expect(onApply).not.toHaveBeenCalled();
  });
});

describe("the report of a paste whose every cell was skipped", () => {
  it("says no row will be written nor refused, and offers only to abandon [WF-IHM-0180-A] [US-3980]", () => {
    // Computed cells pasted back unchanged, replacing: skipped, neither written nor refused.
    const plan: PastePlan = {
      ...(example("paste_plan") as PastePlan),
      accepted: 0,
      created: 0,
      rejected: [],
    };
    const onApply = vi.fn();
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 4,
          mode: "replace",
          target: report.target,
          plan,
          shown: [],
          source: undefined,
          foreign: false,
          applying: false,
        }}
        onApply={onApply}
        onAbandon={vi.fn()}
        onMode={vi.fn()}
        onClosed={vi.fn()}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Coller depuis un tableur" });
    const status = within(dialog).getByRole("status");
    expect(status).toHaveTextContent("Aucune ligne ne sera écrite.");
    expect(status).toHaveTextContent("Aucune ligne n’est refusée.");
    expect(status).not.toHaveTextContent(/lignes? (sera|seront) écrites?\./u);
    expect(
      within(dialog)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["Abandonner"]);
    expect(onApply).not.toHaveBeenCalled();
  });
});

describe("the report of a paste that creates tasks", () => {
  it("says how many tasks will be created, beside the rows written, and nothing for a plan that creates none [WF-IHM-0050-A]", () => {
    const plan = example("paste_plan_creating") as PastePlan;
    expect(plan.created).toBeGreaterThan(0);
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 1,
      mode: "replace",
      target: report.target,
      plan,
      shown: [],
      source: undefined,
      foreign: false,
      applying: false,
    };
    const props = { onApply: vi.fn(), onAbandon: vi.fn(), onMode: vi.fn(), onClosed: vi.fn() };
    const { unmount } = inLanguage(<PasteDialog pasting={pasting} {...props} />);
    const status = within(screen.getByRole("dialog")).getByRole("status");
    expect(status).toHaveTextContent(`${plan.created.toString()} tâches seront créées à la suite`);
    unmount();
    inLanguage(<PasteDialog pasting={pasting} {...props} />, "en");
    expect(within(screen.getByRole("dialog")).getByRole("status")).toHaveTextContent(
      `${plan.created.toString()} tasks will be created after the last task.`,
    );
    unmount();
  });

  it("reports a block past the last node as the service plans it: the lines it creates counted with the rows written, the rows it refuses listed with their reason [WF-IHM-0050-A]", () => {
    // `paste_plan_creating_lines`: five rows, two columns, pasted on the last line of the
    // estimate — the first writes it, the next two create sibling lines, the fourth has no label,
    // the fifth an unknown category.
    const plan = example("paste_plan_creating_lines") as PastePlan;
    expect([plan.accepted, plan.created, plan.rejected.length]).toEqual([3, 2, 2]);
    const block = [
      ["Câblage", "Main-d’œuvre"],
      ["Essais", "Main-d’œuvre"],
      ["Recette", "Main-d’œuvre"],
      ["", "Main-d’œuvre"],
      ["Réglages", "Essais"],
    ];
    inLanguage(
      <PasteDialog
        pasting={{
          block,
          width: 2,
          mode: "replace",
          target: report.target,
          plan,
          shown: [],
          source: undefined,
          foreign: false,
          applying: false,
        }}
        lines
        onApply={vi.fn()}
        onAbandon={vi.fn()}
        onMode={vi.fn()}
        onClosed={vi.fn()}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Coller depuis un tableur" });
    const status = within(dialog).getByRole("status");
    expect(status).toHaveTextContent("3 lignes seront écrites.");
    // The estimate's grid says lines under the last task, not the tasks of the planning (#2668).
    expect(status).toHaveTextContent(
      `${plan.created.toString()} lignes seront créées sous la dernière tâche.`,
    );
    expect(status).not.toHaveTextContent(/tâches seront/);
    expect(status).toHaveTextContent("2 lignes sont refusées :");
    expect(
      within(dialog)
        .getAllByRole("listitem")
        .map((item) => item.firstElementChild?.textContent),
    ).toEqual([
      "Ligne 4 du bloc — Les données saisies ne sont pas valides.",
      "Ligne 5 du bloc — Catégorie de coût inconnue.",
    ]);
    expect(
      within(dialog)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toContain("Appliquer le collage");
  });

  it("counts the lines it creates in the singular and in English, as the estimate's grid says them [WF-IHM-0050-A]", () => {
    const plan = { ...(example("paste_plan_creating_lines") as PastePlan), created: 1 };
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 1,
      mode: "replace",
      target: report.target,
      plan,
      shown: [],
      source: undefined,
      foreign: false,
      applying: false,
    };
    const props = { onApply: vi.fn(), onAbandon: vi.fn(), onMode: vi.fn(), onClosed: vi.fn() };
    const { unmount } = inLanguage(<PasteDialog pasting={pasting} lines {...props} />);
    expect(within(screen.getByRole("dialog")).getByRole("status")).toHaveTextContent(
      "1 ligne sera créée sous la dernière tâche.",
    );
    unmount();
    inLanguage(<PasteDialog pasting={pasting} lines {...props} />, "en");
    const status = within(screen.getByRole("dialog")).getByRole("status");
    expect(status).toHaveTextContent(/1 line will be created/);
    expect(status).not.toHaveTextContent(/tasks? will/);
    unmount();
  });

  it("tells nothing of creation for a plan that creates none [WF-IHM-0050-A]", () => {
    const plan = example("paste_plan") as PastePlan;
    expect(plan.created).toBe(0);
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 1,
          mode: "replace",
          target: report.target,
          plan,
          shown: [],
          source: undefined,
          foreign: false,
          applying: false,
        }}
        onApply={vi.fn()}
        onAbandon={vi.fn()}
        onMode={vi.fn()}
        onClosed={vi.fn()}
      />,
    );
    expect(within(screen.getByRole("dialog")).getByRole("status")).not.toHaveTextContent(/créée/);
  });
});

describe("the notice of a paste applied", () => {
  it.each([
    [
      "fr",
      `Collage appliqué à partir de la ligne ${ROW.toString()}, colonne « Libellé » : 2 lignes ont été écrites.`,
    ],
    ["en", `Paste applied from row ${ROW.toString()}, column “Label”: 2 rows were written.`],
  ] as const)(
    "says where the block was pasted from, and how many rows were written (%s)",
    (locale, said) => {
      inLanguage(
        <PasteAppliedNotice applied={report} onClear={vi.fn()} onDismissed={vi.fn()} />,
        locale,
      );
      expect(screen.getByRole("alert").firstElementChild).toHaveTextContent(said);
    },
  );

  it("lists the rows refused in a region of its own, named, described by the alert, reached by the keyboard and bounded, the sentence and the command out of it", async () => {
    // However many rows are refused, the grid under the notice stays in the window (#163): the
    // height a region takes is measured by a browser alone, which the journeys would do once the
    // fake back serves a partial paste.
    const { container } = inLanguage(
      <PasteAppliedNotice applied={report} onClear={vi.fn()} onDismissed={vi.fn()} />,
    );
    const refused = screen.getByRole("region", { name: "Lignes refusées par le collage" });
    // The alert says how many rows were written and refused, never the rows, which it would read
    // at once however many they are (#765): they are out of it, described by what it says.
    const alert = screen.getByRole("alert");
    // Its own sentence: the rows are listed below it, out of it, not after a colon (#765).
    expect(alert).toHaveTextContent(
      /2 lignes ont été écrites\.1 ligne est refusée, listée ci-dessous\.$/,
    );
    expect(within(alert).queryByRole("listitem")).toBeNull();
    expect(refused).toHaveAccessibleDescription(
      /^Collage appliqué .*écrites\.\s?1 ligne est refusée, listée ci-dessous\.$/,
    );
    expect(refused).toHaveAttribute("tabindex", "0");
    expect(refused).toHaveClass("max-h-40", "overflow-y-auto");
    expect(within(refused).getByRole("listitem")).toHaveTextContent(
      "Ligne 2 du bloc — Catégorie de coût inconnue.",
    );
    expect(refused).not.toHaveTextContent(/Collage appliqué/);
    expect(within(refused).queryByRole("button")).toBeNull();
    await expectAccessible(container);
  });

  it("forgets what it told once dismissed, and gives the focus back", async () => {
    const onClear = vi.fn();
    const onDismissed = vi.fn();
    inLanguage(<PasteAppliedNotice applied={report} onClear={onClear} onDismissed={onDismissed} />);
    await userEvent.click(screen.getByRole("button", { name: "Fermer l’avis" }));
    expect(onClear).toHaveBeenCalledOnce();
    expect(onDismissed).toHaveBeenCalledOnce();
  });
});

describe("the history of the messages, of a paste", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    forgetMessages();
  });

  it("notes a paste applied in part as a refusal, with how many rows it refused in a second sentence", () => {
    inLanguage(<PasteAppliedNotice applied={report} onClear={vi.fn()} onDismissed={vi.fn()} />);
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        // The sentence the alert says, repeated as it was said.
        sentence: screen.getByRole("alert").firstElementChild?.textContent,
        detail: "1 ligne a été refusée.",
      }),
    ]);
  });

  it("notes a paste that wrote every row as a success, and tells nothing in place", () => {
    const { container } = inLanguage(
      <PasteAppliedNotice
        applied={{ ...report, written: 3, rejected: [] }}
        onClear={vi.fn()}
        onDismissed={vi.fn()}
      />,
      "en",
    );
    expect(container).toBeEmptyDOMElement();
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "success",
        sentence: `Paste applied from row ${ROW.toString()}, column “Label”: 3 rows were written.`,
        detail: undefined,
      }),
    ]);
  });
});

describe("the refusal of a row that puts a task under a milestone", () => {
  it("is told by its sentence in the plan of a paste, in French and in English [WF-PLA-0050-A]", () => {
    // A counterfactual variant of `paste_plan_unknown_category`: its refusal is the one of the
    // contract for a task placed under a milestone (`node_create_under_milestone`).
    const unknown = example("paste_plan_unknown_category") as PastePlan;
    const [refusal] = unknown.rejected;
    const plan: PastePlan = {
      ...unknown,
      rejected:
        refusal === undefined ? [] : [{ ...refusal, row: 1, code: "MILESTONE_HAS_NO_SUBTASK" }],
    };
    for (const [locale, sentence] of [
      ["fr", "Un jalon ne porte pas de sous-tâches."],
      ["en", "A milestone bears no subtasks."],
    ] as const) {
      const shown = inLanguage(
        <PasteDialog
          pasting={{
            block: UNKNOWN,
            width: 4,
            mode: "replace",
            target: report.target,
            plan,
            shown: [],
            source: undefined,
            foreign: false,
            applying: false,
          }}
          onApply={vi.fn()}
          onAbandon={vi.fn()}
          onMode={vi.fn()}
          onClosed={vi.fn()}
        />,
        locale,
      );
      expect(within(screen.getByRole("dialog")).getByRole("listitem")).toHaveTextContent(sentence);
      shown.unmount();
    }
  });
});

describe("the refusal of a row that gives a milestone two dates", () => {
  it.each([
    ["fr", /Un jalon n’a qu’une date\s: son début et sa fin ne peuvent pas différer\.$/],
    ["en", /A milestone has a single date: its start and its finish cannot differ\.$/],
  ] as const)(
    "is told by the rule in the plan of a paste, in %s [WF-PLA-0020-A]",
    (locale, sentence) => {
      // A counterfactual variant of `paste_plan_unknown_category`: its refusal is the one of the
      // contract for two dates sent for a milestone (`task_milestone_dates_refused`).
      const unknown = example("paste_plan_unknown_category") as PastePlan;
      const { fields } = example("task_milestone_dates_refused") as Problem;
      const rejected: PasteRejection[] = (fields ?? []).map(({ code, params }) => ({
        row: 1,
        column: "finish",
        code,
        ...(params === undefined ? {} : { params }),
      }));
      expect(rejected).toHaveLength(1);
      inLanguage(
        <PasteDialog
          pasting={{
            block: UNKNOWN,
            width: 4,
            mode: "replace",
            target: report.target,
            plan: { ...unknown, rejected },
            shown: [],
            source: undefined,
            foreign: false,
            applying: false,
          }}
          onApply={vi.fn()}
          onAbandon={vi.fn()}
          onMode={vi.fn()}
          onClosed={vi.fn()}
        />,
        locale,
      );
      const row = within(screen.getByRole("dialog")).getByRole("listitem");
      expect(row.firstElementChild).toHaveTextContent(sentence);
    },
  );
});

describe("the report of a paste says where each column of the block goes [WF-IHM-0050-A]", () => {
  const unknown = example("paste_plan_unknown_category") as PastePlan;
  const props = { onApply: vi.fn(), onAbandon: vi.fn(), onMode: vi.fn(), onClosed: vi.fn() };

  it("names the column of the grid each column of the block fills by its header on the screen, and the column it sets aside as unknown [US-3970] [WF-IHM-0050-A]", () => {
    // The block with its headers in another order than the grid's, « Couleur » unknown.
    const plan = example("paste_plan_inserting_reordered") as PastePlan;
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 4,
          mode: "insert",
          target: report.target,
          shown: [
            { column: "label", header: "Désignation affichée" },
            { column: "quantity", header: "Quantité affichée" },
          ],
          plan,
          source: undefined,
          foreign: false,
          applying: false,
        }}
        {...props}
      />,
    );
    const columns = within(screen.getByRole("dialog")).getByRole("region", {
      name: "Où vont les colonnes du bloc",
    });
    expect(columns).toHaveTextContent("La première ligne est lue comme des en-têtes");
    const told = within(columns)
      .getAllByRole("paragraph")
      .map((item) => item.textContent);
    expect(told.slice(1)).toEqual([
      "Colonne 1 du bloc → colonne « Quantité affichée »",
      "Colonne 2 du bloc, « Couleur » : ignorée — Colonne inconnue",
      "Colonne 3 du bloc → colonne « Désignation affichée »",
      // The role is not among the columns shown: its name in the catalogue.
      expect.stringMatching(/^Colonne 4 du bloc → colonne « .+ »$/),
    ]);
  });

  it("names the columns it sets aside because they are computed or that no paste carries [US-3970] [WF-IHM-0050-A]", () => {
    const plan = example("paste_plan_inserting_headers") as PastePlan;
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 5,
          mode: "insert",
          target: report.target,
          shown: [],
          plan,
          source: undefined,
          foreign: false,
          applying: false,
        }}
        {...props}
      />,
    );
    const told = within(screen.getByRole("dialog"))
      .getAllByRole("paragraph")
      .map((item) => item.textContent);
    expect(told).toContain("Colonne 4 du bloc, « Montant » : ignorée — Colonne calculée");
    expect(told).toContain(
      "Colonne 5 du bloc, « ID ligne » : ignorée — Colonne que le collage ne porte pas",
    );
  });

  it("names a second column of the block that names a column already filled as a duplicate [US-3970] [WF-IHM-0050-A]", () => {
    const base = example("paste_plan_inserting_headers") as PastePlan;
    const plan: PastePlan = {
      ...base,
      columns: [
        { column: "label", header: "Désignation" },
        { header: "Désignation", ignored: "duplicate" },
      ],
    };
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 2,
          mode: "insert",
          target: report.target,
          shown: [],
          plan,
          source: undefined,
          foreign: false,
          applying: false,
        }}
        {...props}
      />,
    );
    const told = within(screen.getByRole("dialog"))
      .getAllByRole("paragraph")
      .map((item) => item.textContent);
    expect(told).toContain("Colonne 2 du bloc, « Désignation » : ignorée — Colonne en double");
  });

  it("says how many rows inserted create an automatic task whose dates are ignored, and nothing of it when none does [WF-IHM-0050-A] [US-3980]", () => {
    // `paste_plan_inserting_dates_ignored`: an automatic task and a manual one, with their dates.
    const plan = example("paste_plan_inserting_dates_ignored") as PastePlan;
    expect(plan.ignored_dates).toBe(1);
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 4,
      mode: "insert",
      target: report.target,
      shown: [],
      plan,
      source: undefined,
      foreign: false,
      applying: false,
    };
    const one = inLanguage(<PasteDialog pasting={pasting} {...props} />);
    expect(screen.getByRole("status")).toHaveTextContent(
      "1 ligne crée une tâche automatique : ses dates sont ignorées, le calcul les pose.",
    );
    one.unmount();
    const two = inLanguage(
      <PasteDialog pasting={{ ...pasting, plan: { ...plan, ignored_dates: 2 } }} {...props} />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      "2 lignes créent des tâches automatiques : leurs dates sont ignorées, le calcul les pose.",
    );
    two.unmount();
    const english = inLanguage(<PasteDialog pasting={pasting} {...props} />, "en");
    expect(screen.getByRole("status")).toHaveTextContent(
      "1 row creates an automatic task: its dates are ignored, the scheduling sets them.",
    );
    english.unmount();
    const none = inLanguage(
      <PasteDialog pasting={{ ...pasting, plan: { ...plan, ignored_dates: 0 } }} {...props} />,
    );
    expect(screen.getByRole("status")).not.toHaveTextContent(/automatique|dates sont ignorées/u);
    none.unmount();
    inLanguage(
      <PasteDialog pasting={{ ...pasting, plan: { ...plan, ignored_dates: 0 } }} {...props} />,
      "en",
    );
    expect(screen.getByRole("status")).not.toHaveTextContent(/automatic|dates are ignored/u);
  });

  it("says the links and the provision lines the copy of rows from a grid leaves behind, and the rows of another project pasted as a spreadsheet's block [WF-IHM-0180-A] [US-3990]", () => {
    const props = { onApply: vi.fn(), onAbandon: vi.fn(), onMode: vi.fn(), onClosed: vi.fn() };
    const plan = example("paste_plan_inserting_reordered") as PastePlan;
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 4,
      mode: "insert",
      target: report.target,
      shown: [],
      source: undefined,
      foreign: false,
      plan: { ...plan, dropped: { links: 2, provision_lines: 1 } },
      applying: false,
    };
    const dropped = inLanguage(<PasteDialog pasting={pasting} {...props} />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent(
      "2 liaisons vers des tâches hors de la copie sont abandonnées.",
    );
    expect(status).toHaveTextContent("1 ligne de provision d’un risque n’est pas copiée.");
    expect(status).not.toHaveTextContent("autre projet");
    dropped.unmount();
    const none = inLanguage(
      <PasteDialog
        pasting={{ ...pasting, plan: { ...plan, dropped: { links: 0, provision_lines: 0 } } }}
        {...props}
      />,
    );
    expect(screen.getByRole("status")).not.toHaveTextContent(/abandonnée|provision/u);
    none.unmount();
    const foreign = inLanguage(
      <PasteDialog pasting={{ ...pasting, foreign: true, mode: "replace" }} {...props} />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      "Ces lignes viennent d’un autre projet : elles se collent comme un bloc de tableur, par leurs colonnes affichées.",
    );
    foreign.unmount();
    inLanguage(<PasteDialog pasting={{ ...pasting, foreign: true }} {...props} />, "en");
    expect(screen.getByRole("status")).toHaveTextContent("These rows come from another project");
  });

  it("offers both modes, the one chosen checked, and asks the block again when the other is chosen [US-3970] [WF-IHM-0050-A]", async () => {
    const onMode = vi.fn();
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 4,
      mode: "replace",
      target: report.target,
      shown: [],
      plan: unknown,
      source: undefined,
      foreign: false,
      applying: false,
    };
    const { unmount } = inLanguage(<PasteDialog pasting={pasting} {...props} onMode={onMode} />);
    const modes = within(screen.getByRole("dialog")).getByRole("radiogroup", {
      name: "Mode du collage",
    });
    expect(within(modes).getByRole("radio", { name: /Remplacer/ })).toBeChecked();
    // Choosing the mode already chosen asks nothing.
    await userEvent.click(within(modes).getByRole("radio", { name: /Remplacer/ }));
    expect(onMode).not.toHaveBeenCalled();
    await userEvent.click(within(modes).getByRole("radio", { name: /Insérer/ }));
    expect(onMode).toHaveBeenCalledExactlyOnceWith("insert");
    unmount();
    // Inserting says where it creates, not « à la suite de la dernière tâche ».
    const plan = example("paste_plan_inserting_headers") as PastePlan;
    inLanguage(<PasteDialog pasting={{ ...pasting, mode: "insert", plan }} {...props} />);
    expect(
      within(screen.getByRole("dialog")).getByRole("radio", { name: /Insérer/ }),
    ).toBeChecked();
    expect(screen.getByRole("status")).toHaveTextContent(
      "2 tâches seront créées après la tâche active et ses subordonnées.",
    );
    expect(screen.getByRole("status")).not.toHaveTextContent("après la ligne");
  });

  it("says it in English too, and says nothing of columns when the plan holds none [US-3950]", () => {
    const plan: PastePlan = { ...unknown, columns: [{ column: "label" }] };
    const pasting: Pasting = {
      block: UNKNOWN,
      width: 1,
      mode: "replace",
      target: report.target,
      shown: [{ column: "label", header: "Label shown" }],
      plan,
      source: undefined,
      foreign: false,
      applying: false,
    } as const;
    const { unmount } = inLanguage(<PasteDialog pasting={pasting} {...props} />, "en");
    expect(screen.getByText("Block column 1 → column “Label shown”")).toBeVisible();
    unmount();
    inLanguage(<PasteDialog pasting={{ ...pasting, plan: { ...plan, columns: [] } }} {...props} />);
    expect(screen.queryByRole("region", { name: "Où vont les colonnes du bloc" })).toBeNull();
  });
});

describe("the refusal of a cell that is not read says its motive [#5658]", () => {
  it("renders params.motive with the messages of the entry of a cell, in French and in English [WF-IHM-0050-A] [US-3970]", () => {
    // `paste_plan_refused_motive`: a quantity that is not a number, an amount of three decimals.
    const plan = example("paste_plan_refused_motive") as PastePlan;
    for (const [locale, texts] of [
      ["fr", ["pas un nombre", "deux décimales au plus"]],
      ["en", ["not a number", "two decimals at most"]],
    ] as const) {
      const shown = inLanguage(
        <PasteDialog
          pasting={{
            block: UNKNOWN.concat([[""]]),
            width: 4,
            mode: "replace",
            target: report.target,
            shown: [],
            plan,
            source: undefined,
            foreign: false,
            applying: false,
          }}
          onApply={vi.fn()}
          onAbandon={vi.fn()}
          onMode={vi.fn()}
          onClosed={vi.fn()}
        />,
        locale,
      );
      const items = within(screen.getByRole("dialog")).getAllByRole("listitem");
      texts.forEach((text, index) => {
        expect(items[index]?.firstElementChild?.textContent.toLowerCase()).toContain(text);
      });
      shown.unmount();
    }
  });

  it("tells the motives of a duration and of a date as the entry of a cell does [#5658] [WF-IHM-0050-A]", () => {
    // The refusal of the example, as a duration and as a date are refused.
    const plan = example("paste_plan_refused_motive") as PastePlan;
    const [refusal] = plan.rejected;
    const motives = ["notADuration", "notADate"] as const;
    const rejected: PasteRejection[] =
      refusal === undefined
        ? []
        : motives.map((motive, row) => ({
            ...refusal,
            row,
            code: motive === "notADate" ? "DATE_INVALID" : "NUMBER_INVALID",
            params: { motive },
          }));
    inLanguage(
      <PasteDialog
        pasting={{
          block: UNKNOWN,
          width: 4,
          mode: "replace",
          target: report.target,
          shown: [],
          plan: { ...plan, rejected },
          source: undefined,
          foreign: false,
          applying: false,
        }}
        onApply={vi.fn()}
        onAbandon={vi.fn()}
        onMode={vi.fn()}
        onClosed={vi.fn()}
      />,
    );
    const items = within(screen.getByRole("dialog")).getAllByRole("listitem");
    expect(items[0]?.firstElementChild?.textContent.toLowerCase()).toContain("pas une durée");
    expect(items[1]?.firstElementChild?.textContent.toLowerCase()).toContain("pas une date");
  });

  it("tells the motive alone, with the example of the column, on the rows refused by a paste applied [#5658] [WF-IHM-0050-A]", () => {
    const [refusal] = partial.rejected;
    const rejected = [
      {
        ...refusal,
        row: 0,
        column: "quantity",
        code: "NUMBER_INVALID",
        params: { motive: "notANumber" },
      },
      {
        ...refusal,
        row: 1,
        column: "unit_disbursement",
        code: "NUMBER_INVALID",
        params: { motive: "twoDecimals" },
      },
      {
        ...refusal,
        row: 1,
        column: "payment_delay_days",
        code: "NUMBER_INVALID",
        params: { motive: "notANumber" },
      },
      {
        ...refusal,
        row: 2,
        column: "unit_disbursement",
        code: "NUMBER_INVALID",
        params: { motive: "notANumber" },
      },
    ] as PasteRejection[];
    inLanguage(
      <PasteAppliedNotice
        applied={{ ...report, rejected }}
        onClear={vi.fn()}
        onDismissed={vi.fn()}
      />,
    );
    const items = screen.getAllByRole("listitem");
    // The motive replaces the message of the code, which would only repeat it.
    expect(items[0]).toHaveTextContent(
      "Ligne 1 du bloc — Ce n’est pas un nombre : saisissez-le comme 1 234,5.",
    );
    expect(items[1]).toHaveTextContent(
      /^Ligne 2 du bloc — Un montant a deux décimales au plus : saisissez-le comme 1\s234,56/,
    );
    expect(items[1]).not.toHaveTextContent("Nombre invalide");
    expect(items[2]).toHaveTextContent("saisissez-le comme 30.");
    // A text that is no amount shows the example of an amount, as the entry of the column reads it.
    expect(items[3]).toHaveTextContent(
      /^Ligne 3 du bloc — Ce n’est pas un nombre : saisissez-le comme 1\s234,56/,
    );
  });
});
