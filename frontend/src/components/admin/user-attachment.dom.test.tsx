// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { forgetMessages } from "@/components/notices/message-history";
import { account, accounts, grid, holdRoute, told, users, writes } from "@/test/accounts";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, fakeClient, type Problem } from "@/test/fixtures";

import type { User } from "./admin-grids";

// The attachment of an account to a node of the organisation chart, in its cell (US-0840, #379):
// the server of Next as far as the screen needs it, the fake back answering with the examples.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/admin/users",
  useSearchParams: () => new URLSearchParams(""),
}));

type OrgNode = components["schemas"]["OrgNode"];

const active = (example("org_nodes") as OrgNode[]).map((node) => ({
  id: node.org_node_id,
  code: node.code,
  label: node.label,
  level: node.level,
}));
const [inactive] = (example("org_nodes_with_inactive") as OrgNode[]).filter(
  (node) => !node.is_active,
);
if (inactive === undefined) {
  throw new Error("the example holds a deactivated node");
}
const ACHATS = "01926f3a-7c00-7000-8000-000000000473";

function serve(answers: FakeAnswers = {}) {
  const client = fakeClient({ "PATCH /me/preferences": "preferences", ...answers });
  server.client = client;
  return client;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  serve();
  forgetMessages();
});

afterEach(() => {
  vi.restoreAllMocks();
});

/** The button of the attachment of an account, by the name the account bears. */
function listOf(name: string): HTMLElement {
  return within(grid()).getByRole("button", {
    name: new RegExp(`^Rattachement de «\u00A0${name}\u00A0» : `),
  });
}

/** Open the list of the attachment of an account with the keyboard, as Enter on its cell does. */
async function open(name: string): Promise<HTMLElement> {
  const button = listOf(name);
  const cell = button.closest<HTMLElement>("td");
  cell?.focus();
  await userEvent.keyboard("{Enter}");
  return screen.findByRole("listbox", { name: `Rattachement de «\u00A0${name}\u00A0»` });
}

/** Choose a node in the open list by its text, with a click. */
async function choose(list: HTMLElement, text: string | RegExp) {
  await userEvent.click(within(list).getByRole("option", { name: text }));
}

