// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";
import { entryReference } from "@/test/reference";

import { DenseGrid } from "./dense-grid";
import type { NodeList } from "./nodes";
import { nodeDependencies } from "./node-dependencies";
import { REMAINING_GRID, type RemainingNode } from "./remaining";
import { useStructureGestures } from "./structure-gestures";
import { LINES_FIRST } from "./structure-rules";
import { useStructureVersion } from "./structure-version";

// [US-4000]: « Dupliquer » is offered where the grid can write it — its paste and the structure it
// copies from exist. A grid whose scope says it duplicates but that has neither offers none, and
// leaves Ctrl+D to the browser.

vi.mock("@/api/server", () => ({ serverClient: () => undefined }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/remaining",
  useSearchParams: () => new URLSearchParams(),
}));

const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const nodes = example("nodes_estimate") as NodeList;
const LINE = 2;

/** A grid whose scope duplicates, its configuration with no paste and no structure copied. */
function Harness() {
  const account = useStructureVersion(STRUCTURE.structure_id, 1);
  const rows = nodes.items as unknown as RemainingNode[];
  const gestures = useStructureGestures<RemainingNode>(
    {
      structure: STRUCTURE,
      tasks: true,
      lines: true,
      entry: entryReference(),
      employed: [],
      rows,
      version: account.version,
      layout: LINES_FIRST,
      duplicates: true,
    },
    account,
    () => {
      throw new Error("nothing is written");
    },
  );
  return (
    <DenseGrid
      config={REMAINING_GRID}
      rows={rows}
      totals={nodes.totals}
      comparison={undefined}
      totalsCaption={() => ""}
      query={{ sort: undefined, search: undefined, size: undefined }}
      preferences={undefined}
      dependencies={nodeDependencies(STRUCTURE, rows)}
      foldScope={STRUCTURE.revision_id}
      undoable
      commands={gestures}
    />
  );
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});
afterEach(() => {
  vi.restoreAllMocks();
});

describe("the guard of « Dupliquer » by what the grid can write", () => {
  it("offers no « Dupliquer » in the menu and takes no Ctrl+D with neither a copy nor a paste [US-4000]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Harness />
      </NextIntlClientProvider>,
    );
    const cell = screen
      .getByRole("treegrid", { hidden: true })
      .querySelector<HTMLElement>(`td[data-row="${LINE.toString()}"][data-column="label"]`);
    if (cell === null) {
      throw new Error("no label cell");
    }
    fireEvent.contextMenu(cell, { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: /Dupliquer/ })).toBeNull();
    expect(fireEvent.keyDown(cell, { key: "d", ctrlKey: true })).toBe(true);
  });

  it("opens no menu with a separator first on a grid that copies and pastes nothing [WF-IHM-0050-A] [US-3970]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Harness />
      </NextIntlClientProvider>,
    );
    const cell = screen
      .getByRole("treegrid", { hidden: true })
      .querySelector<HTMLElement>(`td[data-row="${LINE.toString()}"][data-column="label"]`);
    if (cell === null) {
      throw new Error("no label cell");
    }
    fireEvent.contextMenu(cell, { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: /^(Copier|Coller)/ })).toBeNull();
    expect(menu.firstElementChild).not.toHaveAttribute("role", "separator");
  });
});
