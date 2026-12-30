// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The amount of an amendment (US-4940, WF-REV-0100): at the head of the grid of the amendment, in
 * the list of the amendments of the screen of the revisions and in the report of its merge, as the
 * service computed it — total and by cost type, signed —, read anew after a series of entries
 * without reading the grid, and said to be read against the project of the last update when the
 * amendment is to update. The service's side (the figures, the calculation) is tested at its own
 * place; the amounts the examples of the contract carry are those served here, and a variant of one
 * line of an example, passed as a prop, stands for the cases no example carries (a negative amount,
 * several cost types, an amendment just created): each test says which.
 */
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { findOffer } from "@/components/commands/offer";
import type { Revision } from "@/components/context/read-only";
import { listedStructure } from "@/components/context/structure";
import { useStructureVersion } from "@/components/grid/structure-version";
import { useUndoRedo } from "@/components/grid/undo-run";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held as heldCalls,
} from "@/test/fixtures";

import { dependentRows } from "./dependents";
import { DependentsPanel } from "./dependents-panel";
import { useEntryGuard } from "./entry-guard";
import { MergeReportBody } from "./merge-amendment-command";
import { OwnEstimateEntry } from "./own-estimate-entry";
import { StructureCommands } from "./structure-commands";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// A reading of the amount that a test holds back, to answer them in the order it chooses.
const held = vi.hoisted((): { readings: ((outcome: unknown) => void)[] | undefined } => ({
  readings: undefined,
}));
vi.mock("@/api/actions/revisions", async (original) => {
  const real = await original<typeof import("@/api/actions/revisions")>();
  return {
    ...real,
    readAmendmentAmount: (...args: Parameters<typeof real.readAmendmentAmount>) =>
      held.readings === undefined
        ? real.readAmendmentAmount(...args)
        : new Promise((resolve) => {
            held.readings?.push(resolve);
          }),
  };
});
// The states set, counted from the moment a test starts counting: React 19 says nothing of a state
// set on a component gone, so that only a count tells that none was.
const stated = vi.hoisted(() => ({ counting: false, sets: 0 }));
vi.mock("react", async (original) => {
  const real = await original<typeof import("react")>();
  return {
    ...real,
    useState: <S,>(initial: S | (() => S)) => {
      const [value, set] = real.useState(initial);
      const counted = real.useCallback(
        (next: React.SetStateAction<S>) => {
          if (stated.counting) {
            stated.sets += 1;
          }
          set(next);
        },
        [set],
      );
      return [value, counted] as const;
    },
  };
});
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