describe("the attachment of an account, in its cell", () => {
  it("opens, on Enter on its cell, the list of the active nodes of the chart in the order of the tree, and none, which the arrows walk and Enter chooses once [WF-IHM-0100-A] [US-3600]", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts(true, users.items, undefined, active));
    const list = await open("Lucas Petit");
    const options = within(list).getAllByRole("option");
    expect(options).toHaveLength(active.length + 1);
    expect(options[0]).toHaveTextContent("Aucun");
    active.forEach((node, at) => {
      expect(options[at + 1]).toHaveTextContent(node.label);
    });
    // The focus is on the node held — none for this account — and the arrows walk from there.
    expect(options[0]).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}");
    expect(options[1]).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}{ArrowUp}{End}");
    expect(options.at(-1)).toHaveFocus();
    await userEvent.keyboard("{Home}{ArrowDown}");
    // Walking writes nothing.
    expect(writes(client)).toHaveLength(0);
    const node = active[0];
    await userEvent.keyboard("{Enter}");
    const petit = account("Petit");
    await waitFor(() => {
      expect(writes(client)).toEqual([
        [
          "PATCH /users/{user_id}",
          `/users/${petit.user_id}`,
          { org_node_id: node?.id, lock_version: petit.lock_version },
        ],
      ]);
    });
    await waitFor(() => {
      expect(screen.queryByRole("listbox")).toBeNull();
    });
  });

  it("lists the nodes in the rank the server gives, and does not sort them again by label [WF-REF-0070-A] [US-4590]", async () => {
    serve();
    const ranked = (example("org_nodes_ranked") as OrgNode[]).map((node) => ({
      id: node.org_node_id,
      code: node.code,
      label: node.label,
      level: node.level,
    }));
    render(accounts(true, users.items, undefined, ranked));
    const list = await open("Lucas Petit");
    const options = within(list).getAllByRole("option");
    // The purchasing is placed before the electrical design office: it is listed first.
    ranked.forEach((node, at) => {
      expect(options[at + 1]).toHaveTextContent(node.label);
    });
    expect(ranked.map((node) => node.code)).toEqual(["DT", "ACHATS", "BE-ELEC", "AT-CABL"]);
  });

  it("leaves the cell where it is when Tab or Escape is pressed in the list, Escape closing it [WF-IHM-0100-A] [US-3600]", async () => {
    render(accounts(true, users.items, undefined, active));
    const stops = () => [...grid().querySelectorAll("td[tabindex='0']")];
    for (const key of ["{Escape}", "{Tab}"]) {
      await open("Lucas Petit");
      const cell = listOf("Lucas Petit").closest<HTMLElement>("td");
      const before = stops();
      expect(before).toEqual([cell]);
      await userEvent.keyboard(key);
      // The active cell of the grid stays the cell of the list: the key moves nothing there.
      expect(stops()).toEqual(before);
      if (key === "{Escape}") {
        await waitFor(() => {
          expect(screen.queryByRole("listbox")).toBeNull();
        });
        expect(cell).toHaveFocus();
      }
    }
  });

  it("marks the button unavailable while a write of the row is under way, a choice asking nothing more [WF-IHM-0100-A]", async () => {
    const held = holdRoute("PATCH /users/{user_id}");
    const client = fakeClient(
      { "PATCH /me/preferences": "preferences", "PATCH /users/{user_id}": "user_renamed" },
      held.timing,
    );
    server.client = client;
    render(accounts(true, users.items, undefined, active));
    const button = listOf("Lucas Petit");
    expect(button).not.toHaveAttribute("aria-disabled");
    await choose(await open("Lucas Petit"), /Service des achats/);
    await waitFor(() => {
      expect(button).toHaveAttribute("aria-busy", "true");
    });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await choose(await open("Lucas Petit"), "Aucun");
    expect(writes(client)).toHaveLength(1);
    held.release();
    await waitFor(() => {
      expect(button).not.toHaveAttribute("aria-disabled");
    });
  });

  it("shows the node by its label, announces its list, and breaks no rule of accessibility", async () => {
    const { container } = render(accounts(true, users.items, undefined, active));
    expect(listOf("Alix Moreau")).toHaveTextContent(account("Moreau").org_node_label ?? "");
    expect(listOf("Alix Moreau")).toHaveAttribute("aria-haspopup", "listbox");
    expect(listOf("Lucas Petit")).toHaveTextContent("Aucun");
    await expectAccessible(container);
  });

  it("names its button by the account and the node it bears, or none [WF-IHM-0100-A] [US-3600]", () => {
    render(accounts(true, users.items, undefined, active));
    const label = account("Moreau").org_node_label ?? "";
    expect(label).not.toBe("");
    expect(listOf("Alix Moreau")).toHaveAccessibleName(
      `Rattachement de «\u00A0Alix Moreau\u00A0» : ${label}`,
    );
    expect(listOf("Lucas Petit")).toHaveAccessibleName(
      "Rattachement de «\u00A0Lucas Petit\u00A0» : Aucun",
    );
  });

  it("shows the node by its label, with no list, to a session that may not read the resources [US-3510]", () => {
    render(accounts(true, users.items, undefined, active, false));
    expect(within(grid()).queryByRole("button", { name: /^Rattachement de/ })).toBeNull();
    expect(within(grid()).getByText(account("Moreau").org_node_label ?? "")).toBeVisible();
  });

  it("writes the node chosen with the counter read, and says it", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts(true, users.items, undefined, active));
    await userEvent.click(listOf("Lucas Petit"));
    const list = await screen.findByRole("listbox");
    await choose(list, /Service des achats/);
    const petit = account("Petit");
    await waitFor(() => {
      expect(told().textContent).toContain("Rattachement de");
    });
    expect(writes(client)).toEqual([
      [
        "PATCH /users/{user_id}",
        `/users/${petit.user_id}`,
        { org_node_id: ACHATS, lock_version: petit.lock_version },
      ],
    ]);
  });

  it("removes the attachment by choosing none, which writes a null node, and writes nothing for the node already held", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts(true, users.items, undefined, active));
    let list = await open("Alix Moreau");
    expect(within(list).getByRole("option", { selected: true })).toHaveFocus();
    await choose(list, /Bureau d'études électricité/);
    expect(writes(client)).toHaveLength(0);
    list = await open("Alix Moreau");
    await choose(list, "Aucun");
    const moreau = account("Moreau");
    await waitFor(() => {
      expect(writes(client)).toHaveLength(1);
    });
    expect(writes(client)[0]).toEqual([
      "PATCH /users/{user_id}",
      `/users/${moreau.user_id}`,
      { org_node_id: null, lock_version: moreau.lock_version },
    ]);
  });

  it("shows a deactivated node the account stays attached to by its label, and does not offer it to the others [WF-REF-0010-A]", async () => {
    // Variant of the account of Lucas Petit: attached to a node deactivated since.
    const attached: User = {
      ...account("Petit"),
      org_node_id: inactive.org_node_id,
      org_node_label: inactive.label,
    };
    render(
      accounts(
        true,
        users.items.map((user) => (user.user_id === attached.user_id ? attached : user)),
        undefined,
        active,
      ),
    );
    expect(listOf("Lucas Petit")).toHaveTextContent(inactive.label);
    const list = await open("Lucas Petit");
    expect(within(list).getByRole("option", { name: inactive.label })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(within(list).getByRole("option", { selected: true })).toHaveTextContent(inactive.label);
    await userEvent.keyboard("{Escape}");
    const other = await open("Alix Moreau");
    expect(within(other).queryByText(inactive.label)).toBeNull();
  });

  it("offers the node to every account once it is reactivated, the account attached to it choosing it among the active ones [WF-REF-0150-A]", async () => {
    const attached: User = {
      ...account("Petit"),
      org_node_id: inactive.org_node_id,
      org_node_label: inactive.label,
    };
    const reactivated = [
      ...active,
      {
        id: inactive.org_node_id,
        code: inactive.code,
        label: inactive.label,
        level: inactive.level,
      },
    ];
    render(
      accounts(
        true,
        users.items.map((user) => (user.user_id === attached.user_id ? attached : user)),
        undefined,
        reactivated,
      ),
    );
    for (const name of ["Lucas Petit", "Alix Moreau"]) {
      const list = await open(name);
      // A string name matches the whole text of the option, where a pattern made of a code could
      // hold a special sign.
      const option = within(list).getByRole("option", {
        name: `${inactive.code} · ${inactive.label}`,
      });
      expect(option).not.toHaveAttribute("aria-disabled");
      await userEvent.keyboard("{Escape}");
    }
  });

  it.each([
    [
      "the node deactivated between the reading and the choice",
      {
        code: "VALIDATION_FAILED",
        status: 422,
        fields: [{ pointer: "/org_node_id", code: "INACTIVE_REFERENCE_OBJECT" }],
      } satisfies Problem & { status: 422 },
      "Cet élément du référentiel est désactivé.",
    ],
    [
      "the account changed since it was read",
      { code: "STALE_LOCK_VERSION", status: 412 } satisfies Problem & { status: 412 },
      "refaites la modification si elle vaut encore.",
    ],
  ])(
    "tells in the region of the accounts the attachment the server refuses — %s —, the list back at the node read and the focus on its cell [WF-ADM-0030-A]",
    async (_, problem, said) => {
      const client = serve({ "PATCH /users/{user_id}": { problem } });
      render(accounts(true, users.items, undefined, active));
      const list = listOf("Lucas Petit");
      await choose(await open("Lucas Petit"), /Service des achats/);
      const alert = await screen.findByRole("alert");
      expect(alert.textContent).toContain(said);
      expect(alert.textContent).not.toContain("Les données saisies ne sont pas valides.");
      expect(writes(client)).toHaveLength(1);
      expect(list).toHaveTextContent("Aucun");
      expect(list).not.toHaveAttribute("aria-busy", "true");
      expect(told().textContent).toBe("");
      const cell = list.closest("td");
      await waitFor(() => {
        expect(cell?.contains(document.activeElement)).toBe(true);
      });
    },
  );

  it("shows an anonymised account attached to a node by its label alone, read only, for a session that may modify the accounts [WF-ADM-0030-A]", () => {
    const [anonymised] = (example("users_anonymized") as { items: User[] }).items;
    if (anonymised?.org_node_label == null) {
      throw new Error("the example holds an anonymised account attached to a node");
    }
    render(accounts(true, [anonymised], undefined, active));
    expect(screen.queryByRole("button", { name: /^Rattachement de/ })).toBeNull();
    expect(within(grid()).getByText(anonymised.org_node_label)).toBeInTheDocument();
  });

  it("reads the attachment only for a session that may not modify the accounts", () => {
    render(accounts(false, users.items, undefined, active));
    expect(screen.queryByRole("button", { name: /^Rattachement de/ })).toBeNull();
    expect(within(grid()).getByText("Bureau d'études électricité")).toBeInTheDocument();
  });
});
