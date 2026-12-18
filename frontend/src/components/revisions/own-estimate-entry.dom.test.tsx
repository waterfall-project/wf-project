// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { refresh } from "next/cache";
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { type Entry, type Fresh, useEntryGuard, useStructureUpdate, withheld } from "./entry-guard";
import { OwnEstimateEntry } from "./own-estimate-entry";
import { signals } from "./rebase-report";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));

type Report = components["schemas"]["StructureRebaseReport"];
type Problem = components["schemas"]["Problem"];
type NodesWritten = components["schemas"]["NodesWritten"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
// The own estimate in arrears of the structures of the witness (`structures`), and the one a
// marking pruned.
const LATE = "01926f3a-7c00-7000-8000-000000000206";
const PRUNED = "01926f3a-7c00-7000-8000-000000000209";
const STRUCTURE = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}";
const REPORT = `GET ${STRUCTURE}/rebase` as const;
const REBASE = `POST ${STRUCTURE}/rebase` as const;
const RECOMPOSE = `POST ${STRUCTURE}/recompose` as const;
const NODES = `GET ${STRUCTURE}/nodes` as const;
// A line of the own estimate of the witness, which accepts its quantity, and a node it does not
// have.
const LINE = "01926f3a-7c00-7000-8000-000000002053";
const ABSENT = "01926f3a-7c00-7000-8000-000000009999";

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** Two entries made one after the other, with no wait between them: the guard is asked twice. */
function Twice({ write }: { readonly write: () => Promise<Outcome<string>> }) {
  const guard = useEntryGuard();
  const [told, setTold] = useState<string[]>([]);
  return (
    <div>
      <button
        type="button"
        onClick={() => {
          for (const entry of [guard(write), guard(write)]) {
            void entry.then((outcome) => {
              setTold((before) => [...before, outcome.kind]);
            });
          }
        }}
      >
        Saisir deux fois
      </button>
      <output aria-label="Réponses">{told.join(",")}</output>
    </div>
  );
}