type CostStructure = components["schemas"]["CostStructure"];
type AmendmentAmount = components["schemas"]["AmendmentAmount"];
type NodesWritten = components["schemas"]["NodesWritten"];
type Report = components["schemas"]["StructureMergeReport"];
type Problem = components["schemas"]["Problem"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo" as const;
const REDO = "POST /projects/{project_id}/revisions/{revision_id}/redo" as const;
const STRUCTURES = "GET /projects/{project_id}/revisions/{revision_id}/structures" as const;
const NODES =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes" as const;

/** The amendment not merged of an example of the structures of a revision. */
function amendment(name: "structures" | "structures_amendments"): CostStructure {
  const found = (example(name) as CostStructure[]).find(
    (structure) => structure.kind === "amendment" && !structure.is_merged,
  );
  if (found === undefined) {
    throw new Error(`${name} lists no amendment not merged`);
  }
  return found;
}

/** An amount of a variant: the examples carry one cost type, positive. */
const REMOVING: AmendmentAmount = {
  total: "-250.00",
  by_cost_type: [
    {
      cost_type_id: "01926f3a-7c00-7000-8000-000000000461",
      label: "Main-d’œuvre",
      amount: "-400.00",
    },
    { cost_type_id: "01926f3a-7c00-7000-8000-000000000462", label: "Matériel", amount: "150.00" },
  ],
};

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The structure the cell's grid shows; a test moves it to have the grid leave a structure. */
const shown = { structure: undefined as string | undefined };

/** A cell of a grid: one write, through the guard of the screen, answered as the example does. */
function Cell() {
  const guard = useEntryGuard();
  const scope = {
    project_id: PROJECT,
    revision_id: REVISION,
    structure_id: shown.structure ?? amendment("structures").structure_id,
  };
  // The grid shows the nodes of the change undone, and its reading of them is not this test's.
  const nodes = { read: () => Promise.resolve(), reading: false, knows: () => true };
  const undo = useUndoRedo(scope, useStructureVersion(scope.structure_id, 1), true, nodes);
  return (
    <>
      <button
        type="button"
        onClick={() => {
          undo?.press("undo");
        }}
      >
        Annuler
      </button>
      <button
        type="button"
        onClick={() => {
          undo?.press("redo");
        }}
      >
        Rétablir
      </button>
      <button
        type="button"
        onClick={() => {
          void guard(() =>
            Promise.resolve({
              kind: "done" as const,
              data: example("estimate_line_updated") as NodesWritten,
            }),
          );
        }}
      >
        Saisir
      </button>
      <button
        type="button"
        onClick={() => {
          void guard(() => Promise.resolve({ kind: "unreachable" as const }));
        }}
      >
        Échouer
      </button>
    </>
  );
}

/** The grid screen of an amendment: its commands at the head, and a cell under them. */
function screenOf(structure: CostStructure) {
  const revision = example("revision") as Revision;
  const head = (
    <StructureCommands
      structure={listedStructure(structure)}
      version={structure.lock_version}
      commands={new Set()}
      mergeOffer={findOffer(revision.available_commands, "merge_structure")}
      revision={{ projectId: PROJECT, revisionId: REVISION }}
    />
  );
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <TaskTracker>
        <main>
          <OwnEstimateEntry
            estimate={{
              projectId: PROJECT,
              revisionId: REVISION,
              structureId: structure.structure_id,
              label: structure.label,
              nature: "amendment",
            }}
            late={false}
            recompose={false}
            version={structure.lock_version}
            head={head}
          >
            <Cell />
          </OwnEstimateEntry>
        </main>
      </TaskTracker>
    </NextIntlClientProvider>
  );
}

/** Render the grid screen of an amendment. */
function grid(structure: CostStructure) {
  return render(screenOf(structure));
}

/** The block of the amount, at the head of the grid. */
function block(): HTMLElement {
  return screen.getByRole("region", { name: "Montant de l’avenant" });
}

