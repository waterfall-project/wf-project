// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type KeyboardEvent, useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import type { RowCommands } from "@/components/grid/undo-commands";
import { forgetMessages } from "@/components/notices/message-history";
import { ContextMenu, ContextMenuContent, ContextMenuTrigger } from "@/components/ui/context-menu";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient, held, type Problem } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";

import { useOrgGestures } from "./org-gestures";
import { type OrgNode } from "./resource-grids";
import { type NodeOffered, OrgNodeList } from "./resource-lists";

// The gestures of the tree of the organisation (US-3710, US-4590): under a node, before or after a
// node, to the root, each written by `updateOrgNode`, the node whole. The adapter is driven through
// a row and its menu, as the engine's own tests do (`gesture-engine.dom.test.tsx`), and proven in
// the grid of the nodes.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/reference/resources",
  useSearchParams: () => new URLSearchParams(),
}));

const NODE = "PATCH /reference/org-nodes/{org_node_id}";
const NO_BOUNDS = { min: undefined, max: undefined };
const tree = example("org_nodes_with_inactive") as OrgNode[];
const CHOICES: NodeOffered[] = tree.map((node) => ({
  id: node.org_node_id,
  code: node.code,
  label: node.label,
  level: node.level,
  active: node.is_active,
}));

/** The node of the tree read by its code. */
function nodeOf(code: string): OrgNode {
  const found = tree.find((node) => node.code === code);
  if (found === undefined) {
    throw new Error(`the tree holds ${code}`);
  }
  return found;
}

const DIRECTION = nodeOf("DT");
const ELECTRICITY = nodeOf("BE-ELEC");
const CABLING = nodeOf("AT-CABL");
const PURCHASING = nodeOf("ACHATS");
const AUTOMATION = nodeOf("BE-AUTO");

const given: { commands: RowCommands<OrgNode> | undefined } = { commands: undefined };

/** A row of the tree with the gestures of the organisation: its bar, its menu, its keys. */
function Harness({
  row,
  rows = [row],
}: {
  readonly row: OrgNode;
  readonly rows?: readonly OrgNode[];
}) {
  const commands = useOrgGestures(CHOICES, true);
  useEffect(() => {
    given.commands = commands;
  });
  if (commands === undefined) {
    return null;
  }
  return (
    <>
      {commands.bar(row)}
      <ContextMenu>
        <ContextMenuTrigger asChild>
          <button
            type="button"
            onKeyDown={(event: KeyboardEvent<HTMLElement>) => {
              if (commands.keys?.(row, event, rows) === true) {
                event.preventDefault();
              }
            }}
          >
            {row.label}
          </button>
        </ContextMenuTrigger>
        <ContextMenuContent aria-label="Menu de la ligne">
          {commands.menu(row, {
            cell: undefined,
            took: () => undefined,
            rows,
            applied: () => undefined,
          })}
        </ContextMenuContent>
      </ContextMenu>
      {commands.around}
    </>
  );
}

/** Render a row under the gestures, in French. */
function show(row: OrgNode, rows?: readonly OrgNode[]) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <Harness row={row} {...(rows === undefined ? {} : { rows })} />
    </NextIntlClientProvider>,
  );
}

/** Open the menu of the row, by a right click. */
async function openMenu(row: OrgNode): Promise<HTMLElement> {
  fireEvent.contextMenu(screen.getByRole("button", { name: row.label }));
  return screen.findByRole("menu", { name: "Menu de la ligne" });
}

/** The texts of the options of the choice of the node of arrival. */
function arrivals(): (string | null)[] {
  return within(screen.getByRole("combobox", { name: "Nœud d’arrivée" }))
    .getAllByRole("option")
    .map((option) => option.textContent);
}

/** The calls made of the fake back. */
function writes(client: FakeClient) {
  return client.calls.map(({ route, path, body }) => ({ route, path, body }));
}

function serve(answers: Parameters<typeof fakeClient>[0] = { [NODE]: "org_node_updated" }) {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
  router.refresh.mockClear();
  refresh.mockClear();
  given.commands = undefined;
  forgetMessages();
});

