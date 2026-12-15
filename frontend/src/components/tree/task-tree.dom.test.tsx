// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { NodeList } from "@/components/grid/nodes";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { hangTree } from "./summaries";
import { TaskTree } from "./task-tree";

// The summaries of the core of the witness, as the server renders them down to a level
// (`summaries_only`, `max_level`): the tree itself keeps nothing aside (#496).
const core = (example("nodes_core") as NodeList).items.filter(
  (node) => node.task?.is_summary === true,
);
const PROJECT = "Modernisation du poste de commande";

/** Render the tree of the core at a depth. */
function renderTree(depth = 2) {
  return render(
    <TaskTree
      name="Arborescence"
      project={PROJECT}
      nodes={hangTree(core.filter((node) => node.level <= depth))}
    />,
  );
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
      await userEvent.tab();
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
      await userEvent.click(within(item(/^8 Poste/)).getByText("Poste de commande"));
      expect(scroll.mock.contexts).toContain(item(/^8 Poste/).firstElementChild);
    } finally {
      scroll.mockRestore();
    }
  });

  it("is one stop of the tabulation, whose arrows go through the items as in any tree, and change nothing", async () => {
    renderTree();
    await userEvent.tab();
    const root = screen.getAllByRole("treeitem")[0];
    expect(root).toHaveFocus();
    expect(root).toHaveAttribute("aria-selected", "true");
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
    render(<TaskTree name="Arborescence" project={PROJECT} nodes={[]} />);
    expect(screen.getAllByRole("treeitem")).toHaveLength(1);
    expect(screen.queryByRole("group")).toBeNull();
  });

  it("is accessible", async () => {
    const { container } = renderTree(1);
    await expectAccessible(container);
  });
});
