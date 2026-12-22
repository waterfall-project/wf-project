// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
} from "@/test/fixtures";
import {
  APPLY,
  BLOCK,
  bodies,
  cell,
  copied,
  FIRST,
  labels,
  pasteOn,
  PREVIEW,
  READ,
  renderGrid,
  ROW,
  UNKNOWN,
} from "@/test/paste-grid";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

type Problem = components["schemas"]["Problem"];

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

/**
 * Serve the fake back — by default the block whose second row names an unknown category, and its
 * confirmation, which writes the other two (`paste_applied_partial`) —, and give it back.
 */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(
    {
      [PREVIEW]: "paste_plan_unknown_category",
      [APPLY]: "paste_applied_partial",
      ...answers,
    },
    timing,
  );
  server.client = client;
  return client;
}

/** Paste a block on the label of the row 4, and confirm its plan once the server answered it. */
async function pasteAndApply(block: readonly (readonly string[])[]): Promise<void> {
  await pasteOn(cell(FIRST, "label"), copied(block));
  const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
  await userEvent.click(
    await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
  );
  await vi.waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
  });
}

/** The notice of a paste applied that did not write every row. */
function told(): HTMLElement {
  const notice = screen
    .getAllByRole("alert")
    .find((alert) => alert.textContent.startsWith("Collage appliqué"));
  if (notice === undefined) {
    throw new Error("no notice of a paste applied");
  }
  return notice;
}

/** The rows a paste applied did not write, in their region, out of the notice (#765). */
function refusals(): HTMLElement {
  return screen.getByRole("region", { name: "Lignes refusées par le collage" });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  window.sessionStorage.clear();
  router.refresh.mockClear();
});

describe("a paste applied", () => {
  it("whose cell names an unknown category writes the other rows once confirmed, and not that one, which it tells [WF-IHM-0050-A]", async () => {
    // Confirmé, il écrit les autres lignes et non celle-ci.
    const client = serve();
    renderGrid();
    await pasteAndApply(UNKNOWN);
    expect(bodies(client, APPLY)).toEqual([
      { paste_id: "01926f3a-7c00-7000-8000-000000000992", confirmed: true, lock_version: 1 },
    ]);
    // The first and the third rows written, the second as it was read.
    expect(labels()).toEqual([
      "Heures de câblage et repérage",
      "Heures de mise en service",
      "Matériel de câblage",
    ]);
    expect(cell(FIRST + 2, "quantity")).toHaveTextContent("24");
    // Where the block was pasted from, what was written, and the row the server did not write,
    // with its reason and its cells.
    expect(told()).toHaveTextContent(
      new RegExp(
        `^Collage appliqué à partir de la ligne ${ROW.toString()}, colonne « Libellé » : 2 lignes ont été écrites\\.1 ligne est refusée, listée ci-dessous\\.$`,
      ),
    );
    expect(within(refusals()).getByRole("listitem")).toHaveTextContent(
      "Ligne 2 du bloc — Catégorie de coût inconnue.",
    );
    expect(within(refusals()).getByText("Essais")).toBeVisible();
  });

  it("is told until dismissed, the focus given back to the cell pasted on", async () => {
    serve();
    renderGrid();
    await pasteAndApply(UNKNOWN);
    await userEvent.click(screen.getByRole("button", { name: "Fermer l’avis" }));
    expect(screen.queryByRole("alert")).toBeNull();
    await vi.waitFor(() => {
      expect(cell(FIRST, "label")).toHaveFocus();
    });
  });

  it("is no longer told once another block is pasted", async () => {
    serve({ [PREVIEW]: ["paste_plan_unknown_category", "paste_plan"] });
    renderGrid();
    await pasteAndApply(UNKNOWN);
    expect(told()).toBeVisible();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("3 lignes seront écrites.");
    expect(screen.queryByText(/^Collage appliqué/)).toBeNull();
  });

  it("tells a row the confirmation refuses for a category deactivated since the preview, read from what it answers [WF-IHM-0050-A]", async () => {
    // The server judges the accepted rows again at the confirmation, the reference data having no
    // counter (`paste_applied_rejudged`): the plan refuses none (`paste_plan`), the confirmation
    // refuses the second row, which the preview accepted. The refusal is told as it is answered,
    // never from the plan.
    serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied_rejudged" });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("Aucune ligne n’est refusée.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(told()).toHaveTextContent("2 lignes ont été écrites.");
    expect(within(refusals()).getByRole("listitem")).toHaveTextContent(
      "Ligne 2 du bloc — Cet élément du référentiel est désactivé.",
    );
    expect(within(refusals()).getByText("Mise en service")).toBeVisible();
  });

  it("counts once the row the preview refuses and the confirmation refuses again, on a partial plan [WF-IHM-0050-A] [#5708]", async () => {
    // The plan refuses the second row (`paste_plan_unknown_category`: two rows accepted) and the
    // confirmation judges it again, refused once more (`paste_applied_rejudged`): the rows written
    // are the two the plan accepted, not those less a refusal that was never among them.
    serve({ [PREVIEW]: "paste_plan_unknown_category", [APPLY]: "paste_applied_rejudged" });
    renderGrid();
    await pasteAndApply(UNKNOWN);
    expect(told()).toHaveTextContent("2 lignes ont été écrites.");
    expect(within(refusals()).getAllByRole("listitem")).toHaveLength(1);
  });

  it("refused for a structure changed since its preview offers to read it anew, the grid left as it was", async () => {
    serve({ [APPLY]: { problem: example("paste_stale") as Problem & { status: 412 } } });
    renderGrid();
    await pasteAndApply(UNKNOWN);
    const refusal = screen.getByRole("alert");
    expect(refusal).toHaveTextContent(/modifié cette donnée/);
    expect(labels()).toEqual(READ);
    await userEvent.click(within(refusal).getByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
  });
});
