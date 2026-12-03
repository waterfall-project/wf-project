// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { account, accounts, grid, told, writes } from "@/test/accounts";
import { example, type FakeAnswers, fakeClient, type Problem } from "@/test/fixtures";

// The address of a local account, entered in its cell as its names are (US-3600, #4492, FAR-08):
// the server of Next as far as the screen needs it, the fake back answering with the examples.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/users",
  useSearchParams: () => new URLSearchParams(""),
}));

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

/** The cell of the address of an account, by the address it shows. */
function cellOf(email: string): HTMLElement {
  const cell = within(grid()).getByText(email).closest<HTMLElement>("[tabindex]");
  if (cell === null) {
    throw new Error(`no cell holds ${email}`);
  }
  return cell;
}

describe("the address of a local account, in its cell", () => {
  it("is entered as the names are, from the version read, for a local account alone [WF-ADM-0050-A] [US-3600]", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts());
    cellOf("lucas.petit@example.com").focus();
    await userEvent.keyboard("lucas.p@example.com{Enter}");
    const petit = account("Petit");
    await waitFor(() => {
      expect(writes(client)).toEqual([
        [
          "PATCH /users/{user_id}",
          `/users/${petit.user_id}`,
          { email: "lucas.p@example.com", lock_version: petit.lock_version },
        ],
      ]);
    });
    // The accounts of the directory and of an identity provider hold their address.
    for (const email of ["dominique.bernard@example.com", "sacha.lefevre@example.com"]) {
      cellOf(email).focus();
      await userEvent.keyboard("x@example.com{Enter}");
    }
    expect(writes(client)).toHaveLength(1);
  });

  it("tells the address changed, not an account renamed, once the write is answered [US-3600]", async () => {
    serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts());
    cellOf("lucas.petit@example.com").focus();
    await userEvent.keyboard("lucas.p@example.com{Enter}");
    await waitFor(() => {
      expect(told().textContent).toContain("Adresse de");
    });
    expect(told().textContent).toContain("changée");
    expect(told().textContent).not.toContain("renommé");
  });

  it("is bounded to 254 characters [WF-ADM-0050-A] [US-3600]", async () => {
    render(accounts());
    cellOf("lucas.petit@example.com").focus();
    await userEvent.keyboard("{Enter}");
    const input = await screen.findByRole("textbox");
    expect(input).toHaveAttribute("maxlength", "254");
  });

  it.each([
    [
      "an address another account holds (409 ALREADY_EXISTS)",
      {
        code: "ALREADY_EXISTS",
        status: 409,
        fields: [
          {
            pointer: "/email",
            code: "ALREADY_EXISTS",
            params: { conflicting_object_id: "01926f3a-7c00-7000-8000-000000000305" },
          },
        ],
      } satisfies Problem & { status: 409 },
    ],
    [
      "an account that holds a permission the session does not (403 PERMISSION_MISSING, US-3560)",
      example("user_email_outranking") as Problem & { status: 403 },
    ],
  ])(
    "tells %s in the region of the accounts, naming the cell, the address left as it was [US-3600]",
    async (_, problem) => {
      const client = serve({ "PATCH /users/{user_id}": { problem } });
      render(accounts());
      cellOf("lucas.petit@example.com").focus();
      await userEvent.keyboard("camille.martin@example.com{Enter}");
      const alert = await screen.findByRole("alert");
      // The cell says it: the refusal describes it, as it does a refusal of the value.
      const cell = cellOf("lucas.petit@example.com");
      await waitFor(() => {
        const described = cell.closest("td")?.getAttribute("aria-describedby") ?? "";
        expect(described).not.toBe("");
        expect(alert).toContainElement(document.getElementById(described.split(" ")[0] ?? ""));
      });
      expect(writes(client)).toHaveLength(1);
      expect(told().textContent).toBe("");
      expect(within(grid()).getByText("lucas.petit@example.com")).toBeInTheDocument();
    },
  );

  it("does not mark the cell refused for its value when the permission missing is users.write, lost in the course of the session, but tells the refusal in the region [US-3600]", async () => {
    // The example of the contract, the permission it names being the one the session lost.
    const lost = {
      ...(example("user_email_outranking") as Problem & { status: 403 }),
      params: { missing_permission: "users.write" },
    } satisfies Problem & { status: 403 };
    const client = serve({ "PATCH /users/{user_id}": { problem: lost } });
    render(accounts());
    cellOf("lucas.petit@example.com").focus();
    await userEvent.keyboard("camille.martin@example.com{Enter}");
    await screen.findByRole("alert");
    expect(writes(client)).toHaveLength(1);
    expect(
      cellOf("lucas.petit@example.com").closest("td")?.getAttribute("aria-describedby"),
    ).toBeNull();
  });
});
