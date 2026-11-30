// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ComponentProps, useState } from "react";
import { describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { LineEntry } from "@/components/grid/structure-rules";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { EntryPicker, filteredNodes } from "./entry-picker";

type CostType = components["schemas"]["CostType"];
type CostCategory = components["schemas"]["CostCategory"];
type ResourceRole = components["schemas"]["ResourceRole"];
type OrgNode = components["schemas"]["OrgNode"];

/** The cost types of the examples: DEB (non labour), MO (labour), PRV (provision). */
const COST_TYPES = (example("cost_types") as { items: CostType[] }).items;
/** The two hundred categories of the volumes: 150 of labour, 49 of expense, 1 provision. */
const CATEGORIES = (example("volume/cost_categories") as { items: CostCategory[] }).items;
/** The roles of the witness, two of them deactivated, their categories among the volumes'. */
const ROLES = (example("resource_roles") as { items: ResourceRole[] }).items;
/** The tree: DT, under it BE-ELEC — AT-CABL under it — and ACHATS. */
const NODES = example("org_nodes") as OrgNode[];

/** A record of the examples, by its code. */
function coded<T extends { readonly code: string }>(records: readonly T[], code: string): T {
  const found = records.find((record) => record.code === code);
  if (found === undefined) {
    throw new Error(`no ${code} in the examples`);
  }
  return found;
}

const EXPENSES = coded(COST_TYPES, "DEB").cost_type_id;
const LABOUR = coded(COST_TYPES, "MO").cost_type_id;

type Props = Partial<ComponentProps<typeof EntryPicker>>;

/** The picker, holding what is picked as the dialog would. */
function Picking({ onPick, value: initial, ...props }: Props) {
  const [value, setValue] = useState<LineEntry | undefined>(initial);
  return (
    <EntryPicker
      costTypes={COST_TYPES}
      categories={CATEGORIES}
      roles={ROLES}
      nodes={NODES}
      employed={[]}
      value={value}
      onPick={(picked, via) => {
        setValue(picked);
        onPick?.(picked, via);
      }}
      {...props}
    />
  );
}

function renderPicker(props: Props = {}) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <Picking {...props} />
    </NextIntlClientProvider>,
  );
}

/** The names of the options the list shows, in order. */
function shownOptions(): string[] {
  return within(screen.getByRole("listbox"))
    .getAllByRole("option")
    .map((option) => option.textContent);
}

/** Open the list of the search field, whose name is that of what it picks. */
async function openList(name: "Rôle" | "Catégorie"): Promise<HTMLElement> {
  screen.getByRole("combobox", { name }).focus();
  await userEvent.keyboard("{ArrowDown}");
  return screen.findByRole("listbox", { name });
}

