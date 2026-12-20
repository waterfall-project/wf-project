// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { refresh } from "next/cache";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, fakeClient } from "@/test/fixtures";

import { type Entry, type Fresh, notFound, useEntryGuard } from "./entry-guard";
import { OwnEstimateEntry } from "./own-estimate-entry";
import { useStructureWrites } from "./structure-writes";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), replace: vi.fn() }),
}));

type NodesWritten = components["schemas"]["NodesWritten"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
// The own estimate in arrears of the witness, a task of it whose lineage the report that keeps a
// value does not name, and the line of it that report names (`structure_rebase_report_risk`).
const LATE = "01926f3a-7c00-7000-8000-000000000206";
const TASK = "01926f3a-7c00-7000-8000-000000002021";
const LINE = "01926f3a-7c00-7000-8000-000000002053";
const STRUCTURE = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}";
const REPORT = `GET ${STRUCTURE}/rebase` as const;
const REBASE = `POST ${STRUCTURE}/rebase` as const;
const NODES = `GET ${STRUCTURE}/nodes` as const;
const UPDATE_TITLE = "Mise à jour du chiffrage du risque";
const CONFIRM_UPDATE = "Confirmer la mise à jour du chiffrage du risque";

const CONFIRMABLE: FakeAnswers = {
  [REPORT]: "structure_rebase_report_risk",
  [REBASE]: "structure_rebased_risk",
  [NODES]: "nodes_risk_estimate",
};

beforeEach(() => {
  server.client = undefined;
  vi.mocked(refresh).mockClear();
});

/** What a write of a node answers. */
function written(): NodesWritten {
  const answer = example("estimate_line_updated") as NodesWritten;
  return { ...answer, structure_lock_version: 7 };
}

/** An entry into a node, which notes the counters it is sent with and says what it entered. */
function entered(
  sent: (Fresh | undefined)[],
  node: string,
  facet: "task" | "estimate_line",
  field: string,
  value: string,
): Entry<NodesWritten> {
  return {
    nodes: [node],
    fields: [`${facet}.${field}`],
    entered: {
      facet,
      label: facet === "task" ? "Installation sur site" : "Raccordement des borniers",
      values: [{ field, value }],
    },
    send: (fresh) => {
      sent.push(fresh === undefined ? undefined : { ...fresh, nodes: new Map(fresh.nodes) });
      return Promise.resolve({ kind: "done" as const, data: written() });
    },
  };
}

/** A grid's cell, which enters the entry through the guard of the own estimate. */
function Cell({
  entry,
  name = "Saisir",
}: {
  readonly entry: Entry<NodesWritten>;
  readonly name?: string;
}) {
  const guard = useEntryGuard();
  const writes = useStructureWrites();
  const [told, setTold] = useState<string>();
  return (
    <div>
      <output aria-label="Écritures">{writes}</output>
      <button
        type="button"
        onClick={() => {
          void guard(entry).then((outcome) => {
            setTold(outcome.kind);
          });
        }}
      >
        {name}
      </button>
      <output aria-label="Réponse">{told}</output>
    </div>
  );
}

/** Mount the own estimate in arrears, with the entry the user makes. */
function mount(answers: FakeAnswers, entry: Entry<NodesWritten>, ...others: Entry<NodesWritten>[]) {
  const client = fakeClient(answers);
  server.client = client;
  render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <OwnEstimateEntry
        estimate={{
          projectId: PROJECT,
          revisionId: REVISION,
          structureId: LATE,
          label: "Indisponibilité de l’automaticien",
          nature: "risk",
        }}
        late
        recompose={false}
        head={null}
      >
        <Cell entry={entry} />
        {others.map((other, index) => (
          <Cell key={other.fields.join()} entry={other} name={`Saisir ${String(index + 2)}`} />
        ))}
      </OwnEstimateEntry>
    </NextIntlClientProvider>,
  );
  return client;
}