describe("the amount at the head of the grid of an amendment", () => {
  it("presents the amount the structure lists, in total and by cost type, signed [US-4940]", () => {
    serve({});
    grid(amendment("structures"));
    expect(block()).toHaveTextContent("Montant de l’avenant : +3 180,00");
    const kinds = within(block()).getByRole("list", { name: "Par nature de coût" });
    expect(kinds).toHaveTextContent("Main-d'œuvre +3 180,00");
    expect(screen.queryByText(/À actualiser/)).toBeNull();
  });

  it("presents a negative amount with its sign, and each cost type as received [US-4940]", () => {
    // Variante : l'avenant de `structures`, dont le montant est celui d'un avenant qui retire plus
    // qu'il n'ajoute, sur deux natures de coût.
    serve({});
    grid({ ...amendment("structures"), amount: REMOVING });
    expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    const items = within(block()).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      expect.stringMatching(/^Main-d’œuvre -400,00/),
      expect.stringMatching(/^Matériel \+150,00/),
    ]);
  });

  it("presents the amount of an amendment just created as zero, without a list [WF-REV-0100-A]", () => {
    // Variante : l'avenant de `structures`, dont le montant est celui d'un différentiel qui vient
    // d'être créé.
    serve({});
    grid({ ...amendment("structures"), amount: { total: "0.00", by_cost_type: [] } });
    expect(block()).toHaveTextContent("Montant de l’avenant : 0,00");
    expect(within(block()).queryByRole("list")).toBeNull();
  });

  it("says the amount of an amendment to update is read against the project of its last update [WF-REV-0100-A]", () => {
    // La copie de l'avenant dans la révision de référence, de `structures_amendments`, n'a rien
    // changé à sa base : son montant est nul (#6880) ; une variante lui donne celui de la courante.
    serve({});
    grid({ ...amendment("structures_amendments"), amount: amendment("structures").amount });
    expect(block()).toHaveTextContent("Montant de l’avenant : +3 180,00");
    expect(block()).toHaveTextContent(
      "À actualiser : ce montant se lit contre le projet tel qu’il était à la dernière mise à jour ou à la dernière saisie de l’avenant, non contre le projet d’aujourd’hui.",
    );
  });

  it("reads the amount anew from the structure after an entry, without reading the grid [US-4940]", async () => {
    // Variante : l'avenant de `structures` tel que la page l'a lu avant la saisie, montant nul ;
    // le service, relu, rend celui de l'exemple.
    const client = serve({ [STRUCTURES]: "structures" });
    grid({ ...amendment("structures"), amount: { total: "0.00", by_cost_type: [] } });
    expect(block()).toHaveTextContent("Montant de l’avenant : 0,00");
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : +3 180,00");
    });
    expect(client.calls.map((call) => call.route)).toEqual([STRUCTURES]);
    expect(client.calls.some((call) => call.route === NODES)).toBe(false);
  });

  it("keeps the amount in view and says it may be behind when it cannot be read anew [US-4940]", async () => {
    // Le refus d'un exemple du contrat, d'un statut que l'opération déclare.
    serve({
      [STRUCTURES]: {
        problem: { ...(example("structure_delete_main_refused") as Problem), status: 404 as const },
      },
    });
    grid(amendment("structures"));
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    expect(
      await screen.findByText(
        "Le montant n’a pas pu être relu après la dernière saisie : il peut être en retard.",
      ),
    ).toBeVisible();
    expect(block()).toHaveTextContent("Montant de l’avenant : +3 180,00");
  });

  it("keeps the mention to update after the amount is read anew on an amendment in arrears [US-4940]", async () => {
    // Le montant que la page a lu avant la saisie est celui d'une variante ; le service, relu, rend
    // celui de l'exemple, nul pour cette copie (#6880).
    serve({ [STRUCTURES]: "structures_amendments" });
    grid({ ...amendment("structures_amendments"), amount: REMOVING });
    expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : 0,00");
    });
    expect(block()).toHaveTextContent("À actualiser : ce montant se lit contre le projet");
  });

  it("offers no amount on a structure that has none [US-4940]", () => {
    serve({});
    const risk = (example("structures") as CostStructure[]).find(({ kind }) => kind === "risk");
    if (risk === undefined) {
      throw new Error("no risk in the example");
    }
    grid(risk);
    expect(screen.queryByRole("region", { name: "Montant de l’avenant" })).toBeNull();
  });
});