describe("the gestures of the organisation", () => {
  it("moves a node under another from the menu of its row, the node whole with its new parent and its version, offering active nodes only, never itself nor a descendant [WF-REF-0070-A]", async () => {
    const client = serve();
    show(ELECTRICITY);
    const menu = await openMenu(ELECTRICITY);
    await userEvent.click(await menuItemIn(menu, "Déplacer sous…"));
    // Not itself, not its descendant, not the node it is under, not a deactivated node.
    const offered = arrivals().join("|");
    expect(offered).toContain(PURCHASING.label);
    expect(offered).not.toContain("Bureau d’études électricité");
    expect(offered).not.toContain(CABLING.label);
    expect(offered).not.toContain(AUTOMATION.label);
    expect(offered).not.toContain(DIRECTION.label);
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Nœud d’arrivée" }),
      PURCHASING.org_node_id,
    );
    await userEvent.click(screen.getByRole("button", { name: "Déplacer" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/déplacé sous/);
    });
    expect(writes(client)).toEqual([
      {
        route: NODE,
        path: `/reference/org-nodes/${ELECTRICITY.org_node_id}`,
        body: {
          code: ELECTRICITY.code,
          label: ELECTRICITY.label,
          parent_id: PURCHASING.org_node_id,
          lock_version: ELECTRICITY.lock_version,
        },
      },
    ]);
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("moves a node to the root by a command of its own, offered only where the node is under another [US-3710]", async () => {
    const client = serve();
    show(CABLING);
    await userEvent.click(screen.getByRole("button", { name: "Placer à la racine" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("placé à la racine");
    });
    expect(client.calls).toHaveLength(1);
    expect(client.calls[0]?.body).toMatchObject({ parent_id: null });
  });

  it("says a node and one other placed at the root in the singular [US-3710]", async () => {
    serve();
    show(CABLING, [CABLING, AUTOMATION]);
    const row = screen.getByRole("button", { name: CABLING.label });
    row.focus();
    fireEvent.keyDown(row, { key: "R", code: "KeyR", altKey: true, shiftKey: true });
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        `« ${CABLING.label} » et un autre nœud placés à la racine.`,
      );
    });
  });

  it("holds the gestures, inactive, while a write is under way, and does none asked meanwhile after it: it has no queue [US-5740]", async () => {
    const hold = held();
    const client = fakeClient({ [NODE]: "org_node_updated" }, hold.timing);
    server.client = client;
    show(CABLING);
    await userEvent.click(await menuItemIn(await openMenu(CABLING), "Placer à la racine"));
    const menu = await openMenu(CABLING);
    const item = await menuItemIn(menu, "Placer à la racine");
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription(/Attend la fin de l’écriture en cours\./u);
    await userEvent.click(item);
    hold.release();
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("à la racine.");
    });
    expect(client.calls).toHaveLength(1);
  });

  it("offers no move to the root to a root, and says why in its menu [US-3710]", async () => {
    show(DIRECTION);
    expect(screen.queryByRole("button", { name: "Placer à la racine" })).toBeNull();
    const menu = await openMenu(DIRECTION);
    const item = await menuItemIn(menu, "Placer à la racine");
    expect(item).toHaveAttribute("aria-disabled", "true");
    // A root has no node it could go under but its own descendants: shown, and unavailable.
    expect(await menuItemIn(menu, "Déplacer sous…")).toHaveAttribute("aria-disabled", "true");
  });

  it("asks the same moves from the keyboard, Alt+Shift+M under a node and Alt+Shift+R to the root [US-3710]", async () => {
    const client = serve();
    show(CABLING);
    const row = screen.getByRole("button", { name: CABLING.label });
    row.focus();
    fireEvent.keyDown(row, { key: "M", code: "KeyM", altKey: true, shiftKey: true });
    expect(await screen.findByRole("dialog", { name: "Déplacer sous un nœud" })).toBeVisible();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    row.focus();
    fireEvent.keyDown(row, { key: "R", code: "KeyR", altKey: true, shiftKey: true });
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({
      parent_id: null,
      lock_version: CABLING.lock_version,
    });
  });

  it("does nothing on a key whose gesture the row does not offer: no write, no dialog [US-3710]", async () => {
    const client = serve();
    show(DIRECTION);
    const row = screen.getByRole("button", { name: DIRECTION.label });
    row.focus();
    fireEvent.keyDown(row, { key: "R", code: "KeyR", altKey: true, shiftKey: true });
    await act(async () => {
      await Promise.resolve();
    });
    expect(client.calls).toHaveLength(0);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("drops a node under a node by its handle, never under a deactivated node, itself or a descendant [WF-REF-0070-A]", async () => {
    const client = serve();
    show(ELECTRICITY);
    const drag = given.commands?.drag;
    expect(drag?.accepts([ELECTRICITY], PURCHASING, "into")).toBe(true);
    expect(drag?.accepts([ELECTRICITY], AUTOMATION, "into")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], ELECTRICITY, "into")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], CABLING, "into")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], DIRECTION, "into")).toBe(false);
    act(() => {
      drag?.drop([ELECTRICITY], PURCHASING, "into");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map((call) => call.body)).toEqual([
      expect.objectContaining({ parent_id: PURCHASING.org_node_id, label: ELECTRICITY.label }),
    ]);
  });

  it("drops a node before or after a sibling by its handle, never beside itself, a descendant, or where it already is [WF-REF-0070-A] [US-4590]", () => {
    show(ELECTRICITY);
    const drag = given.commands?.drag;
    // The direction holds BE-AUTO, BE-ELEC, ACHATS in that rank: the node stays where it is
    // before ACHATS and after BE-AUTO.
    expect(drag?.accepts([ELECTRICITY], PURCHASING, "before")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], AUTOMATION, "after")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], PURCHASING, "after")).toBe(true);
    expect(drag?.accepts([ELECTRICITY], AUTOMATION, "before")).toBe(true);
    expect(drag?.accepts([ELECTRICITY], ELECTRICITY, "before")).toBe(false);
    expect(drag?.accepts([ELECTRICITY], CABLING, "after")).toBe(false);
    // The beside of a root is the root, which a node leaves its parent for.
    expect(drag?.accepts([ELECTRICITY], DIRECTION, "after")).toBe(true);
  });

  it("writes a node dropped before a sibling after the sibling that precedes it, the parent of the sibling and the version read [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(PURCHASING);
    act(() => {
      given.commands?.drag?.drop([PURCHASING], ELECTRICITY, "before");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)).toEqual([
      {
        route: NODE,
        path: `/reference/org-nodes/${PURCHASING.org_node_id}`,
        body: {
          code: PURCHASING.code,
          label: PURCHASING.label,
          parent_id: DIRECTION.org_node_id,
          after_org_node_id: AUTOMATION.org_node_id,
          lock_version: PURCHASING.lock_version,
        },
      },
    ]);
    expect(screen.getByRole("status")).toHaveTextContent(
      `« ${PURCHASING.label} » placé avant « ${ELECTRICITY.label} ».`,
    );
  });

  it("writes a node dropped before the first sibling at the head, with a null place [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(PURCHASING);
    act(() => {
      given.commands?.drag?.drop([PURCHASING], AUTOMATION, "before");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map((call) => call.body)).toEqual([
      expect.objectContaining({ parent_id: DIRECTION.org_node_id, after_org_node_id: null }),
    ]);
  });

  it("writes several nodes dropped after a node, the first after it and each next after the one before, whatever their parent [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(CABLING);
    // Out of the tree, to the root: after the direction, a root.
    act(() => {
      given.commands?.drag?.drop([CABLING, PURCHASING], DIRECTION, "after");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map(({ path, body }) => [path, body])).toEqual([
      [
        `/reference/org-nodes/${CABLING.org_node_id}`,
        expect.objectContaining({ parent_id: null, after_org_node_id: DIRECTION.org_node_id }),
      ],
      [
        `/reference/org-nodes/${PURCHASING.org_node_id}`,
        expect.objectContaining({ parent_id: null, after_org_node_id: CABLING.org_node_id }),
      ],
    ]);
    expect(screen.getByRole("status")).toHaveTextContent(
      `« ${CABLING.label} » et un autre nœud placés après « ${DIRECTION.label} ».`,
    );
  });

  it("asks the node beside in a dialog from the menu of the row, offering where the node may go and writing the place [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(PURCHASING);
    const menu = await openMenu(PURCHASING);
    await userEvent.click(await menuItemIn(menu, "Placer avant…"));
    expect(await screen.findByRole("dialog", { name: "Placer avant un nœud" })).toBeVisible();
    const choice = screen.getByRole("combobox", { name: "Nœud voisin" });
    // The direction (a root), BE-AUTO, BE-ELEC and AT-CABL: not ACHATS, the descendants of a
    // deactivated node, nor the place it holds already.
    expect(
      within(choice)
        .getAllByRole("option")
        .map((option) => option.textContent.trim()),
    ).toEqual([
      "Choisir un nœud",
      expect.stringContaining(DIRECTION.label),
      expect.stringContaining(AUTOMATION.label),
      expect.stringContaining(ELECTRICITY.label),
      expect.stringContaining(CABLING.label),
    ]);
    await userEvent.selectOptions(choice, ELECTRICITY.org_node_id);
    await userEvent.click(screen.getByRole("button", { name: "Placer" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        `« ${PURCHASING.label} » placé avant « ${ELECTRICITY.label} ».`,
      );
    });
    expect(client.calls.map((call) => call.body)).toEqual([
      expect.objectContaining({
        parent_id: DIRECTION.org_node_id,
        after_org_node_id: AUTOMATION.org_node_id,
      }),
    ]);
  });

  it("places a node after a node from the menu of the row, under the parent of that node [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(CABLING);
    const menu = await openMenu(CABLING);
    await userEvent.click(await menuItemIn(menu, "Placer après…"));
    expect(await screen.findByRole("dialog", { name: "Placer après un nœud" })).toBeVisible();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Nœud voisin" }),
      PURCHASING.org_node_id,
    );
    await userEvent.click(screen.getByRole("button", { name: "Placer" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map((call) => call.body)).toEqual([
      expect.objectContaining({
        parent_id: DIRECTION.org_node_id,
        after_org_node_id: PURCHASING.org_node_id,
        lock_version: CABLING.lock_version,
      }),
    ]);
  });

  it("asks the same places from the keyboard, Alt+Shift+B before a node and Alt+Shift+A after one [WF-REF-0070-A] [US-4590]", async () => {
    serve();
    show(PURCHASING);
    const row = screen.getByRole("button", { name: PURCHASING.label });
    row.focus();
    fireEvent.keyDown(row, { key: "B", code: "KeyB", altKey: true, shiftKey: true });
    expect(await screen.findByRole("dialog", { name: "Placer avant un nœud" })).toBeVisible();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    row.focus();
    fireEvent.keyDown(row, { key: "A", code: "KeyA", altKey: true, shiftKey: true });
    expect(await screen.findByRole("dialog", { name: "Placer après un nœud" })).toBeVisible();
  });

  it("shows a place unavailable, and says why, to a node that has none to go to, and does nothing on its key [WF-REF-0070-A] [US-4590]", async () => {
    const client = serve();
    show(DIRECTION);
    const menu = await openMenu(DIRECTION);
    const before = await menuItemIn(menu, "Placer avant…");
    expect(before).toHaveAttribute("aria-disabled", "true");
    expect(await menuItemIn(menu, "Placer après…")).toHaveAttribute("aria-disabled", "true");
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("menu")).toBeNull();
    });
    const row = screen.getByRole("button", { name: DIRECTION.label });
    row.focus();
    fireEvent.keyDown(row, { key: "B", code: "KeyB", altKey: true, shiftKey: true });
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls).toHaveLength(0);
  });

  it("says a node and one other moved under a node in the singular, the dialog naming them [WF-REF-0070-A] [US-4590]", async () => {
    serve();
    show(CABLING, [CABLING, AUTOMATION]);
    const row = screen.getByRole("button", { name: CABLING.label });
    row.focus();
    fireEvent.keyDown(row, { key: "M", code: "KeyM", altKey: true, shiftKey: true });
    const dialog = await screen.findByRole("dialog", { name: "Déplacer sous un nœud" });
    expect(dialog).toHaveTextContent(
      `« ${CABLING.label} », un autre nœud, avec leurs descendants, prennent place sous le nœud choisi.`,
    );
  });

  it("tells a place the server refuses at the node it was asked for [WF-REF-0070-A] [US-4590]", async () => {
    serve({
      [NODE]: { problem: example("org_node_move_not_sibling") as Problem & { status: 422 } },
    });
    show(PURCHASING);
    act(() => {
      given.commands?.drag?.drop([PURCHASING], ELECTRICITY, "before");
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      `Déplacement refusé à « ${PURCHASING.label} » :`,
    );
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("says several nodes dropped before a node, the first named and the others counted, in the singular for one [WF-REF-0070-A] [US-4590]", async () => {
    serve();
    show(CABLING);
    act(() => {
      given.commands?.drag?.drop([CABLING, PURCHASING], DIRECTION, "before");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(screen.getByRole("status")).toHaveTextContent(
      `« ${CABLING.label} » et un autre nœud placés avant « ${DIRECTION.label} ».`,
    );
  });

  it("moves several nodes under one, one write each in the order of the rows, and says so once [WF-REF-0070-A]", async () => {
    const client = serve();
    show(ELECTRICITY);
    act(() => {
      given.commands?.drag?.drop([ELECTRICITY, CABLING], PURCHASING, "into");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)).toEqual(
      [ELECTRICITY, CABLING].map((node) => ({
        route: NODE,
        path: `/reference/org-nodes/${node.org_node_id}`,
        body: {
          code: node.code,
          label: node.label,
          parent_id: PURCHASING.org_node_id,
          lock_version: node.lock_version,
        },
      })),
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      `« ${ELECTRICITY.label} » et un autre nœud déplacés sous « ${PURCHASING.label} ».`,
    );
  });

  it("leaves out the nodes already under the node of arrival [WF-REF-0070-A]", async () => {
    const client = serve();
    show(CABLING);
    // The electrical design office and the purchasing are under the direction already.
    act(() => {
      given.commands?.drag?.drop([CABLING, ELECTRICITY, PURCHASING], DIRECTION, "into");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map((call) => call.path)).toEqual([
      `/reference/org-nodes/${CABLING.org_node_id}`,
    ]);
    expect(screen.getByRole("status")).toHaveTextContent(
      `« ${CABLING.label} » déplacé sous « ${DIRECTION.label} ».`,
    );
  });

  it("reads the grid anew when a refusal follows a node moved, and names the node refused [WF-REF-0070-A]", async () => {
    const client = serve({
      [NODE]: [
        "org_node_updated",
        { problem: example("org_node_move_refused") as Problem & { status: 422 } },
      ],
    });
    show(ELECTRICITY);
    act(() => {
      given.commands?.drag?.drop([ELECTRICITY, CABLING], PURCHASING, "into");
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      `Déplacement refusé à « ${CABLING.label} » :`,
    );
    expect(client.calls).toHaveLength(2);
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("stops at the first refusal and does not read the grid anew, nothing having moved [WF-REF-0070-A]", async () => {
    const client = serve({
      [NODE]: [{ problem: example("org_node_move_refused") as Problem & { status: 422 } }],
    });
    show(ELECTRICITY);
    act(() => {
      given.commands?.drag?.drop([ELECTRICITY, CABLING], PURCHASING, "into");
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      `Déplacement refusé à « ${ELECTRICITY.label} » :`,
    );
    expect(client.calls).toHaveLength(1);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("says at the row the refusal of the server, the node marked [WF-REF-0070-A]", async () => {
    serve({
      [NODE]: { problem: example("org_node_move_refused") as Problem & { status: 422 } },
    });
    show(ELECTRICITY);
    act(() => {
      given.commands?.drag?.drop([ELECTRICITY], PURCHASING, "into");
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      `Déplacement refusé à « ${ELECTRICITY.label} » :`,
    );
    expect(given.commands?.refused?.row).toBe(ELECTRICITY);
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

describe("the grid of the nodes", () => {
  it("shows the node moved and its descendants under the node of arrival once the page is read anew [WF-REF-0070-A]", async () => {
    serve();
    const rows = tree.filter((node) => node.is_active);
    const view = (shown: readonly OrgNode[]) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>
          <OrgNodeList
            rows={shown}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            editable
            filters={{ code: undefined, level: undefined, state: undefined, levels: NO_BOUNDS }}
            levels={[1, 2, 3]}
            nodes={CHOICES}
          />
        </PendingAddress>
      </NextIntlClientProvider>
    );
    const { rerender } = render(view(rows));
    const levels = () =>
      [...document.querySelectorAll<HTMLElement>("tbody tr")].map((row) => [
        row.querySelector('td[data-column="code"]')?.textContent,
        row.querySelector('td[data-column="level"]')?.textContent,
      ]);
    expect(levels()).toEqual([
      ["DT", "1"],
      ["BE-ELEC", "2"],
      ["AT-CABL", "3"],
      ["ACHATS", "2"],
    ]);
    const cell = [...document.querySelectorAll<HTMLElement>('td[data-column="code"]')].find(
      (each) => each.textContent === "BE-ELEC",
    );
    if (cell === undefined) {
      throw new Error("the grid shows BE-ELEC");
    }
    fireEvent.contextMenu(cell);
    const menu = await screen.findByRole("menu");
    await userEvent.click(await menuItemIn(menu, "Déplacer sous…"));
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Nœud d’arrivée" }),
      PURCHASING.org_node_id,
    );
    await userEvent.click(screen.getByRole("button", { name: "Déplacer" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    // The page read anew: the node and its descendants under the node of arrival, a level deeper.
    const moved = { ...ELECTRICITY, parent_id: PURCHASING.org_node_id, level: 3 };
    const below = { ...CABLING, level: 4 };
    rerender(view([DIRECTION, PURCHASING, moved, below]));
    expect(levels()).toEqual([
      ["DT", "1"],
      ["ACHATS", "2"],
      ["BE-ELEC", "3"],
      ["AT-CABL", "4"],
    ]);
  });

  it("shows the nodes in the rank the server gives, which is no longer the order of their labels [WF-REF-0070-A] [US-4590]", () => {
    serve();
    const ranked = example("org_nodes_ranked") as OrgNode[];
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>
          <OrgNodeList
            rows={ranked}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            editable
            filters={{ code: undefined, level: undefined, state: undefined, levels: NO_BOUNDS }}
            levels={[1, 2, 3]}
            nodes={CHOICES}
          />
        </PendingAddress>
      </NextIntlClientProvider>,
    );
    const codes = [...document.querySelectorAll<HTMLElement>('tbody td[data-column="code"]')].map(
      (cell) => cell.textContent,
    );
    // The purchasing, placed before the electrical design office, is read first, by no label.
    expect(codes).toEqual(["DT", "ACHATS", "BE-ELEC", "AT-CABL"]);
    expect(ranked.map((node) => node.code)).toEqual(codes);
  });

  it("gives the rows of the grid a handle to drag only to a session that may modify the tree [WF-REF-0070-A]", () => {
    const grid = (editable: boolean) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>
          <OrgNodeList
            rows={tree.filter((node) => node.is_active)}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            editable={editable}
            filters={{ code: undefined, level: undefined, state: undefined, levels: NO_BOUNDS }}
            levels={[1, 2, 3]}
            nodes={CHOICES}
          />
        </PendingAddress>
      </NextIntlClientProvider>
    );
    const { rerender } = render(grid(true));
    expect(document.querySelectorAll('td[draggable="true"]')).toHaveLength(4);
    rerender(grid(false));
    expect(document.querySelectorAll('td[draggable="true"]')).toHaveLength(0);
  });

  it("offers a session that may not modify the tree no gesture [US-3710]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PendingAddress>
          <OrgNodeList
            rows={tree}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            editable={false}
            filters={{ code: undefined, level: undefined, state: undefined, levels: NO_BOUNDS }}
            levels={[1, 2, 3]}
            nodes={CHOICES}
          />
        </PendingAddress>
      </NextIntlClientProvider>,
    );
    expect(screen.queryByRole("button", { name: "Placer à la racine" })).toBeNull();
  });
});
