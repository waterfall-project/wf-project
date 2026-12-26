// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Colors } from "@/components/colours/colours";
import type { NodeList } from "@/components/grid/nodes";
import { WRITE_DELAY } from "@/components/grid/settings";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { hangTree } from "./summaries";
import { TaskTree } from "./task-tree";

// The summaries of the core of the witness, as the server renders them down to a level
// (`summaries_only`, `max_level`): the tree itself keeps nothing aside (#496).
const core = (example("nodes_core") as NodeList).items.filter(
  (node) => node.task?.is_summary === true,
);
const PROJECT = "Modernisation du poste de commande";
const PROJECT_ID = "01926f3a-7c00-7000-8000-000000000001";

// The server of Next, as far as the tree needs it: the preferences it records.
const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// The router of Next, which a notice asks to read the page anew after a write that may be done.
const router = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
}));

beforeEach(() => {
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_task_tree_colors" });
});

afterEach(() => {
  vi.restoreAllMocks();
});

/** The tree of the core at a depth, the colours the account kept given. */
function treeOf(depth = 2, colors?: Colors, nodes = core) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TaskTree
        name="Arborescence"
        project={PROJECT}
        projectId={PROJECT_ID}
        nodes={hangTree(nodes.filter((node) => node.level <= depth))}
        colors={colors}
        readAt={Date.now()}
      />
    </NextIntlClientProvider>
  );
}

/** Render the tree of the core at a depth, the colours the account kept given. */
function renderTree(depth = 2, colors?: Colors) {
  return render(treeOf(depth, colors));
}

/** An item of the tree, by the start of its name. */
function item(name: RegExp): HTMLElement {
  return screen.getByRole("treeitem", { name });
}

