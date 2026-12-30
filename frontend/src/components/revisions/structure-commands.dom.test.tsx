// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { refresh } from "next/cache";
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { findOffer } from "@/components/commands/offer";
import { listedStructure } from "@/components/context/structure";
import type { Revision } from "@/components/context/read-only";
import { GridReading, useGridReading } from "@/components/grid/grid-reading";
import type { GridNode, NodeList } from "@/components/grid/nodes";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { OwnEstimateEntry } from "./own-estimate-entry";
import { StructureCommands } from "./structure-commands";

// The server of Next, as far as these commands need it: the fake back behind serverClient, and the
// router that leads the screen.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));

const PATHNAME = "/projects/01926f3a-7c00-7000-8000-000000000001/revisions/r/planning";
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams("structure=01926f3a-7c00-7000-8000-000000000203"),
}));

type CostStructure = components["schemas"]["CostStructure"];
type Command = components["schemas"]["StructureCommand"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const DELETE = "DELETE /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}";
const REBASE_REPORT =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase";
const REBASE =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase";
const MERGE_REPORT =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/merge";

type Problem = components["schemas"]["Problem"];

/**
 * The refusal of a write sent with a counter gone stale, as an example of the contract gives it.
 */
function stale(name: string) {
  return { problem: { ...(example(name) as Problem), status: 412 as const } };
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The amendment of an example of the structures of a revision, as the screen reads it. */
function amendment(name: string): CostStructure {
  const found = (example(name) as CostStructure[]).find(
    (structure) => structure.kind === "amendment" && !structure.is_merged,
  );
  if (found === undefined) {
    throw new Error(`${name} lists no amendment not merged`);
  }
  return found;
}

/** The commands a structure lists available, as the grid screen reads them (`grid-screen.ts`). */
function listedAvailable(structure: CostStructure): Command[] {
  return structure.available_commands
    .filter((offer) => offer.is_available)
    .map(({ command }) => command);
}

/**
 * The commands of the amendment, as the screen of its grid offers them; under the screen that
 * updates it (`own-estimate-entry.tsx`), as the page of the planning mounts them, when `screened`;
 * `beside` them, what stands for the grid of the page.
 */
function commands(
  structure: CostStructure,
  available: readonly Command[],
  merge = true,
  screened = false,
  beside: ReactNode = null,
) {
  const revision = example("revision") as Revision;
  const head = (
    <StructureCommands
      structure={listedStructure(structure)}
      version={structure.lock_version}
      commands={new Set(available)}
      mergeOffer={merge ? findOffer(revision.available_commands, "merge_structure") : undefined}
      revision={{ projectId: PROJECT, revisionId: REVISION }}
    />
  );
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <TaskTracker>
        <GridReading>
          <main>
            {beside}
            {screened ? (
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
                {null}
              </OwnEstimateEntry>
            ) : (
              head
            )}
          </main>
        </GridReading>
      </TaskTracker>
    </NextIntlClientProvider>,
  );
}

/** A grid whose gesture reaches a version of the structure, its nodes alone read anew after it. */
function GestureOf({ structure, version }: { structure: CostStructure; version: number }) {
  const { items, totals } = example("nodes_amendment") as NodeList;
  const { rereads } = useGridReading<GridNode>(
    {
      id: "page",
      structure: {
        project_id: PROJECT,
        revision_id: REVISION,
        structure_id: structure.structure_id,
      },
      version: structure.lock_version,
      nodes: { items, totals },
      whole: false,
    },
    () => Promise.resolve({ kind: "done", data: { nodes: { items, totals }, scheduledAt: "" } }),
  );
  return <button onClick={() => rereads?.read(version)}>geste</button>;
}

beforeEach(() => {
  vi.mocked(refresh).mockClear();
  router.refresh.mockClear();
  router.replace.mockClear();
});

describe("the abandon of an amendment", () => {
  it("is offered where the structure lists `delete` available, and says on its help what it does [US-2640]", async () => {
    const structure = amendment("structures");
    commands(structure, ["edit_planning", "delete"]);
    const command = screen.getByRole("button", { name: "Abandonner l’avenant" });
    await userEvent.hover(command);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("non encore contractualisé");
  });

  it("is not offered where the structure does not list `delete` available [US-2640]", () => {
    commands(amendment("structures"), ["edit_planning"]);
    expect(screen.queryByRole("button", { name: "Abandonner l’avenant" })).toBeNull();
  });

  it("is not offered on a differential of a marked revision, which the example lists `delete` unavailable on [US-2640]", () => {
    const marked = amendment("structures_amendments");
    const listed = marked.available_commands.find((offer) => offer.command === "delete");
    expect(listed?.is_available).toBe(false);
    expect(listed?.missing_conditions).toContain("revision_draft");
    commands(marked, listedAvailable(marked));
    expect(screen.queryByRole("button", { name: "Abandonner l’avenant" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Mettre à jour l’avenant" })).toBeNull();
  });

  it("is not offered on a differential already merged, which lists no `delete` [US-2640]", () => {
    const merged = (example("structures_amendments") as CostStructure[]).find(
      (structure) => structure.kind === "amendment" && structure.is_merged,
    );
    if (merged === undefined) {
      throw new Error("structures_amendments lists no amendment merged");
    }
    expect(listedAvailable(merged)).not.toContain("delete");
    commands(merged, listedAvailable(merged));
    expect(screen.queryByRole("button", { name: "Abandonner l’avenant" })).toBeNull();
  });

  it("asks for a confirmation, sends the counter read, tells it done and leads back to the main structure [US-2640] [WF-IHM-0110-A]", async () => {
    const client = serve({ [DELETE]: { status: 204 } });
    const structure = amendment("structures");
    commands(structure, ["delete"]);
    await userEvent.click(screen.getByRole("button", { name: "Abandonner l’avenant" }));
    const form = screen.getByRole("form", { name: "Abandonner l’avenant" });
    expect(form).toHaveTextContent("irréversible");
    expect(client.calls).toHaveLength(0);
    await expectAccessible(form);
    await userEvent.click(within(form).getByRole("button", { name: /Confirmer l’abandon/ }));
    const call = client.calls.find((one) => one.route === DELETE);
    expect(call?.path).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/structures/${structure.structure_id}`,
    );
    expect(call?.query.get("lock_version")).toBe(String(structure.lock_version));
    await waitFor(() => {
      expect(router.replace).toHaveBeenCalledWith(PATHNAME);
    });
  });

  it("sends the counter a gesture of the grid reached, whose nodes alone were read anew, not the one of the page [US-5740]", async () => {
    const client = serve({ [DELETE]: { status: 204 } });
    const structure = amendment("structures");
    const version = structure.lock_version + 1;
    commands(
      structure,
      ["delete"],
      true,
      false,
      <GestureOf structure={structure} version={version} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "geste" }));
    await userEvent.click(screen.getByRole("button", { name: "Abandonner l’avenant" }));
    await userEvent.click(screen.getByRole("button", { name: /Confirmer l’abandon/ }));
    expect(client.calls.find((one) => one.route === DELETE)?.query.get("lock_version")).toBe(
      version.toString(),
    );
  });

  it("tells a counter gone stale (412) and leads nowhere, the screen to be read anew [US-2640] [WF-IHM-0110-A]", async () => {
    serve({ [DELETE]: stale("structure_delete_stale") });
    commands(amendment("structures"), ["delete"]);
    await userEvent.click(screen.getByRole("button", { name: "Abandonner l’avenant" }));
    await userEvent.click(screen.getByRole("button", { name: /Confirmer l’abandon/ }));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(router.replace).not.toHaveBeenCalled();
    // The notice offers to reload the screen, which reads the structure anew.
    expect(router.refresh).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });
});

describe("an amendment in arrears", () => {
  it("says it is late, offers its update, and the merge, which updates it first [US-2640] [US-4240]", () => {
    const late = amendment("structures_amendments");
    expect(late.is_up_to_date).toBe(false);
    commands(late, ["edit_planning", "rebase", "delete"]);
    expect(screen.getByRole("note")).toHaveTextContent("est à actualiser");
    expect(screen.getByRole("button", { name: "Mettre à jour l’avenant" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Contractualiser l’avenant" })).toBeVisible();
  });

  it("offers neither the update nor the merge to whoever may not update it, nor in a marked revision: it is read as it is, said to update [US-4240]", () => {
    const client = serve({});
    commands(amendment("structures_amendments"), ["edit_planning"]);
    expect(screen.getByRole("note")).toHaveTextContent("est à actualiser");
    expect(screen.queryByRole("button", { name: "Mettre à jour l’avenant" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Contractualiser l’avenant" })).toBeNull();
    expect(client.calls).toEqual([]);
  });

  it("offers the merge, and neither the note nor the update, on an amendment up to date [US-2640]", () => {
    const current = amendment("structures");
    expect(current.is_up_to_date).toBe(true);
    commands(current, ["edit_planning", "delete"]);
    expect(screen.queryByRole("note")).toBeNull();
    expect(screen.queryByRole("button", { name: "Mettre à jour l’avenant" })).toBeNull();
    expect(screen.getByRole("button", { name: "Contractualiser l’avenant" })).toBeVisible();
  });

  it("presents the report of the update — carried, kept with its fields — and confirms with the two counters read [US-2640]", async () => {
    const client = serve({
      [REBASE_REPORT]: "structure_rebase_report",
      [REBASE]: "structure_rebased",
    });
    const report = example("structure_rebase_report") as {
      main_structure_lock_version: number;
      structure_lock_version: number;
    };
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Mettre à jour l’avenant" }));
    const form = screen.getByRole("form", { name: "Mettre à jour l’avenant" });
    const counts = await within(form).findByRole("list", { name: "Écarts par changement" });
    expect(counts).toHaveTextContent("1 reportée comme ajout");
    expect(counts).toHaveTextContent("2 reportées comme modifications");
    expect(counts).toHaveTextContent("1 retirée par la mise à jour");
    expect(counts).toHaveTextContent("1 gardée par l’avenant");
    const received = within(form).getByRole("region", {
      name: "Reçu du projet, et qui entre dans l’avenant (4)",
    });
    expect(within(received).getByText("Réception provisoire sur site")).toBeVisible();
    // What the amendment keeps, with the field it keeps, by its two values [US-4980].
    const keeps = within(form).getByRole("region", {
      name: "Gardé par l’avenant contre le projet (1)",
    });
    expect(keeps).toHaveTextContent(
      "Vous avez changé cette valeur, le projet aussi : la vôtre est gardée.",
    );
    const kept = within(keeps).getByRole("row", { name: /Mise en service sur site/ });
    expect(kept).toHaveTextContent("120");
    expect(kept).toHaveTextContent("96");
    expect(within(form).queryByRole("alert")).toBeNull();
    await expectAccessible(form);

    await userEvent.click(within(form).getByRole("button", { name: "Confirmer la mise à jour" }));
    expect(client.calls.filter((call) => call.route === REBASE).map((call) => call.body)).toEqual([
      {
        confirmed: true,
        main_structure_lock_version: report.main_structure_lock_version,
        structure_lock_version: report.structure_lock_version,
      },
    ]);
    expect(await screen.findByText(/est à jour\./)).toBeVisible();
    // The grid is read anew with the screen: the server action refreshes the page.
    expect(refresh).toHaveBeenCalled();
  });

  it("refuses the confirmation while a motive of the report refuses the update, and sends nothing [US-2640]", async () => {
    const client = serve({ [REBASE_REPORT]: "structure_rebase_report_refused" });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Mettre à jour l’avenant" }));
    const form = screen.getByRole("form", { name: "Mettre à jour l’avenant" });
    expect(await within(form).findByRole("alert")).toHaveTextContent("motif refuse la mise à jour");
    const confirm = within(form).getByRole("button", { name: "Confirmer la mise à jour" });
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(confirm);
    expect(client.calls.filter((call) => call.route === REBASE)).toEqual([]);
  });

  it("offers to read the report anew when the confirmation went stale (412) [US-2640] [WF-IHM-0110-A]", async () => {
    const client = serve({
      [REBASE_REPORT]: ["structure_rebase_report", "structure_rebase_report"],
      [REBASE]: stale("structure_rebase_stale"),
    });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Mettre à jour l’avenant" }));
    const form = screen.getByRole("form", { name: "Mettre à jour l’avenant" });
    await within(form).findByRole("list", { name: "Écarts par changement" });
    await userEvent.click(within(form).getByRole("button", { name: "Confirmer la mise à jour" }));
    await userEvent.click(
      await within(form).findByRole("button", { name: "Relire le compte rendu" }),
    );
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === REBASE_REPORT)).toHaveLength(2);
    });
  });

  it("reads nothing before the merge is pressed [US-2640] [US-4240]", () => {
    const client = serve({ [MERGE_REPORT]: "structure_merge_report" });
    commands(amendment("structures_amendments"), ["rebase"]);
    expect(client.calls).toEqual([]);
  });
});

// No example of the contract reports the update of an amendment that signals nothing: the risk's
// stands for it, the front reading nothing of a report but whether it signals (`signals`).
const CLEAN = "structure_rebase_report_risk_clean";

describe("the contractualisation of an amendment in arrears", () => {
  it("applies first the update that signals nothing, says it, then presents the report of the merge [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({
      [REBASE_REPORT]: CLEAN,
      [REBASE]: "structure_rebased",
      [MERGE_REPORT]: "structure_merge_report",
    });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    expect(await within(form).findByRole("list", { name: "Écarts par objet" })).toBeVisible();
    expect(within(form).getByText(/il a été mis à jour d’office avant la fusion/)).toBeVisible();
    expect(client.calls.map((call) => call.route)).toEqual([REBASE_REPORT, REBASE, MERGE_REPORT]);
    // The request « Confirmer la mise à jour » sends, with the two counters read.
    const read = example(CLEAN) as {
      main_structure_lock_version: number;
      structure_lock_version: number;
    };
    expect(client.calls[1]?.body).toEqual({
      confirmed: true,
      main_structure_lock_version: read.main_structure_lock_version,
      structure_lock_version: read.structure_lock_version,
    });
    // The page is read anew, which says the amendment up to date.
    expect(refresh).toHaveBeenCalled();
    await expectAccessible(form);
  });

  it("does not go through when the update keeps a value: says it, presents the report of the update, and leaves the update offered [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({
      [REBASE_REPORT]: "structure_rebase_report",
      [MERGE_REPORT]: "structure_merge_report",
    });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "La contractualisation n’aboutit pas : le projet a changé depuis que vous avez préparé l’avenant « Avenant 2 — reprise des essais », et la mise à jour garde des valeurs que vous avez changées et que le projet a changées aussi",
    );
    expect(within(form).getByRole("list", { name: "Écarts par changement" })).toHaveTextContent(
      "1 gardée par l’avenant",
    );
    expect(client.calls.map((call) => call.route)).toEqual([REBASE_REPORT]);
    expect(within(form).queryByText("Lecture du compte rendu…")).toBeNull();
    await userEvent.type(within(form).getByRole("textbox", { name: "Nom de version" }), "V2");
    expect(within(form).getByRole("button", { name: "Confirmer la fusion" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(screen.getByRole("button", { name: "Mettre à jour l’avenant" })).toBeVisible();
    await expectAccessible(form);
  });

  it("presents the report of the update that keeps a value once, on the screen of the grid, to confirm, the form saying only that it does not go through [US-4240] [WF-REV-0110-A]", async () => {
    serve({
      [REBASE_REPORT]: "structure_rebase_report",
      [MERGE_REPORT]: "structure_merge_report",
    });
    commands(amendment("structures_amendments"), ["rebase"], true, true);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "La contractualisation n’aboutit pas",
    );
    const prompt = await screen.findByRole("region", { name: "Mise à jour de l’avenant" });
    expect(within(prompt).getByRole("list", { name: "Écarts par changement" })).toBeVisible();
    expect(screen.getAllByRole("list", { name: "Écarts par changement" })).toHaveLength(1);
    expect(
      within(prompt).getByRole("button", { name: "Confirmer la mise à jour de l’avenant" }),
    ).toBeVisible();
  });

  it("does not go through when the update is refused, and names its motives [US-4240] [WF-REV-0110-A]", async () => {
    const client = serve({ [REBASE_REPORT]: "structure_rebase_report_refused" });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    const alerts = await within(form).findAllByRole("alert");
    expect(alerts[0]).toHaveTextContent("La contractualisation n’aboutit pas");
    expect(alerts[0]).toHaveTextContent("est refusée");
    expect(alerts[1]).toHaveTextContent("motif refuse la mise à jour");
    expect(client.calls.map((call) => call.route)).toEqual([REBASE_REPORT]);
  });

  it("reads the report of the merge when the amendment was updated already elsewhere [US-4240]", async () => {
    const client = serve({
      [REBASE_REPORT]: {
        problem: {
          ...(example("structure_rebase_up_to_date_refused") as Problem),
          status: 409 as const,
        },
      },
      [MERGE_REPORT]: "structure_merge_report",
    });
    commands(amendment("structures_amendments"), ["rebase"]);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    expect(await within(form).findByRole("list", { name: "Écarts par objet" })).toBeVisible();
    expect(client.calls.map((call) => call.route)).toEqual([REBASE_REPORT, MERGE_REPORT]);
    expect(within(form).queryByRole("alert")).toBeNull();
  });

  it("updates nothing before the merge of an amendment up to date [US-4240]", async () => {
    const client = serve({ [MERGE_REPORT]: "structure_merge_report" });
    commands(amendment("structures"), ["edit_planning", "delete"]);
    await userEvent.click(screen.getByRole("button", { name: "Contractualiser l’avenant" }));
    const form = screen.getByRole("form", { name: "Contractualiser l’avenant" });
    await within(form).findByRole("list", { name: "Écarts par objet" });
    expect(client.calls.map((call) => call.route)).toEqual([MERGE_REPORT]);
  });
});

/** The own estimate of a risk of an example of the structures of a revision. */
function ownEstimate(name: string, id: string): CostStructure {
  const found = (example(name) as CostStructure[]).find((structure) =>
    structure.structure_id.endsWith(id),
  );
  if (found === undefined) {
    throw new Error(`${name} lists no structure ${id}`);
  }
  return found;
}

describe("the own estimate of a risk in arrears", () => {
  it("is named, says it is late and offers its update, without the merge or the abandon of an amendment [US-3140] [WF-IHM-0020-A]", () => {
    // The marking prunes every own estimate, so `structures` lists 206 pruned; the example of the
    // structures before the marking lists it entire and late, its update offered (US-4890).
    const late = ownEstimate("structures_own_estimate_late", "206");
    expect(late.kind).toBe("risk");
    expect(late.is_up_to_date).toBe(false);
    commands(late, listedAvailable(late));
    expect(screen.getByRole("note")).toHaveTextContent(
      "le chiffrage du risque « Indisponibilité de l'automaticien » est à actualiser",
    );
    expect(
      screen.getByRole("button", { name: "Mettre à jour le chiffrage du risque" }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: "Contractualiser l’avenant" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Abandonner l’avenant" })).toBeNull();
  });

  it("says nothing on an own estimate up to date, and offers no update [US-3140]", () => {
    const current = ownEstimate("structures", "204");
    commands(current, listedAvailable(current));
    expect(screen.queryByRole("note")).toBeNull();
    expect(
      screen.queryByRole("button", { name: "Mettre à jour le chiffrage du risque" }),
    ).toBeNull();
  });

  it("presents the report with the severity and the provision it recomputes, and confirms with the counters read [US-3140] [WF-RIS-0070-A]", async () => {
    const client = serve({
      [REBASE_REPORT]: "structure_rebase_report_risk",
      [REBASE]: "structure_rebased_risk",
    });
    commands(ownEstimate("structures", "206"), ["rebase"]);
    await userEvent.click(
      screen.getByRole("button", { name: "Mettre à jour le chiffrage du risque" }),
    );
    const form = screen.getByRole("form", { name: "Mettre à jour le chiffrage du risque" });
    const recomputed = await within(form).findByRole("list", {
      name: "Gravité et provision recalculées",
    });
    expect(recomputed).toHaveTextContent("1 249 880,00");
    expect(recomputed).toHaveTextContent("499 952,00");
    await userEvent.click(within(form).getByRole("button", { name: "Confirmer la mise à jour" }));
    await waitFor(() => {
      expect(client.calls.some((call) => call.route === REBASE)).toBe(true);
    });
    expect(
      await screen.findByText(/« Indisponibilité de l'automaticien » est à jour\./),
    ).toBeVisible();
  });

  it("is not offered in a marked revision, where the example lists `rebase` unavailable [US-3140]", () => {
    const marked = ownEstimate("structures_amendments", "214");
    commands(marked, listedAvailable(marked));
    expect(
      screen.queryByRole("button", { name: "Mettre à jour le chiffrage du risque" }),
    ).toBeNull();
  });
});
