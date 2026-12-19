// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, fakeClient } from "@/test/fixtures";

import { type Entry, type Fresh, useEntryGuard } from "./entry-guard";
import { OwnEstimateEntry } from "./own-estimate-entry";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));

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
function Cell({ entry }: { readonly entry: Entry<NodesWritten> }) {
  const guard = useEntryGuard();
  const [told, setTold] = useState<string>();
  return (
    <div>
      <button
        type="button"
        onClick={() => {
          void guard(entry).then((outcome) => {
            setTold(outcome.kind);
          });
        }}
      >
        Saisir
      </button>
      <output aria-label="Réponse">{told}</output>
    </div>
  );
}

/** Mount the own estimate in arrears, with the entry the user makes. */
function mount(answers: FakeAnswers, entry: Entry<NodesWritten>) {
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
});