describe("the last reading of the amount, and the page that prevails", () => {
  const ZERO: AmendmentAmount = { total: "0.00", by_cost_type: [] };
  const BEHIND =
    "Le montant n’a pas pu être relu après la dernière saisie : il peut être en retard.";

  /** Readings held back; each test lets them go. */
  function hold(): ((outcome: unknown) => void)[] {
    const readings: ((outcome: unknown) => void)[] = [];
    held.readings = readings;
    return readings;
  }
  const done = (data: AmendmentAmount | null) => ({ kind: "done" as const, data });

  afterEach(() => {
    held.readings = undefined;
  });

  /** Two entries, the two readings they launch held. */
  async function twoEntries(readings: ((outcome: unknown) => void)[]) {
    const entry = screen.getByRole("button", { name: "Saisir" });
    await userEvent.click(entry);
    await waitFor(() => {
      expect(readings).toHaveLength(1);
    });
    await userEvent.click(entry);
    await waitFor(() => {
      expect(readings).toHaveLength(2);
    });
  }

  it("keeps the amount of the last reading when an earlier one answers after it [US-4940]", async () => {
    serve({});
    const readings = hold();
    grid({ ...amendment("structures"), amount: ZERO });
    await twoEntries(readings);
    act(() => {
      readings[1]?.(done(REMOVING));
    });
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    });
    act(() => {
      readings[0]?.(done(amendment("structures").amount ?? null));
    });
    await act(() => Promise.resolve());
    expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
  });

  it("lets the amount the page brings prevail over one read before it [US-4940]", async () => {
    serve({});
    const readings = hold();
    const structure = { ...amendment("structures"), amount: ZERO };
    const { rerender } = grid(structure);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(readings).toHaveLength(1);
    });
    act(() => {
      readings[0]?.(done(REMOVING));
    });
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    });
    rerender(screenOf({ ...structure, amount: { ...ZERO, total: "12.00" } }));
    expect(block()).toHaveTextContent("Montant de l’avenant : +12,00");
  });

  it("lets the amount the page brings prevail over a reading still on its way [US-4940]", async () => {
    serve({});
    const readings = hold();
    const structure = { ...amendment("structures"), amount: ZERO };
    const { rerender } = grid(structure);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(readings).toHaveLength(1);
    });
    rerender(screenOf({ ...structure, amount: { ...ZERO, total: "12.00" } }));
    act(() => {
      readings[0]?.(done(REMOVING));
    });
    await act(() => Promise.resolve());
    expect(block()).toHaveTextContent("Montant de l’avenant : +12,00");
  });

  it("reads the amount anew after an undo and after a redo, as after an entry [US-4940]", async () => {
    // Variants: the amounts the service would return after the write, the undo and the redo; the
    // undo and the redo are the examples of the contract.
    serve({ [UNDO]: "undo_task_renamed", [REDO]: "redo_task_renamed" });
    const readings = hold();
    grid({ ...amendment("structures"), amount: ZERO });
    const answer = async (index: number, amount: AmendmentAmount) => {
      await waitFor(() => {
        expect(readings).toHaveLength(index + 1);
      });
      act(() => {
        readings[index]?.(done(amount));
      });
    };
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await answer(0, REMOVING);
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    });
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    await answer(1, ZERO);
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : 0,00");
    });
    await userEvent.click(screen.getByRole("button", { name: "Rétablir" }));
    await answer(2, REMOVING);
    await waitFor(() => {
      expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
    });
  });

  it("reads nothing anew when the grid shows another structure as the undo answers [US-4940]", async () => {
    // The undo is given in the structure of the cell, and held; the grid shows another when it
    // answers.
    const calls = heldCalls();
    const client = fakeClient({ [UNDO]: "undo_task_renamed" }, calls.timing);
    server.client = client;
    const readings = hold();
    const structure = { ...amendment("structures"), amount: ZERO };
    const { rerender } = grid(structure);
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    shown.structure = "6f1c2d3e-4a5b-4c6d-8e7f-0a1b2c3d4e5f";
    try {
      rerender(screenOf({ ...structure, structure_id: shown.structure }));
      calls.release();
      await act(() => calls.until);
      await act(() => Promise.resolve());
    } finally {
      shown.structure = undefined;
    }
    expect(readings).toHaveLength(0);
  });

  it("does nothing when the reading answers after the grid is gone [US-4940]", async () => {
    // Observed by the states set after the grid is gone, and the readings launched since: React 19
    // warns of neither, so that a test of the console would pass without the guard of the unmount.
    const client = serve({});
    const readings = hold();
    const { unmount } = grid({ ...amendment("structures"), amount: ZERO });
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(readings).toHaveLength(1);
    });
    unmount();
    stated.sets = 0;
    stated.counting = true;
    try {
      await act(async () => {
        readings[0]?.(done(REMOVING));
        await Promise.resolve();
      });
    } finally {
      stated.counting = false;
    }
    expect(stated.sets).toBe(0);
    expect(readings).toHaveLength(1);
    expect(client.calls).toHaveLength(0);
  });

  it("reads nothing again after a write the service did not accept [US-4940]", async () => {
    const client = serve({ [STRUCTURES]: "structures" });
    grid({ ...amendment("structures"), amount: ZERO });
    await userEvent.click(screen.getByRole("button", { name: "Échouer" }));
    await act(() => Promise.resolve());
    expect(client.calls).toHaveLength(0);
    expect(block()).toHaveTextContent("Montant de l’avenant : 0,00");
  });

  it("clears the notice that the amount may be behind when the page brings another [US-4940]", async () => {
    serve({});
    const readings = hold();
    const structure = amendment("structures");
    const { rerender } = grid(structure);
    await userEvent.click(screen.getByRole("button", { name: "Saisir" }));
    await waitFor(() => {
      expect(readings).toHaveLength(1);
    });
    act(() => {
      readings[0]?.({ kind: "failed", error: "gone" });
    });
    expect(await screen.findByText(BEHIND)).toBeVisible();
    rerender(screenOf({ ...structure, amount: REMOVING }));
    expect(screen.queryByText(BEHIND)).toBeNull();
    expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
  });
});