describe("EntryPicker, the nature", () => {
  it("offers up to six natures as buttons, by code, the provision left out, the one proposed pressed [US-3650]", () => {
    renderPicker({ nature: LABOUR });
    const natures = screen.getByRole("group", { name: "Nature" });
    const buttons = within(natures).getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual(["Débours", "Main-d'œuvre"]);
    expect(within(natures).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(natures).getByRole("button", { name: "Débours" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("offers beyond six natures a list the keyboard runs through, by code [US-3650]", async () => {
    // Counterfactual variants of the cost type DEB of the examples, its code, label and identifier
    // changed: no example of the contract holds more than three cost types.
    const debours = coded(COST_TYPES, "DEB");
    const more = ["F", "B", "E", "A", "C", "D"].map((letter) => ({
      ...debours,
      cost_type_id: `${debours.cost_type_id.slice(0, -1)}${letter}`,
      code: `DEB-${letter}`,
      label: `Débours ${letter}`,
    }));
    const onNature = vi.fn();
    renderPicker({ costTypes: [...COST_TYPES, ...more], onNature });
    expect(screen.queryByRole("group", { name: "Nature" })).not.toBeInTheDocument();
    const list = screen.getByRole("combobox", { name: "Nature" });
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "DEB · Débours",
      "DEB-A · Débours A",
      "DEB-B · Débours B",
      "DEB-C · Débours C",
      "DEB-D · Débours D",
      "DEB-E · Débours E",
      "DEB-F · Débours F",
      "MO · Main-d'œuvre",
    ]);
    // None proposed: the first by code, told as the picker is shown.
    expect(list).toHaveValue(EXPENSES);
    expect(onNature).toHaveBeenCalledExactlyOnceWith(EXPENSES);
    await userEvent.selectOptions(list, LABOUR);
    expect(onNature).toHaveBeenCalledTimes(2);
    expect(onNature).toHaveBeenLastCalledWith(LABOUR);
    expect(screen.getByRole("combobox", { name: "Rôle" })).toBeInTheDocument();
  });

  it("tells the nature it falls back on as it is shown, and none when the one proposed is offered [US-3650]", () => {
    const onNature = vi.fn();
    const { unmount } = renderPicker({ nature: coded(COST_TYPES, "PRV").cost_type_id, onNature });
    expect(onNature).toHaveBeenCalledExactlyOnceWith(EXPENSES);
    unmount();
    onNature.mockClear();
    renderPicker({ nature: LABOUR, onNature });
    expect(onNature).not.toHaveBeenCalled();
  });

  it("forgets what was picked when the nature chosen does not offer it [US-3650]", async () => {
    const onPick = vi.fn();
    const role = coded(ROLES, "ING-ELEC").resource_role_id;
    renderPicker({ nature: LABOUR, value: { kind: "role", id: role }, onPick });
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveValue(
      "ING-ELEC · Ingénieur électricien",
    );
    await userEvent.click(screen.getByRole("button", { name: "Débours" }));
    expect(onPick).toHaveBeenCalledExactlyOnceWith(undefined, undefined);
    expect(screen.getByRole("combobox", { name: "Catégorie" })).toHaveValue("");
    expect(screen.queryByRole("combobox", { name: "Nœud" })).not.toBeInTheDocument();
  });
});

describe("EntryPicker, the categories", () => {
  it("shows only the active categories of the nature, found by three letters and picked by Enter [US-3650]", async () => {
    const onPick = vi.fn();
    renderPicker({ nature: EXPENSES, onPick });
    const list = await openList("Catégorie");
    expect(within(list).getAllByRole("option")).toHaveLength(49);
    await userEvent.keyboard("cab");
    expect(shownOptions()).toEqual(
      CATEGORIES.filter(
        (category) => category.cost_type_id === EXPENSES && category.label.startsWith("Câbles"),
      ).map((category) => `${category.code} · ${category.label}`),
    );
    await userEvent.keyboard("{ArrowDown}{Enter}");
    const second = CATEGORIES.filter((category) => category.label.startsWith("Câbles"))[1];
    expect(onPick).toHaveBeenCalledExactlyOnceWith(
      { kind: "category", id: second?.cost_category_id },
      "enter",
    );
  });

  it("puts what the revision employs first, under its heading, and nowhere else [US-3650]", async () => {
    const employed = coded(CATEGORIES, "ACH-004");
    renderPicker({ nature: EXPENSES, employed: [employed.cost_category_id] });
    const list = await openList("Catégorie");
    expect(within(list).getAllByRole("group")).toHaveLength(2);
    const ahead = within(list).getByRole("group", { name: "Déjà employés dans cette révision" });
    expect(within(ahead).getAllByRole("option")).toHaveLength(1);
    const rest = within(list).getByRole("group", { name: "Catégories" });
    expect(within(rest).queryByText(/ACH-004/u)).not.toBeInTheDocument();
    expect(shownOptions()[0]).toBe("ACH-004 · Câbles — lot 1");
  });
});

describe("EntryPicker, the roles", () => {
  it("groups the active roles of labour under their node, in the order of the tree, each saying its node [US-3650]", async () => {
    renderPicker({ nature: LABOUR });
    const list = await openList("Rôle");
    const groups = within(list).getAllByRole("group");
    expect(groups).toHaveLength(2);
    expect(groups[0]).toHaveAccessibleName("BE-ELEC · Bureau d'études électricité");
    expect(groups[1]).toHaveAccessibleName("AT-CABL · Atelier de câblage");
    expect(shownOptions()).toEqual([
      "ING-ELEC · Ingénieur électricienBureau d'études électricité",
      "TECH-MES · Technicien de mise en serviceBureau d'études électricité",
      "MONT-CAB · Monteur câbleurAtelier de câblage",
    ]);
  });

  it("finds a role by its node [US-3650]", async () => {
    renderPicker({ nature: LABOUR });
    screen.getByRole("combobox", { name: "Rôle" }).focus();
    await userEvent.keyboard("atelier");
    expect(shownOptions()).toEqual(["MONT-CAB · Monteur câbleurAtelier de câblage"]);
  });

  it("filters on the node proposed and its sub-nodes by default, or on the node alone [US-3650]", async () => {
    const onNode = vi.fn();
    renderPicker({ nature: LABOUR, node: coded(NODES, "BE-ELEC").org_node_id, onNode });
    const subnodes = screen.getByRole("checkbox", { name: "Sous-nœuds" });
    expect(subnodes).toBeChecked();
    await openList("Rôle");
    expect(shownOptions()).toHaveLength(3);
    await userEvent.click(subnodes);
    await openList("Rôle");
    expect(shownOptions().map((name) => name.split(" ·")[0])).toEqual(["ING-ELEC", "TECH-MES"]);
    const node = screen.getByRole("combobox", { name: "Nœud" });
    await userEvent.selectOptions(node, coded(NODES, "AT-CABL").org_node_id);
    expect(onNode).toHaveBeenCalledExactlyOnceWith(coded(NODES, "AT-CABL").org_node_id);
    await openList("Rôle");
    expect(shownOptions().map((name) => name.split(" ·")[0])).toEqual(["MONT-CAB"]);
    await userEvent.selectOptions(node, "");
    expect(onNode).toHaveBeenLastCalledWith(undefined);
    await openList("Rôle");
    expect(shownOptions()).toHaveLength(3);
  });

  it("offers the tree of the organisation, set in by depth, every node first [US-3650]", () => {
    renderPicker({ nature: LABOUR });
    const node = screen.getByRole("combobox", { name: "Nœud" });
    expect(
      within(node)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "Tous les nœuds",
      "DT · Direction technique",
      "\u2003BE-ELEC · Bureau d'études électricité",
      "\u2003\u2003AT-CABL · Atelier de câblage",
      "\u2003ACHATS · Service des achats",
    ]);
  });

  it("puts first what the revision employs of the nature, whatever the filter of node [US-3650]", async () => {
    renderPicker({
      nature: LABOUR,
      node: coded(NODES, "AT-CABL").org_node_id,
      employed: [coded(ROLES, "TECH-MES").resource_role_id],
    });
    const list = await openList("Rôle");
    const groups = within(list).getAllByRole("group");
    expect(groups).toHaveLength(2);
    expect(groups[0]).toHaveAccessibleName("Déjà employés dans cette révision");
    expect(groups[1]).toHaveAccessibleName("AT-CABL · Atelier de câblage");
    expect(shownOptions().map((name) => name.split(" ·")[0])).toEqual(["TECH-MES", "MONT-CAB"]);
    // The search, unlike the filter of node, narrows them.
    await userEvent.keyboard("câbleur");
    expect(shownOptions().map((name) => name.split(" ·")[0])).toEqual(["MONT-CAB"]);
  });

  it("hands Escape to the cell once from the filter of node and from the box of the sub-nodes [US-3650]", async () => {
    const onCancel = vi.fn();
    renderPicker({ nature: LABOUR, natureFixed: true, onCancel });
    screen.getByRole("combobox", { name: "Nœud" }).focus();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(1);
    screen.getByRole("checkbox", { name: "Sous-nœuds" }).focus();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(2);
  });

  it("lays itself out for a cell: the label hidden, the name kept, the focus in the search, the filter of node behind a button [US-3650] [US-3660]", async () => {
    renderPicker({ nature: LABOUR, natureFixed: true, compact: true, autoFocus: true });
    const search = screen.getByRole("combobox", { name: "Rôle" });
    expect(search).toHaveFocus();
    expect(screen.getByText("Rôle", { selector: "label" })).toHaveClass("sr-only");
    // The filter is not in the cell: a button opens it, in a popover.
    expect(screen.queryByRole("combobox", { name: "Nœud" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Nœud" }));
    expect(await screen.findByRole("combobox", { name: "Nœud" })).toBeInTheDocument();
  });

  it("keeps the nature of its line, which is not chosen, and hands Escape to the cell [US-3650]", async () => {
    const onCancel = vi.fn();
    const onPick = vi.fn();
    renderPicker({ nature: LABOUR, natureFixed: true, onCancel, onPick, defaultQuery: "tech" });
    expect(screen.queryByRole("group", { name: "Nature" })).not.toBeInTheDocument();
    expect(await screen.findByRole("listbox", { name: "Rôle" })).toBeInTheDocument();
    expect(shownOptions().map((name) => name.split(" ·")[0])).toEqual(["TECH-MES"]);
    screen.getByRole("combobox", { name: "Rôle" }).focus();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onPick).not.toHaveBeenCalled();
  });

  it("is accessible, the roles listed [US-3650]", async () => {
    const { container } = renderPicker({
      nature: LABOUR,
      employed: [coded(ROLES, "TECH-MES").resource_role_id],
    });
    await openList("Rôle");
    expect(screen.getAllByRole("group")[1]).toHaveAccessibleName(
      "Déjà employés dans cette révision",
    );
    await expectAccessible(container.ownerDocument.body);
  });
});

describe("filteredNodes", () => {
  it("keeps a node and what follows it deeper, up to the first that is not", () => {
    const code = (ids: ReadonlySet<string>) =>
      NODES.filter((node) => ids.has(node.org_node_id)).map((node) => node.code);
    const root = coded(NODES, "DT").org_node_id;
    const service = coded(NODES, "BE-ELEC").org_node_id;
    expect(code(filteredNodes(NODES, root, true))).toEqual(["DT", "BE-ELEC", "AT-CABL", "ACHATS"]);
    expect(code(filteredNodes(NODES, service, true))).toEqual(["BE-ELEC", "AT-CABL"]);
    expect(code(filteredNodes(NODES, service, false))).toEqual(["BE-ELEC"]);
  });
});