/** A grid's cell: one write, which goes through the guard of the own estimate. */
function Cell({ write }: { readonly write: () => Promise<Outcome<string>> }) {
  const guard = useEntryGuard();
  const [told, setTold] = useState<string>();
  return (
    <div>
      <button
        type="button"
        onClick={() => {
          void guard(write).then((outcome) => {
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

/** What a write of a line answers, with the counters it moved the line and the structure on to. */
function written(lockVersion: number, structureLockVersion: number): NodesWritten {
  const answer = example("estimate_line_updated") as NodesWritten;
  return {
    ...answer,
    nodes: answer.nodes.map((node) => ({ ...node, node_id: LINE, lock_version: lockVersion })),
    structure_lock_version: structureLockVersion,
  };
}

/** An entry into the quantity of the line, which notes the counters it is sent with. */
function quantity(
  sent: (Fresh | undefined)[],
  options: {
    readonly node?: string;
    readonly field?: string;
    readonly moved?: number;
    /** Answered with a counter gone stale. */
    readonly stale?: boolean;
  } = {},
): Entry<NodesWritten> {
  const node = options.node ?? LINE;
  return {
    nodes: [node],
    fields: [options.field ?? "estimate_line.quantity"],
    send: (fresh) => {
      // A copy: the guard moves the counters on as the answers come.
      sent.push(fresh === undefined ? undefined : { ...fresh, nodes: new Map(fresh.nodes) });
      if (options.stale === true) {
        const problem = example("org_node_update_stale") as Problem;
        return Promise.resolve({ kind: "stale" as const, problem, conflictingObjectId: null });
      }
      return Promise.resolve({
        kind: "done" as const,
        data: written(options.moved ?? 9, 7),
      });
    },
  };
}

/** What an entry was answered: done, or the code of the refusal and those of its fields. */
function toldOf(outcome: Outcome<NodesWritten>): string {
  if (outcome.kind === "done" || outcome.kind === "unreachable") {
    return outcome.kind;
  }
  const fields = (outcome.problem.fields ?? []).map((field) => `:${field.pointer}:${field.code}`);
  return [outcome.problem.code, ...fields].join("");
}

/** Entries made one after the other, with no wait between them, each through the guard. */
function Entered({
  entries,
  later,
}: {
  readonly entries: readonly Entry<NodesWritten>[];
  /**
   * A write of a function — the timelines —, made by a second button once the first are under way.
   */
  readonly later?: (() => Promise<Outcome<NodesWritten>>) | undefined;
}) {
  const guard = useEntryGuard();
  const [told, setTold] = useState<string[]>([]);
  return (
    <div>
      <button
        type="button"
        onClick={() => {
          for (const entry of entries) {
            void guard(entry).then((outcome) => {
              setTold((before) => [...before, toldOf(outcome)]);
            });
          }
        }}
      >
        Saisir la quantité
      </button>
      {later === undefined ? null : (
        <button
          type="button"
          onClick={() => {
            void guard(later).then((outcome) => {
              setTold((before) => [...before, toldOf(outcome)]);
            });
          }}
        >
          Inscrire
        </button>
      )}
      <output aria-label="Saisies">{told.join(",")}</output>
    </div>
  );
}

/**
 * The contractualisation, as far as it asks the screen the update of the amendment first; and, made
 * in the same instant, an entry of the grid, while the update is under way.
 */
function Merge({ during }: { readonly during?: Entry<NodesWritten> | undefined }) {
  const update = useStructureUpdate();
  const guard = useEntryGuard();
  const [told, setTold] = useState<string>();
  const [entered, setEntered] = useState<string>();
  return (
    <div>
      {update === undefined ? null : (
        <button
          type="button"
          onClick={() => {
            void update().then((settled) => {
              setTold(settled.kind);
            });
            if (during !== undefined) {
              void guard(during).then((outcome) => {
                setEntered(toldOf(outcome));
              });
            }
          }}
        >
          Contractualiser
        </button>
      )}
      <output aria-label="Mise à jour d’abord">{told}</output>
      <output aria-label="Saisie pendant la mise à jour">{entered}</output>
    </div>
  );
}

/** How the own estimate, or the amendment, is mounted. */
interface Mounting {
  readonly structureId?: string;
  readonly nature?: "risk" | "amendment";
  readonly label?: string;
  readonly update?: boolean;
  /** The counter of the structure the page read. */
  readonly version?: number;
  readonly late?: boolean;
  readonly recompose?: boolean;
  readonly write?: () => Promise<Outcome<string>>;
  readonly entries?: readonly Entry<NodesWritten>[];
  readonly later?: (() => Promise<Outcome<NodesWritten>>) | undefined;
  /** An entry made in the instant the contractualisation asks the update. */
  readonly during?: Entry<NodesWritten> | undefined;
}

/** The page of the own estimate, or of the amendment, as it mounts it. */
function page(options: Mounting, write: () => Promise<Outcome<string>>) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <main>
        <OwnEstimateEntry
          estimate={{
            projectId: PROJECT,
            revisionId: REVISION,
            structureId: options.structureId ?? LATE,
            label: options.label ?? "Indisponibilité de l’automaticien",
            nature: options.nature ?? "risk",
          }}
          late={options.late ?? true}
          recompose={options.recompose ?? false}
          update={options.update}
          version={options.version}
          head={<Merge during={options.during} />}
        >
          <Cell write={write} />
          <Twice write={write} />
          <Entered entries={options.entries ?? []} later={options.later} />
        </OwnEstimateEntry>
      </main>
    </NextIntlClientProvider>
  );
}

/** The page mounted last, which a test reads anew. */
let mounted: { readonly rerender: (ui: ReactNode) => void } | undefined;

/** The own estimate, or the amendment, mounted as the page mounts it. */
function entry(options: Mounting = {}) {
  const write =
    options.write ?? vi.fn(() => Promise.resolve({ kind: "done" as const, data: "ok" }));
  mounted = render(page(options, write));
  return write;
}

/** The page read anew, the component kept, as `refresh()` reads it in production. */
function readAnew(options: Mounting, write: () => Promise<Outcome<string>>) {
  mounted?.rerender(page(options, write));
}

beforeEach(() => {
  server.client = undefined;
});

describe("the first entry into an own estimate in arrears", () => {
  it("lets the entry go, and reads nothing, on an own estimate up to date [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({});
    const write = entry({ late: false });
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    expect(client.calls).toEqual([]);
  });

  it("updates without asking when the report signals nothing, reads the nodes again and writes the entry from the counters read [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    entry({ entries: [quantity(sent)] });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done");
    });
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
    const read = example("structure_rebase_report_risk_clean") as Report;
    expect(client.calls[1]?.body).toEqual({
      confirmed: true,
      main_structure_lock_version: read.main_structure_lock_version,
      structure_lock_version: read.structure_lock_version,
    });
    // Sent once, from the counters of the nodes read after the update and the structure's answered.
    expect(sent).toHaveLength(1);
    const nodes = example("nodes_risk_estimate") as {
      items: { node_id: string; lock_version: number }[];
    };
    const line = nodes.items.find((node) => node.node_id === LINE);
    expect(sent[0]?.nodes.get(LINE)?.lock_version).toBe(line?.lock_version);
    expect(sent[0]?.structureLockVersion).toBe(
      (example("structure_rebased_risk") as { lock_version: number }).lock_version,
    );
    // Said updated, not withheld: no refusal reached the grid, and no entering again is asked.
    expect(screen.getByText(/a été mis à jour\./)).toBeVisible();
    expect(screen.queryByText(/Saisissez de nouveau/)).toBeNull();
    expect(screen.queryByRole("region", { name: "Mise à jour du chiffrage du risque" })).toBeNull();
    // Updated once: the next entry goes as it is, and reads nothing more.
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]).toBeUndefined();
    expect(client.calls).toHaveLength(3);
  });

  it("writes nothing and refuses the entry as the service would when the node is gone after the update, or no longer accepts the field, and says it once [US-3140] [WF-RIS-0070-A]", async () => {
    serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    entry({
      entries: [
        quantity(sent, { node: ABSENT }),
        quantity(sent, { field: "estimate_line.unit_disbursement" }),
      ],
    });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent(
        "NOT_FOUND,VALIDATION_FAILED:/unit_disbursement:FIELD_NOT_ACCEPTED",
      );
    });
    expect(sent).toEqual([]);
    // The refusal is the grid's to tell, where the entry was made: the guard says only the update.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText(/a été mis à jour\./)).toBeVisible();
    expect(screen.queryByText(/Saisissez de nouveau/)).toBeNull();
  });

  it("writes an entry made while those held back are still being written after them, from the counters they answered, not from the grid's [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    const answered = quantity(sent, { moved: 4 });
    // The first write held back for the update is held on its way: the second entry is made
    // meanwhile.
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const first: Entry<NodesWritten> = {
      ...answered,
      send: async (fresh) => {
        const outcome = answered.send(fresh);
        if (sent.length === 1) {
          await held;
        }
        return outcome;
      },
    };
    entry({ entries: [first] });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    // Not sent while the one before is not answered, and not from the counters of the grid.
    expect(sent).toHaveLength(1);
    release();
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done,done");
    });
    expect(sent).toHaveLength(2);
    expect(sent[1]?.nodes.get(LINE)?.lock_version).toBe(4);
    expect(sent[1]?.structureLockVersion).toBe(7);
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
  });

  it("sends a gesture made while an entry is still being written from the counters read, not from the grid's: no stale counter, no 409 [US-3140] [WF-RIS-0070-A]", async () => {
    serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    const answered = quantity(sent, { moved: 4 });
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const first: Entry<NodesWritten> = {
      ...answered,
      send: async (fresh) => {
        const outcome = answered.send(fresh);
        await held;
        return outcome;
      },
    };
    // A gesture of structure: it touches no field, and carries the counter of the structure.
    const gesture: Entry<NodesWritten> = { nodes: [LINE], fields: [], send: answered.send };
    entry({ entries: [first, gesture] });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    release();
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done,done");
    });
    expect(sent[1]?.nodes.get(LINE)?.lock_version).toBe(4);
    expect(sent[1]?.structureLockVersion).toBe(7);
  });

  it("holds back a write of a function made while entries are still being written, which would go from the counters of the grid [US-3140] [WF-RIS-0070-A]", async () => {
    serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    const answered = quantity(sent, { moved: 4 });
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const first: Entry<NodesWritten> = {
      ...answered,
      send: async (fresh) => {
        const outcome = answered.send(fresh);
        await held;
        return outcome;
      },
    };
    const later = vi.fn(() => Promise.resolve({ kind: "done" as const, data: written(1, 1) }));
    entry({ entries: [first], later });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    await userEvent.click(screen.getByRole("button", { name: "Inscrire" }));
    release();
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done");
    });
    // Not called with a stale counter: held back, and the entering again is asked.
    expect(later).not.toHaveBeenCalled();
    expect(await screen.findByText(/Saisissez de nouveau/)).toBeVisible();
  });

  it("writes the entries made while the update is under way one after the other, each from the counters the one before answered [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
      [NODES]: "nodes_risk_estimate",
    });
    const sent: (Fresh | undefined)[] = [];
    // The counters the second entry saw when it was sent: the first answered them.
    const seen: number[] = [];
    const first = quantity(sent, { moved: 4 });
    const second: Entry<NodesWritten> = {
      ...first,
      send: (fresh) => {
        seen.push(fresh?.nodes.get(LINE)?.lock_version ?? -1, fresh?.structureLockVersion ?? -1);
        return first.send(fresh);
      },
    };
    entry({ entries: [first, second] });
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done,done");
    });
    // One reading, one update, one reading of the nodes, and two writes in the order of the
    // entries.
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
    expect(sent).toHaveLength(2);
    expect(seen).toEqual([4, 7]);
  });

  it("starts one reading and one update for the entries made while it is under way [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
    });
    const write = entry();
    await userEvent.click(screen.getByRole("button", { name: "Saisir deux fois" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Réponses" })).toHaveTextContent(
        "conflict,conflict",
      );
    });
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE]);
    expect(write).not.toHaveBeenCalled();
  });

  it("reads the report again at the next entry when the service refuses an entry for the own estimate being out of date [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
    });
    entry({ write: () => Promise.resolve(withheld<string>()) });
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    // Updated: this entry goes, and the service says it late again.
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Réponse" })).toHaveTextContent("conflict");
    });
    expect(client.calls).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, REPORT, REBASE]);
    });
  });

  it("presents a value kept against the project, with the severity and the provision recomputed, and withholds the entry [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({ [REPORT]: "structure_rebase_report_risk" });
    const write = entry();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", {
      name: "Mise à jour du chiffrage du risque",
    });
    expect(prompt).toHaveTextContent("garde une valeur contre le projet");
    const recomputed = within(prompt).getByRole("list", {
      name: "Gravité et provision recalculées",
    });
    expect(recomputed).toHaveTextContent("1 249 880,00");
    expect(recomputed).toHaveTextContent("499 952,00");
    expect(within(prompt).getByRole("list", { name: "Écarts par changement" })).toHaveTextContent(
      "gardée par le chiffrage du risque",
    );
    expect(write).not.toHaveBeenCalled();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
    expect(screen.getByRole("status", { name: "Réponse" })).toHaveTextContent("conflict");
    // Withheld for a confirmation, and nowhere said up to date: nothing was updated.
    expect(prompt).toHaveTextContent("confirmez-la, puis saisissez de nouveau");
    expect(screen.queryByText(/est à jour/)).toBeNull();
    expect(screen.queryByText(/a été mis à jour/)).toBeNull();
    await expectAccessible(prompt);
  });

  it("applies the update once confirmed, with the two counters read, and says it done [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REPORT]: "structure_rebase_report_risk",
      [REBASE]: "structure_rebased_risk",
    });
    entry();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", {
      name: "Mise à jour du chiffrage du risque",
    });
    await userEvent.click(
      within(prompt).getByRole("button", {
        name: "Confirmer la mise à jour du chiffrage du risque",
      }),
    );
    const read = example("structure_rebase_report_risk") as Report;
    await waitFor(() => {
      expect(client.calls.find((call) => call.route === REBASE)?.body).toEqual({
        confirmed: true,
        main_structure_lock_version: read.main_structure_lock_version,
        structure_lock_version: read.structure_lock_version,
      });
    });
    expect(await screen.findByText(/est à jour\. Saisissez de nouveau/)).toBeVisible();
    expect(screen.queryByRole("region", { name: "Mise à jour du chiffrage du risque" })).toBeNull();
  });

  it("says what is to correct in the own estimate when the report refuses, offers no confirmation and withholds the entry [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({ [REPORT]: "structure_rebase_report_risk_refused" });
    const write = entry();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    const prompt = await screen.findByRole("region", {
      name: "Mise à jour du chiffrage du risque",
    });
    expect(prompt).toHaveTextContent("est refusée : corrigez le chiffrage du risque");
    expect(within(prompt).getByRole("alert")).toHaveTextContent("motif refuse la mise à jour");
    expect(
      within(prompt).queryByRole("button", {
        name: "Confirmer la mise à jour du chiffrage du risque",
      }),
    ).toBeNull();
    expect(write).not.toHaveBeenCalled();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
    await expectAccessible(prompt);
  });

  it("signals nothing when a report keeps nothing and refuses nothing, whatever the severity it recomputes [US-3140] [WF-RIS-0070-A]", () => {
    expect(signals(example("structure_rebase_report_risk") as Report)).toBe(true);
    expect(signals(example("structure_rebase_report_risk_clean") as Report)).toBe(false);
    expect(signals(example("structure_rebase_report_risk_refused") as Report)).toBe(true);
  });
});