describe("the entry the update presented to confirm withholds [US-4980]", () => {
  it("is kept, and written again from the line read anew once the update is confirmed, when the report does not name its lineage [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    const client = mount(
      CONFIRMABLE,
      entered(sent, TASK, "task", "label", "Installation et essais"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    // Withheld for the confirmation, said kept, with the value entered.
    expect(sent).toEqual([]);
    expect(screen.getByRole("status", { name: "Réponse" })).toHaveTextContent("conflict");
    expect(prompt).toHaveTextContent(
      "Votre saisie est gardée : elle est rejouée après la confirmation",
    );
    expect(prompt).toHaveTextContent(
      "Libellé de « Installation sur site » : Installation et essais",
    );
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(
      await screen.findByText(
        "Le chiffrage du risque « Indisponibilité de l’automaticien » est à jour, et votre saisie a été rejouée.",
      ),
    ).toBeVisible();
    // Written once, from the counter of the line read after the update: nothing to enter again.
    expect(sent).toHaveLength(1);
    const nodes = example("nodes_risk_estimate") as {
      items: { node_id: string; lock_version: number }[];
    };
    expect(sent[0]?.nodes.get(TASK)?.lock_version).toBe(
      nodes.items.find((node) => node.node_id === TASK)?.lock_version,
    );
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
    expect(screen.queryByText(/Saisissez de nouveau/)).toBeNull();
  });

  it("is not written again when the report names its lineage: the screen says the value that was entered [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    mount(CONFIRMABLE, entered(sent, LINE, "estimate_line", "hours", "30"));
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(await screen.findByText(/Votre saisie n’a pas été rejouée/)).toBeVisible();
    // The value entered is said, for the user to enter it again if they still want it.
    expect(screen.getByText("Charge de « Raccordement des borniers » : 30")).toBeVisible();
    expect(sent).toEqual([]);
  });

  it("is never written when the report refuses: the screen says it was not written, with its value [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    const client = mount(
      { [REPORT]: "structure_rebase_report_risk_refused" },
      entered(sent, TASK, "task", "label", "Installation et essais"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    expect(prompt).toHaveTextContent("Votre saisie n’a pas été écrite");
    expect(prompt).toHaveTextContent(
      "Libellé de « Installation sur site » : Installation et essais",
    );
    expect(within(prompt).queryByRole("button", { name: CONFIRM_UPDATE })).toBeNull();
    await userEvent.click(within(prompt).getByRole("button", { name: "Fermer" }));
    expect(sent).toEqual([]);
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
  });

  it("reads the page anew and counts what it wrote again, as any write of the structure [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    mount(CONFIRMABLE, entered(sent, TASK, "task", "label", "Installation et essais"));
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    expect(screen.getByRole("status", { name: "Écritures" })).toHaveTextContent("0");
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    await screen.findByText(/votre saisie a été rejouée/);
    expect(screen.getByRole("status", { name: "Écritures" })).toHaveTextContent("1");
    // Once for the update, once for the entry written again: the grid takes its counters.
    expect(refresh).toHaveBeenCalledTimes(2);
  });

  it("tells a write that rejects, with what was entered, instead of losing it silently [US-4980] [WF-RIS-0070-A]", async () => {
    const entry: Entry<NodesWritten> = {
      ...entered([], TASK, "task", "label", "Installation et essais"),
      send: () => Promise.reject(new Error("réseau")),
    };
    mount(CONFIRMABLE, entry);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(await screen.findByText(/Votre saisie n’a pas été écrite/)).toBeVisible();
    expect(
      screen.getByText(/Libellé de « Installation sur site » : Installation et essais/),
    ).toBeVisible();
    expect(screen.queryByText(/a été rejouée/)).toBeNull();
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("tells the refusal above and the entry not written, when the nodes cannot be read to write it again [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    // The contract declares the 404 of the read of the nodes: the structure is not found.
    mount(
      { ...CONFIRMABLE, [NODES]: { problem: { code: "NOT_FOUND", status: 404 } } },
      entered(sent, TASK, "task", "label", "Installation et essais"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    // The refusal is said as an alert, and the entry, not written, points to it: above it.
    const alert = await screen.findByRole("alert");
    expect(alert).toBeVisible();
    expect(alert).toHaveTextContent(/introuvable|non trouvé|not found/i);
    const pointer = await screen.findByText(
      /Votre saisie n’a pas été écrite : le refus est dit plus haut\. Saisissez-la de nouveau si vous la voulez toujours\./,
    );
    expect(pointer).toBeVisible();
    expect(alert.compareDocumentPosition(pointer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      screen.getByText(/Libellé de « Installation sur site » : Installation et essais/),
    ).toBeVisible();
    expect(sent).toEqual([]);
    expect(screen.queryByText(/a été rejouée/)).toBeNull();
  });

  it("does not say a refused entry replayed, and counts only the written ones, in a mixed case [US-4980] [WF-RIS-0070-A]", async () => {
    const sent: (Fresh | undefined)[] = [];
    const refused: Entry<NodesWritten> = {
      ...entered([], TASK, "task", "description", "Texte"),
      send: () => Promise.resolve(notFound()),
    };
    const client = mount(
      CONFIRMABLE,
      entered(sent, TASK, "task", "label", "Installation et essais"),
      refused,
    );
    expect(client).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await userEvent.click(screen.getByRole("button", { name: "Saisir 2" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(await screen.findByText(/Votre saisie a été rejouée\./)).toBeVisible();
    expect(screen.getByText(/Votre saisie n’a pas été écrite/)).toBeVisible();
    expect(screen.queryByText(/et vos 2 saisies ont été rejouées/)).toBeNull();
    expect(screen.getAllByRole("status", { name: "Écritures" })[0]).toHaveTextContent("1");
  });

  it("keeps neither a gesture of structure nor a block pasted, which say nothing they entered: they are not replayed [US-4980] [WF-RIS-0070-A]", async () => {
    const send = vi.fn(() => Promise.resolve({ kind: "done" as const, data: written() }));
    const gesture: Entry<NodesWritten> = { nodes: [], fields: [], send };
    mount(CONFIRMABLE, gesture);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    expect(prompt).not.toHaveTextContent("Votre saisie est gardée");
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(
      await screen.findByText(
        "Le chiffrage du risque « Indisponibilité de l’automaticien » est à jour.",
      ),
    ).toBeVisible();
    expect(send).not.toHaveBeenCalled();
    expect(screen.queryByText(/Une saisie dans la grille/)).toBeNull();
    expect(screen.queryByText(/touche la ligne/)).toBeNull();
  });

  it("says a mode and a yes or no in words, not as coded [US-4980]", async () => {
    const entry = entered([], LINE, "estimate_line", "is_critical", "true");
    mount(CONFIRMABLE, {
      ...entry,
      entered: {
        facet: "task",
        label: "Mise en service",
        values: [
          { field: "scheduling_mode", value: "manual" },
          { field: "is_critical", value: "true" },
        ],
      },
    });
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", { name: UPDATE_TITLE });
    await userEvent.click(within(prompt).getByRole("button", { name: CONFIRM_UPDATE }));
    expect(
      await screen.findByText(/Mode de planification de « Mise en service » : Manuel/),
    ).toBeVisible();
    expect(screen.getByText(/Chemin critique de « Mise en service » : Oui/)).toBeVisible();
  });
});