describe("the amount in the list of the amendments of the revisions", () => {
  /** The panel of the amendments, from the structures given, in French. */
  function panel(structures: readonly CostStructure[]) {
    return render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <TaskTracker>
          <DependentsPanel
            projectId={PROJECT}
            revisionId={REVISION}
            rows={dependentRows(structures, new Set(), new Map())}
          />
        </TaskTracker>
      </NextIntlClientProvider>,
    );
  }

  it("shows the amount of each amendment, signed, in total and by cost type [WF-REV-0100-A]", () => {
    panel([amendment("structures")]);
    const row = screen.getByRole("link", { name: /Avenant 2/ }).closest("tr") as HTMLElement;
    expect(screen.getByRole("columnheader", { name: "Montant" })).toBeVisible();
    expect(row).toHaveTextContent("+3 180,00");
    expect(within(row).getByRole("list", { name: "Par nature de coût" })).toHaveTextContent(
      "Main-d'œuvre +3 180,00",
    );
    expect(within(row).queryByText("(à actualiser)")).toBeNull();
  });

  it("presents a negative amount signed, and says an amount to update is read against its last update [US-4940]", () => {
    // Variante : l'avenant de `structures_amendments`, en retard, d'un montant négatif.
    panel([{ ...amendment("structures_amendments"), amount: REMOVING }]);
    const row = screen.getByRole("link", { name: /Avenant 2/ }).closest("tr") as HTMLElement;
    expect(row).toHaveTextContent("-250,00");
    expect(within(row).getByText("(à actualiser)")).toBeVisible();
  });
});

describe("the amount in the report of the merge", () => {
  /** The report of the merge, in French. */
  function report(read: Report) {
    return render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MergeReportBody report={read} />
      </NextIntlClientProvider>,
    );
  }

  it("presents the same amount as the structure, total and by cost type [WF-REV-0100-A]", () => {
    const read = example("structure_merge_report") as Report;
    report(read);
    expect(block()).toHaveTextContent("Montant de l’avenant : +3 180,00");
    expect(within(block()).getByRole("list", { name: "Par nature de coût" })).toHaveTextContent(
      "Main-d'œuvre +3 180,00",
    );
    expect(read.amount).toEqual(amendment("structures").amount);
  });

  it("presents a negative amount signed [US-4940]", () => {
    // Variante : `structure_merge_report`, d'un avenant qui retire plus qu'il n'ajoute.
    report({ ...(example("structure_merge_report") as Report), amount: REMOVING });
    expect(block()).toHaveTextContent("Montant de l’avenant : -250,00");
  });

  it("presents no amount when the report carries none [US-4940]", () => {
    // Variante : `structure_merge_report_refused`, refusé, dont le montant est nul.
    report({ ...(example("structure_merge_report_refused") as Report), amount: null });
    expect(screen.queryByRole("region", { name: "Montant de l’avenant" })).toBeNull();
  });
});