describe("the task tree drawn", () => {
  it("is a tree under the root of the project: the first level side by side, the next under its parent [WF-PLA-0110-A]", () => {
    renderTree();
    const tree = screen.getByRole("tree", { name: "Arborescence" });
    const root = within(tree).getAllByRole("treeitem")[0];
    expect(root).toHaveAttribute("aria-level", "1");
    expect(root?.textContent).toMatch(new RegExp(`^${PROJECT}`));
    const lot = item(/^8 Poste de commande/);
    expect(lot).toHaveAttribute("aria-level", "2");
    expect(lot).toHaveAttribute("aria-expanded", "true");
    expect(within(lot).getByRole("treeitem")).toHaveAttribute("aria-level", "3");
    expect(item(/^1 Études/)).not.toHaveAttribute("aria-expanded");
    // The first level is laid side by side, the deeper ones down.
    expect(lot.parentElement).toHaveClass("flex");
    expect(within(lot).getByRole("group")).not.toHaveClass("flex");
  });

  it("centres the root over a first level that never wraps, and joins the levels by strokes [WF-PLA-0120-A]", () => {
    renderTree();
    const root = item(new RegExp(`^${PROJECT}`));
    expect(root).toHaveClass("items-center");
    const row = within(root).getAllByRole("group").at(0) ?? root;
    expect(row).toHaveClass("flex-nowrap");
    expect(row).not.toHaveClass("flex-wrap");
    // The link from the root to the row, and the elbow to a deeper box, are CSS strokes.
    expect(row.className).toContain("before:border-l");
    expect(item(/^14 Retard de livraison/).className).toContain("before:border-b");
    // The horizontal stroke over the first level, and the trunk down a deeper one.
    expect(item(/^1 Études/).className).toContain("after:border-t");
    expect(item(/^14 Retard de livraison/).className).toContain("after:border-l");
    // The group of children starts right under the box of its parent, no gap between them.
    expect(within(item(/^8 Poste/)).getByRole("group").className).not.toMatch(/(^| )mt-/);
  });

  it("scrolls horizontally in its frame, and brings the task that takes the focus into view [WF-PLA-0120-A]", async () => {
    renderTree();
    const tree = screen.getByRole("tree", { name: "Arborescence" });
    expect(tree).toHaveClass("overflow-auto");
    const scroll = vi
      .spyOn(Element.prototype, "scrollIntoView")
      .mockImplementation(() => undefined);
    try {
      screen.getAllByRole("treeitem")[0]?.focus();
      await userEvent.keyboard("{ArrowRight}");
      expect(scroll.mock.contexts).toContain(item(/^1 Études/).firstElementChild);
    } finally {
      scroll.mockRestore();
    }
  });

  it("brings into view the task that takes the focus by a click [WF-PLA-0120-A]", async () => {
    renderTree();
    const scroll = vi
      .spyOn(Element.prototype, "scrollIntoView")
      .mockImplementation(() => undefined);
    try {
      await userEvent.click(box(/^8 Poste/));
      expect(scroll.mock.contexts).toContain(item(/^8 Poste/).firstElementChild);
    } finally {
      scroll.mockRestore();
    }
  });

  it("is one stop of the tabulation, whose arrows go through the items as in any tree, and change nothing", async () => {
    renderTree();
    // The command « Couleur », above the tree, then the tree.
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Couleur" })).toHaveFocus();
    await userEvent.tab();
    const root = screen.getAllByRole("treeitem")[0];
    expect(root).toHaveFocus();
    // The focus is on the active item; the selection is another matter, and holds nothing yet.
    expect(root).toHaveAttribute("aria-selected", "false");
    await userEvent.keyboard("{ArrowRight}");
    expect(item(/^1 Études/)).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}");
    expect(item(/^8 Poste/)).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(item(/^14 Retard de livraison/)).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(item(/^8 Poste/)).toHaveFocus();
    await userEvent.keyboard("{End}");
    expect(item(/^19 Installation/)).toHaveFocus();
    await userEvent.keyboard("{ArrowUp}");
    expect(item(/^14 Retard de livraison/)).toHaveFocus();
    await userEvent.keyboard("{Home}");
    expect(root).toHaveFocus();
    // Only one item is in the tabulation; no key opens an entry.
    await userEvent.keyboard("{Enter}x");
    expect(screen.getAllByRole("treeitem").filter((each) => each.tabIndex === 0)).toEqual([root]);
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("is the root alone for a plan without a summary", () => {
    render(treeOf(2, undefined, []));
    expect(screen.getAllByRole("treeitem")).toHaveLength(1);
    expect(screen.queryByRole("group")).toBeNull();
  });

  it("is accessible", async () => {
    const { container } = renderTree(1);
    await expectAccessible(container);
  });
});

/** The lineage of a summary of the core, by its number in the plan: the key of its colour. */
function lineage(row: number): string {
  return core.find((node) => node.row_number === row)?.lineage_id ?? "";
}

/** What the tree recorded of the tree of its project, in the order it recorded it. */
function recorded(): unknown[] {
  return (server.client?.calls ?? [])
    .filter((call) => call.route === "PATCH /me/preferences")
    .map(
      (call) => (call.body as { task_trees?: Record<string, unknown> }).task_trees?.[PROJECT_ID],
    );
}

/** The box of an item, which bears its colour. */
function box(name: RegExp): HTMLElement {
  const found = item(name).firstElementChild;
  if (!(found instanceof HTMLElement)) {
    throw new Error("an item without its box");
  }
  return found;
}

/** Open the colour picker over the selection, choose a hue of the palette, and close it. */
async function colour(user: ReturnType<typeof userEvent.setup>, hue: string) {
  await user.click(screen.getByRole("button", { name: "Couleur" }));
  await user.click(await screen.findByRole("radio", { name: hue }));
  await user.keyboard("{Escape}");
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
}

const NAVY = "#1e3a8a";
const SAND = "#d6b98c";
const GREEN = "#16a34a";

describe("the selection of the tasks of the tree [US-4630]", () => {
  it("selects a task by a click, adds or removes one by Ctrl and a click, and says it to a reader of the screen", async () => {
    const user = userEvent.setup();
    renderTree();
    expect(screen.getByRole("tree")).toHaveAttribute("aria-multiselectable", "true");
    await user.click(box(/^8 Poste/));
    expect(item(/^8 Poste/)).toHaveAttribute("aria-selected", "true");
    expect(item(/^1 Études/)).toHaveAttribute("aria-selected", "false");
    expect(screen.getByRole("status")).toHaveTextContent("1 élément sélectionné.");
    await user.keyboard("{Control>}");
    await user.click(box(/^1 Études/));
    await user.click(box(/^14 Retard/));
    await user.keyboard("{/Control}");
    expect(
      screen.getAllByRole("treeitem", { selected: true }).map((each) => each.dataset.item),
    ).toEqual([lineage(1), lineage(8), lineage(14)]);
    // A plain click replaces the selection.
    await user.click(box(/^1 Études/));
    expect(screen.getAllByRole("treeitem", { selected: true })).toEqual([item(/^1 Études/)]);
  });

  it("leaves the selection and the focus as they are by a click on the empty frame, outside any box", async () => {
    const user = userEvent.setup();
    renderTree();
    await user.click(box(/^8 Poste/));
    const root = screen.getAllByRole("treeitem")[0];
    if (root === undefined) {
      throw new Error("a tree has its root");
    }
    const focused = document.activeElement;
    fireEvent.click(root);
    expect(screen.getAllByRole("treeitem", { selected: true })).toEqual([item(/^8 Poste/)]);
    expect(document.activeElement).toBe(focused);
  });

  it("drops from the selection the tasks no longer drawn when the level changes, and counts only those drawn", async () => {
    const user = userEvent.setup();
    const { rerender } = renderTree(2);
    await user.click(box(/^14 Retard/));
    rerender(treeOf(1));
    await user.keyboard("{Control>}");
    await user.click(box(/^1 Études/));
    await user.keyboard("{/Control}");
    expect(screen.getByRole("status")).toHaveTextContent("1 élément sélectionné.");
    rerender(treeOf(2));
    expect(screen.getAllByRole("treeitem", { selected: true })).toEqual([item(/^1 Études/)]);
  });

  it("extends the selection from its anchor by Shift and a click, or Shift and an arrow", async () => {
    const user = userEvent.setup();
    renderTree();
    await user.click(box(/^1 Études/));
    await user.keyboard("{Shift>}");
    await user.click(box(/^14 Retard/));
    await user.keyboard("{/Shift}");
    expect(screen.getAllByRole("treeitem", { selected: true })).toEqual([
      item(/^1 Études/),
      item(/^8 Poste/),
      item(/^14 Retard/),
    ]);
    // From the same anchor, Shift and the up arrow takes the selection back one task.
    await user.keyboard("{Shift>}{ArrowUp}{/Shift}");
    expect(item(/^8 Poste/)).toHaveFocus();
    expect(screen.getAllByRole("treeitem", { selected: true })).toEqual([
      item(/^1 Études/),
      item(/^8 Poste/),
    ]);
  });

  it("adds the active task by Space and takes it out again, the project as a task", async () => {
    const user = userEvent.setup();
    renderTree();
    screen.getAllByRole("treeitem")[0]?.focus();
    await user.keyboard(" ");
    const root = screen.getAllByRole("treeitem")[0];
    expect(root).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{ArrowRight} ");
    expect(item(/^1 Études/)).toHaveAttribute("aria-selected", "true");
    expect(root).toHaveAttribute("aria-selected", "true");
    await user.keyboard(" ");
    expect(item(/^1 Études/)).toHaveAttribute("aria-selected", "false");
    // Space with Ctrl selects nothing.
    fireEvent.keyDown(item(/^1 Études/), { key: " ", ctrlKey: true });
    expect(item(/^1 Études/)).toHaveAttribute("aria-selected", "false");
  });

  it("shows the selection without the colour alone: a check before the label, on a coloured task too [WF-IHM-0070-A]", async () => {
    const user = userEvent.setup();
    renderTree(2, { [lineage(8)]: NAVY });
    expect(box(/^8 Poste/).querySelector("svg")).toBeNull();
    await user.click(box(/^8 Poste/));
    expect(box(/^8 Poste/).querySelector("svg")).not.toBeNull();
    expect(box(/^8 Poste/)).toHaveClass("outline-primary");
    expect(box(/^1 Études/).querySelector("svg")).toBeNull();
  });

  it("names the keys that select on the tree itself", () => {
    renderTree();
    expect(screen.getByRole("tree")).toHaveAttribute(
      "aria-keyshortcuts",
      "Space Shift+ArrowUp Shift+ArrowDown",
    );
  });
});

/** A lineage no revision of the project holds any more. */
const GONE = "01926f3a-7c00-7000-8000-00000000ffff";

/** Two hundred colours kept, the most a tree keeps, that of a task gone among them. */
const TWO_HUNDRED: Colors = {
  [GONE]: NAVY,
  ...Object.fromEntries(
    Array.from({ length: 199 }, (_, n) => [
      `01926f3a-7c00-7000-8000-${String(n + 1).padStart(12, "0")}`,
      NAVY,
    ]),
  ),
};

/** The colours the account keeps of the tree in the answer of the fake client to a write. */
const ANSWERED: Colors =
  (example("preferences_task_tree_colors") as components["schemas"]["DisplayPreferences"])
    .task_trees?.[PROJECT_ID]?.colors ?? {};

describe("the colours of the tasks of the tree [US-4630]", () => {
  it("offers no colour without a selection, and says what it lacks (WF-IHM-0090)", () => {
    renderTree();
    const command = screen.getByRole("button", { name: "Couleur" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(/Aucune tâche n’est sélectionnée/);
  });

  it("gives the tasks selected and the project a colour in one gesture, kept by lineage under the project after a pause [WF-PLA-0110-A]", async () => {
    // The Vérif: the colour given to a task of the tree « se retrouve d'une session à l'autre et
    // dans la révision suivante ».
    const user = userEvent.setup();
    renderTree();
    screen.getAllByRole("treeitem")[0]?.focus();
    await user.keyboard(" ");
    await user.keyboard("{Control>}");
    await user.click(box(/^1 Études/));
    await user.click(box(/^8 Poste/));
    await user.keyboard("{/Control}");
    await colour(user, "Bleu marine");
    for (const each of [new RegExp(`^${PROJECT}`), /^1 Études/, /^8 Poste/]) {
      expect(box(each)).toHaveStyle({ backgroundColor: NAVY, color: "#ffffff" });
    }
    expect(box(/^14 Retard/).style.backgroundColor).toBe("");
    expect(screen.getByRole("status")).toHaveTextContent("3 éléments ont pris cette couleur.");
    await waitFor(
      () => {
        expect(recorded()).toEqual([
          { colors: { project: NAVY, [lineage(1)]: NAVY, [lineage(8)]: NAVY } },
        ]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("shows the colours kept, ignores one kept for a task that no longer is, and keeps those of the tasks under the depth shown [WF-PLA-0110-A]", async () => {
    const user = userEvent.setup();
    renderTree(1, { [lineage(1)]: SAND, [lineage(14)]: GREEN, [GONE]: NAVY, [lineage(8)]: "x" });
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: SAND, color: "#000000" });
    // « Poste de commande » kept no colour of the contract: the default one.
    expect(box(/^8 Poste/).style.backgroundColor).toBe("");
    await user.click(box(/^19 Installation/));
    await colour(user, "Bleu marine");
    await waitFor(
      () => {
        expect(recorded()).toEqual([
          {
            colors: {
              [lineage(1)]: SAND,
              [lineage(14)]: GREEN,
              [GONE]: NAVY,
              [lineage(19)]: NAVY,
            },
          },
        ]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("keeps the label legible on a dark colour and on a light one: white ink, then black, the number too", () => {
    // The Vérif: the label of a coloured task « reste lisible », its ink following from the colour.
    renderTree(2, { [lineage(1)]: NAVY, [lineage(8)]: SAND });
    expect(box(/^1 Études/)).toHaveStyle({ color: "#ffffff" });
    expect(box(/^8 Poste/)).toHaveStyle({ color: "#000000" });
    // The number takes the ink of the box, not the muted one of the charter.
    expect(within(box(/^1 Études/)).getByText("1")).not.toHaveClass("text-muted-foreground");
    expect(within(box(/^14 Retard/)).getByText("14")).toHaveClass("text-muted-foreground");
  });

  it.each([
    ["light", "#f5e6c8", "#000000"],
    ["dark", "#101a33", "#ffffff"],
  ])(
    "reads a free %s colour typed in the hexadecimal field in the ink that suits it [WF-PLA-0110-A]",
    async (_, hex, ink) => {
      const user = userEvent.setup();
      renderTree();
      await user.click(box(/^1 Études/));
      await user.click(screen.getByRole("button", { name: "Couleur" }));
      const field = await screen.findByRole("textbox");
      await user.clear(field);
      await user.type(field, `${hex}{Enter}`);
      await user.keyboard("{Escape}");
      expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: hex, color: ink });
    },
  );

  it("takes the colour away by « Couleur par défaut », and gives the tree back its default when none is left", async () => {
    const user = userEvent.setup();
    renderTree(2, { [lineage(1)]: NAVY });
    await user.click(box(/^1 Études/));
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("button", { name: "Couleur par défaut" }));
    await user.keyboard("{Escape}");
    expect(box(/^1 Études/).style.backgroundColor).toBe("");
    expect(screen.getByRole("status")).toHaveTextContent(
      "1 élément a repris la couleur par défaut.",
    );
    await waitFor(
      () => {
        expect(recorded()).toEqual([null]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("writes a two hundred and first coloured task, and takes the colours the service answers it keeps, from which the next gesture starts [US-5500]", async () => {
    const user = userEvent.setup();
    renderTree(2, TWO_HUNDRED);
    await user.click(box(/^19 Installation/));
    await colour(user, "Vert");
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ colors: { ...TWO_HUNDRED, [lineage(19)]: GREEN } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    // The answer is the example of the contract: the colours it keeps are those the tree shows.
    await waitFor(() => {
      expect(box(/^8 Poste/)).toHaveStyle({ backgroundColor: ANSWERED[lineage(8)] });
    });
    expect(screen.queryByRole("alert")).toBeNull();
    await user.click(box(/^14 Retard/));
    await colour(user, "Bleu marine");
    await waitFor(
      () => {
        expect(recorded().slice(1)).toEqual([{ colors: { ...ANSWERED, [lineage(14)]: NAVY } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("says how many colours a tree keeps when the service refuses one more, goes back to those accepted, and no longer says it given [US-5500]", async () => {
    const user = userEvent.setup();
    server.client = fakeClient({
      "PATCH /me/preferences": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            {
              pointer: `/task_trees/${PROJECT_ID}/colors`,
              code: "VALUE_TOO_LONG",
              params: { max_length: 200 },
            },
          ],
        },
      },
    });
    renderTree(2, { ...TWO_HUNDRED, [lineage(8)]: SAND });
    await user.click(box(/^1 Études/));
    await colour(user, "Vert");
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: GREEN });
    expect(screen.getByRole("status")).toHaveTextContent("1 élément a pris cette couleur.");
    expect(await screen.findByRole("alert", {}, { timeout: WRITE_DELAY * 4 })).toHaveTextContent(
      "Une arborescence garde la couleur de 200 tâches au plus : les dernières couleurs données " +
        "n’ont pas été gardées.",
    );
    expect(box(/^1 Études/).style.backgroundColor).toBe("");
    expect(box(/^8 Poste/)).toHaveStyle({ backgroundColor: SAND });
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
  });

  it("keeps saying a colour given, and shows it, when its write is lost once it left: it may have been done [US-5500]", async () => {
    const user = userEvent.setup();
    // The connection is lost once the request left, as undici says it: the client marks it sent.
    const cause = Object.assign(new Error("socket"), { code: "UND_ERR_SOCKET" });
    server.client = Object.assign(
      createApiClient({
        address: "http://fake.invalid",
        fetch: () => Promise.reject(new TypeError("fetch failed", { cause })),
      }),
      { calls: [] },
    );
    renderTree();
    await user.click(box(/^1 Études/));
    await colour(user, "Vert");
    await screen.findByRole("alert", {}, { timeout: WRITE_DELAY * 4 });
    // The write is told as one that may have been done, not as a refusal.
    expect(router.refresh).toHaveBeenCalled();
    expect(screen.getByText("1 élément a pris cette couleur.")).toBeInTheDocument();
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: GREEN });
  });

  it("keeps saying the selection made since, when the colour given before is refused [US-5500]", async () => {
    const user = userEvent.setup();
    server.client = fakeClient({
      "PATCH /me/preferences": { problem: { code: "VALIDATION_FAILED", status: 422 } },
    });
    renderTree();
    await user.click(box(/^1 Études/));
    await colour(user, "Vert");
    await user.click(box(/^8 Poste/));
    await screen.findByRole("alert", {}, { timeout: WRITE_DELAY * 4 });
    expect(screen.getByRole("status")).toHaveTextContent("1 élément sélectionné.");
  });

  it("says a refusal of the service, and the colour refused leaves the screen", async () => {
    const user = userEvent.setup();
    server.client = fakeClient({
      "PATCH /me/preferences": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            {
              pointer: `/task_trees/${PROJECT_ID}/colors/${lineage(1)}`,
              code: "VALIDATION_FAILED",
            },
          ],
        },
      },
    });
    renderTree();
    await user.click(box(/^1 Études/));
    await colour(user, "Vert");
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: GREEN });
    expect(await screen.findByRole("alert", {}, { timeout: WRITE_DELAY * 4 })).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    await waitFor(() => {
      expect(box(/^1 Études/).style.backgroundColor).toBe("");
    });
  });

  it("is accessible with tasks selected and coloured", async () => {
    const user = userEvent.setup();
    const { container } = renderTree(1, { [lineage(1)]: NAVY, project: SAND });
    await user.click(box(/^1 Études/));
    await expectAccessible(container);
  });
});

describe("the tree of a page read anew [US-4820]", () => {
  it("takes the colours the page brings, without being mounted again [US-4820]", () => {
    const view = renderTree(2, { [lineage(1)]: SAND });
    const tree = screen.getByRole("tree", { name: "Arborescence" });
    view.rerender(treeOf(2, { [lineage(1)]: NAVY }));
    expect(screen.getByRole("tree", { name: "Arborescence" })).toBe(tree);
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: NAVY });
    view.rerender(treeOf(2));
    expect(box(/^1 Études/).style.backgroundColor).toBe("");
  });

  it("keeps a colour not yet written over the page read anew [US-4820]", async () => {
    const user = userEvent.setup();
    const view = renderTree(2, { [lineage(1)]: SAND });
    await user.click(box(/^1 Études/));
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("radio", { name: "Rouge" }));
    await user.keyboard("{Escape}");
    expect(recorded()).toEqual([]);
    view.rerender(treeOf(2, { [lineage(1)]: NAVY }));
    expect(box(/^1 Études/)).toHaveStyle({ backgroundColor: "#dc2626" });
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ colors: { [lineage(1)]: "#dc2626" } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });
});
