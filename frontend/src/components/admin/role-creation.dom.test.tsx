// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { dismissLeftRefusals } from "@/navigation/held-writes";
import { NO_AUDIT } from "@/test/accounts";
import { example } from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";

import { AccessRoleList } from "./account-lists";
import { ROLE_KEPT } from "./role-address";

// The server of Next, as far as the table of the roles needs it: the client behind serverClient,
// and the router whose refresh reads the page anew.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/admin/access-roles",
  useSearchParams: () => new URLSearchParams(),
}));

const roles = example("access_roles") as components["schemas"]["AccessRole"][];

/** The table of the roles, for a session that may modify them, read anew as Next holds it. */
function table() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress kept={ROLE_KEPT}>
        <Reading>
          <AccessRoleList
            roles={roles}
            query={{ sort: undefined, search: undefined, size: undefined }}
            preferences={undefined}
            filters={{
              predefined: undefined,
              holders: { min: undefined, max: undefined },
              audit: NO_AUDIT,
              authors: [],
            }}
            editable
          />
        </Reading>
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  forgetMessages();
  dismissLeftRefusals();
  router.refresh.mockReset();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the creation of a role, the list read anew", () => {
  it("waits, pressed again, until the list has been read anew after a creation whose connection was lost once sent [US-3420]", async () => {
    const lost = new TypeError("fetch failed", {
      cause: Object.assign(new Error("other side closed"), { code: "UND_ERR_SOCKET" }),
    });
    const send = vi.fn(() => Promise.reject(lost));
    server.client = createApiClient({ address: "http://localhost:4010", fetch: send });
    // The page as Next reads it anew: a transition that stays pending until the test lets it go.
    holdReading(router.refresh);
    render(table());
    await userEvent.click(screen.getByRole("button", { name: "Nouveau rôle" }));
    const dialog = await screen.findByRole("dialog", { name: "Création d’un rôle" });
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "CG");
    const create = within(dialog).getByRole("button", { name: "Créer" });
    await userEvent.click(create);

    expect(await screen.findByRole("alert")).toHaveTextContent("l’opération a pu aboutir");
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAttribute("aria-busy", "true");
    expect(dialog).toHaveAttribute("aria-busy", "true");
    expect(create.querySelector("[data-waiting]")).not.toBeNull();
    await userEvent.click(create);
    expect(send).toHaveBeenCalledOnce();

    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    expect(create).not.toHaveAttribute("aria-disabled");
    expect(create).toHaveAttribute("aria-busy", "false");
    expect(dialog).toHaveAttribute("aria-busy", "false");
    expect(create.querySelector("[data-waiting]")).toBeNull();
    expect(send).toHaveBeenCalledOnce();
  });

  it("shows the form busy while the creation is sent, before any reading [US-3420]", async () => {
    // A request that never answers: the creation stays sent, and nothing is read anew.
    const send = vi.fn(() => new Promise<Response>(() => undefined));
    server.client = createApiClient({ address: "http://localhost:4010", fetch: send });
    render(table());
    await userEvent.click(screen.getByRole("button", { name: "Nouveau rôle" }));
    const dialog = await screen.findByRole("dialog", { name: "Création d’un rôle" });
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "CG");
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));

    expect(send).toHaveBeenCalledOnce();
    expect(router.refresh).not.toHaveBeenCalled();
    expect(dialog).toHaveAttribute("aria-busy", "true");
    const sending = within(dialog).getByRole("button", { name: /Envoi/ });
    expect(sending).toHaveAttribute("aria-busy", "true");
    expect(sending.querySelector("[data-waiting]")).not.toBeNull();
  });
});