describe("the opening of an own estimate a marking pruned", () => {
  it("recomposes it at once, without a body or a question, and reads no report when it is up to date [US-3140] [WF-RIS-0030]", async () => {
    const client = serve({ [RECOMPOSE]: "structure_recomposed" });
    entry({ structureId: PRUNED, late: false, recompose: true });
    await waitFor(() => {
      expect(client.calls.map((call) => call.route)).toEqual([RECOMPOSE]);
    });
    expect(client.calls[0]?.path).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/structures/${PRUNED}/recompose`,
    );
    expect(screen.queryByRole("region", { name: "Mise à jour du chiffrage du risque" })).toBeNull();
    // Once, though the effect may run twice.
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(client.calls).toHaveLength(1);
  });

  it("does not recompose an own estimate that lists no `recompose` available [US-3140] [WF-RIS-0030]", async () => {
    const client = serve({});
    entry({ structureId: PRUNED, late: false, recompose: false });
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(client.calls).toEqual([]);
  });

  it("recomposes an own estimate that stays in arrears, then updates it without a question, and the entry that follows goes [US-3140] [WF-RIS-0030] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [RECOMPOSE]: "structure_recomposed_late",
      [REPORT]: "structure_rebase_report_risk_clean",
      [REBASE]: "structure_rebased_risk",
    });
    const write = entry({ structureId: PRUNED, late: false, recompose: true });
    await waitFor(() => {
      expect(client.calls.map((call) => call.route)).toEqual([RECOMPOSE, REPORT, REBASE]);
    });
    await waitFor(() => {
      expect(screen.queryByText(/Mise à jour du chiffrage du risque « /)).toBeNull();
    });
    expect(screen.queryByRole("region", { name: "Mise à jour du chiffrage du risque" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    expect(client.calls).toHaveLength(3);
  });

  it("tells the refusal of the recomposition, and reads and updates nothing [US-3140] [WF-RIS-0030]", async () => {
    const client = serve({
      [RECOMPOSE]: {
        problem: {
          ...(example("structure_recompose_revision_marked") as Problem),
          status: 409 as const,
        },
      },
    });
    entry({ structureId: PRUNED, late: false, recompose: true });
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(client.calls.map((call) => call.route)).toEqual([RECOMPOSE]);
    expect(screen.queryByText(/Préparation du risque/)).toBeNull();
  });

  it("presents at the opening what the update keeps after a recomposition that leaves the own estimate in arrears [US-3140] [WF-RIS-0030] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [RECOMPOSE]: "structure_recomposed_late",
      [REPORT]: "structure_rebase_report_risk",
    });
    const write = entry({ structureId: PRUNED, late: false, recompose: true });
    const prompt = await screen.findByRole("region", {
      name: "Mise à jour du chiffrage du risque",
    });
    expect(prompt).toHaveTextContent("garde une valeur contre le projet");
    expect(client.calls.map((call) => call.route)).toEqual([RECOMPOSE, REPORT]);
    expect(write).not.toHaveBeenCalled();
  });
});

/** What the entry made in the instant the contractualisation asks the update was answered. */
function enteredMeanwhile(): HTMLElement {
  return screen.getByRole("status", { name: "Saisie pendant la mise à jour" });
}

// The amendment in arrears of the structures of the current revision (`structures_amendments`), and
// a line of it that accepts its quantity (`nodes_amendment`).
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000213";
const AMENDMENT_LABEL = "Avenant 2 — reprise des essais";
const AMENDMENT_LINE = "01926f3a-7c00-7000-8000-000000001263";
// No example of the contract reports the update of an amendment that signals nothing: the risk's
// stands for it, the front reading nothing of a report but whether it signals (`signals`). None is
// added: the generator of the fake back writes them (`tools/src/wftools/mockownestimate.py`) and
// the contract cites them, which this lot of the front alone does not change.
const CLEAN = "structure_rebase_report_risk_clean";
/** The update that signals nothing, applied, and the nodes read again after it. */
const AHEAD: FakeAnswers = {
  [REPORT]: CLEAN,
  [REBASE]: "structure_rebased",
  [NODES]: "nodes_amendment",
};

/** The amendment in arrears, mounted as the page mounts it, updated at the opening. */
const AMENDMENT_PAGE: Mounting = {
  structureId: AMENDMENT,
  nature: "amendment",
  label: AMENDMENT_LABEL,
  late: false,
  update: true,
};

/** Let the effects and the answers of the fake back run their course. */
function settle(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 20));
}

describe("the opening of an amendment in arrears", () => {
  it("updates it without a question when the report signals nothing, by the very request the user confirms, and says it [US-4240] [WF-REV-0110-A]", async () => {
    vi.mocked(refresh).mockClear();
    const client = serve({ [REPORT]: CLEAN, [REBASE]: "structure_rebased" });
    entry(AMENDMENT_PAGE);
    expect(
      await screen.findByText(
        `L’avenant « ${AMENDMENT_LABEL} » était à actualiser : il a été mis à jour d’office, sans rien changer de ce qu’il désigne, et la grille présente ce que le projet a reçu.`,
      ),
    ).toBeVisible();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE]);
    expect(client.calls[0]?.path).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/structures/${AMENDMENT}/rebase`,
    );
    // The request « Confirmer la mise à jour » sends: confirmed, with the two counters read — the
    // service records it alike, under the session of the user.
    const read = example(CLEAN) as Report;
    expect(client.calls[1]?.body).toEqual({
      confirmed: true,
      main_structure_lock_version: read.main_structure_lock_version,
      structure_lock_version: read.structure_lock_version,
    });
    // The page is read anew: the amendment is said up to date, and the grid shows what it received.
    expect(refresh).toHaveBeenCalled();
    expect(screen.queryByRole("region", { name: "Mise à jour de l’avenant" })).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    // Once, though the effect may run twice.
    await settle();
    expect(client.calls).toHaveLength(2);
  });

  it("writes an entry made while the update runs after it, from the counters read again, then as it is once the page is read anew [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve(AHEAD);
    const sent: (Fresh | undefined)[] = [];
    const opened: Mounting = {
      ...AMENDMENT_PAGE,
      entries: [quantity(sent, { node: AMENDMENT_LINE })],
    };
    const write = entry(opened);
    // Made once the opening started the update: not sent against the amendment being updated.
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent("done");
    });
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
    const nodes = example("nodes_amendment") as {
      items: readonly { node_id: string; lock_version: number }[];
    };
    expect(sent).toHaveLength(1);
    expect(sent[0]?.nodes.get(AMENDMENT_LINE)?.lock_version).toBe(
      nodes.items.find((node) => node.node_id === AMENDMENT_LINE)?.lock_version,
    );
    expect(sent[0]?.structureLockVersion).toBe(
      (example("structure_rebased") as { lock_version: number }).lock_version,
    );
    // A write of a function, which cannot be built again from the counters read, is held back
    // until the page is read anew, and the entering again is asked.
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Réponse" })).toHaveTextContent("conflict");
    });
    expect(write).not.toHaveBeenCalled();
    expect(await screen.findByText(/a été mis à jour\. Saisissez de nouveau/)).toBeVisible();
    // Read anew, the amendment up to date: the entries go as they are, from the grid's counters.
    readAnew({ ...opened, update: false }, write);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]).toBeUndefined();
    expect(client.calls).toHaveLength(3);
  });

  it("writes the entries as they are when the page, read anew before the update is said applied, says the amendment up to date [US-4240] [WF-REV-0110-A]", async () => {
    serve(AHEAD);
    const write = entry(AMENDMENT_PAGE);
    // `rebaseStructure` refreshes the page before the screen hears that the update was applied.
    readAnew({ ...AMENDMENT_PAGE, update: false }, write);
    expect(await screen.findByText(/mis à jour d’office/)).toBeVisible();
    // A write of a function goes, not held back: the grid holds the counters of the update.
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/Saisissez de nouveau/)).toBeNull();
  });

  it("writes the entries as they are once the page read anew holds the counter the update moved on to, though the amendment fell in arrears again [US-4240] [WF-REV-0110-A]", async () => {
    serve(AHEAD);
    const opened: Mounting = { ...AMENDMENT_PAGE, version: 1 };
    const write = entry(opened);
    expect(await screen.findByText(/mis à jour d’office/)).toBeVisible();
    // The main structure moved again: to update, at the counter the update wrote.
    const rebased = (example("structure_rebased") as { lock_version: number }).lock_version;
    readAnew({ ...opened, version: rebased }, write);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
  });

  it("stops writing from the counters read after the update once the service finds one stale, the page never said up to date [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve(AHEAD);
    const sent: (Fresh | undefined)[] = [];
    const stale = quantity(sent, { node: AMENDMENT_LINE, stale: true });
    const write = entry({ ...AMENDMENT_PAGE, entries: [stale] });
    // Made while the update runs: written after it, from the counters read again, found stale.
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Saisies" })).toHaveTextContent(
        "STALE_LOCK_VERSION",
      );
    });
    expect(sent).toHaveLength(1);
    expect(sent[0]).toBeDefined();
    // Still said to update: the entries go from the grid's counters, a function not held back.
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole("button", { name: "Saisir la quantité" }));
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]).toBeUndefined();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
  });

  it("presents the update that keeps a value against the project, to confirm, without applying it; the entries go as they are [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({ [REPORT]: "structure_rebase_report", [REBASE]: "structure_rebased" });
    const write = entry(AMENDMENT_PAGE);
    const prompt = await screen.findByRole("region", { name: "Mise à jour de l’avenant" });
    expect(prompt).toHaveTextContent("garde une valeur contre le projet");
    expect(prompt).toHaveTextContent(
      "n’est pas appliquée d’office, et l’avenant reste à actualiser",
    );
    expect(within(prompt).getByRole("list", { name: "Écarts par changement" })).toHaveTextContent(
      "1 gardée par l’avenant",
    );
    // The report names the value kept; the severity of a risk is no part of it.
    const kept = within(prompt).getByRole("row", { name: /Mise en service sur site/ });
    expect(kept).toHaveTextContent("Conservé");
    expect(
      within(prompt).queryByRole("list", { name: "Gravité et provision recalculées" }),
    ).toBeNull();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
    expect(screen.queryByText(/mis à jour d’office/)).toBeNull();
    await expectAccessible(prompt);
    // Nothing was applied: the entry goes as it was made, and is not withheld.
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    // Confirmed, with the two counters the report read.
    await userEvent.click(
      within(prompt).getByRole("button", { name: "Confirmer la mise à jour de l’avenant" }),
    );
    const read = example("structure_rebase_report") as Report;
    await waitFor(() => {
      expect(client.calls.find((call) => call.route === REBASE)?.body).toEqual({
        confirmed: true,
        main_structure_lock_version: read.main_structure_lock_version,
        structure_lock_version: read.structure_lock_version,
      });
    });
    expect(await screen.findByText(`L’avenant « ${AMENDMENT_LABEL} » est à jour.`)).toBeVisible();
  });

  it("does not apply an update that is refused, says the amendment still to update and names the motive [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({ [REPORT]: "structure_rebase_report_refused" });
    const write = entry(AMENDMENT_PAGE);
    const prompt = await screen.findByRole("region", { name: "Mise à jour de l’avenant" });
    expect(prompt).toHaveTextContent("est refusée : l’avenant reste à actualiser");
    expect(within(prompt).getByRole("alert")).toHaveTextContent("motif refuse la mise à jour");
    expect(
      within(prompt).queryByRole("button", { name: "Confirmer la mise à jour de l’avenant" }),
    ).toBeNull();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    await expectAccessible(prompt);
  });

  it("reads and updates nothing for whoever may not update it, or in a marked revision, where `rebase` is not listed available [US-4240]", async () => {
    const client = serve({});
    const write = entry({ ...AMENDMENT_PAGE, update: false });
    await settle();
    expect(client.calls).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
    expect(client.calls).toEqual([]);
  });

  it("does not update the amendment that falls in arrears once its grid is open: the grid read anew says it to update [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({ [REPORT]: CLEAN, [REBASE]: "structure_rebased" });
    const write = entry({ ...AMENDMENT_PAGE, update: false });
    readAnew(AMENDMENT_PAGE, write);
    await settle();
    expect(client.calls).toEqual([]);
  });

  it("says nothing at the opening when the amendment was updated already, elsewhere [US-4240]", async () => {
    const client = serve({
      [REPORT]: {
        problem: {
          ...(example("structure_rebase_up_to_date_refused") as Problem),
          status: 409 as const,
        },
      },
    });
    const write = entry(AMENDMENT_PAGE);
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await settle();
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(write).toHaveBeenCalledTimes(1);
  });
});

describe("the update the contractualisation of an amendment asks first", () => {
  it("is run by the screen of the grid, and an entry made meanwhile waits for it [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve(AHEAD);
    const sent: (Fresh | undefined)[] = [];
    // Opened up to date, then read anew in arrears: not updated at the opening.
    const during: Mounting = {
      ...AMENDMENT_PAGE,
      during: quantity(sent, { node: AMENDMENT_LINE }),
    };
    const write = entry({ ...during, update: false });
    readAnew(during, write);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Mise à jour d’abord" })).toHaveTextContent(
        "updated",
      );
    });
    await waitFor(() => {
      expect(enteredMeanwhile()).toHaveTextContent("done");
    });
    // Written once, after the update and from the counters read again: not against the amendment
    // being updated, and not lost.
    expect(client.calls.map((call) => call.route)).toEqual([REPORT, REBASE, NODES]);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.structureLockVersion).toBe(
      (example("structure_rebased") as { lock_version: number }).lock_version,
    );
    // The form of the merge says it, not this screen.
    expect(screen.queryByText(/mis à jour d’office/)).toBeNull();
  });

  it("presents the report that keeps a value on the screen alone, to confirm, the entry made meanwhile going as it is [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({ [REPORT]: "structure_rebase_report" });
    const sent: (Fresh | undefined)[] = [];
    const during: Mounting = {
      ...AMENDMENT_PAGE,
      during: quantity(sent, { node: AMENDMENT_LINE }),
    };
    const write = entry({ ...during, update: false });
    readAnew(during, write);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser" }));
    await waitFor(() => {
      expect(screen.getByRole("status", { name: "Mise à jour d’abord" })).toHaveTextContent(
        "presented",
      );
    });
    // Nothing applied: the entry made meanwhile goes as it was made, from the grid's counters.
    await waitFor(() => {
      expect(enteredMeanwhile()).toHaveTextContent("done");
    });
    expect(sent).toEqual([undefined]);
    // Presented here, to confirm: the form of the merge says only that it does not go through.
    const prompt = await screen.findByRole("region", { name: "Mise à jour de l’avenant" });
    expect(
      within(prompt).getByRole("button", { name: "Confirmer la mise à jour de l’avenant" }),
    ).toBeVisible();
    expect(client.calls.map((call) => call.route)).toEqual([REPORT]);
  });

  it("is not offered on the own estimate of a risk, which no contractualisation updates [US-4240] [WF-RIS-0070-A]", () => {
    serve({});
    entry({ late: false });
    expect(screen.queryByRole("button", { name: "Contractualiser" })).toBeNull();
  });
});
