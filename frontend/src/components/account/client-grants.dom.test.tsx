// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";

import { ClientGrants } from "./client-grants";
import type { ClientGrant } from "./grants";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: () => undefined }),
  usePathname: () => "/account",
  useSearchParams: () => new URLSearchParams(),
}));

const REVOKE = "DELETE /me/client-grants/{client_id}";
const GRANTS = example("client_grants") as ClientGrant[];
const ASSISTANT = "Retirer l’accord à Assistant de planning";
const SHEET = "Retirer l’accord à tableur-devis";
const DONE = "L’accord à Assistant de planning est retiré.";
const UNAVAILABLE = {
  problem: {
    code: "COMPONENT_UNAVAILABLE",
    status: 503,
    params: { component: "identity_provider" },
  },
} as const;

function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

function card(grants: readonly ClientGrant[]) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <ClientGrants grants={grants} />
    </NextIntlClientProvider>
  );
}

/** Press the withdrawal of a client, then confirm it in its dialog. */
async function withdraw(user: ReturnType<typeof userEvent.setup>, name: string) {
  await user.click(screen.getByRole("button", { name }));
  const dialog = await screen.findByRole("alertdialog");
  await user.click(within(dialog).getByRole("button", { name: "Retirer l’accord" }));
}

/** Whether a status says the sentence. */
function announced(sentence: string): boolean {
  return screen.queryAllByRole("status").some((status) => status.textContent === sentence);
}

beforeEach(() => {
  refresh.mockReset();
});

describe("the withdrawal of the agreement given to a client [US-5280]", () => {
  it("asks first, says what it does, and sends nothing when kept [US-5280]", async () => {
    const user = userEvent.setup();
    const client = serve({});
    render(card(GRANTS));

    await user.click(screen.getByRole("button", { name: ASSISTANT }));
    const dialog = await screen.findByRole("alertdialog", {
      name: "Retirer l’accord à Assistant de planning ?",
    });
    expect(dialog).toHaveTextContent("Votre session dans Waterfall continue.");
    await expectAccessible(dialog);
    await user.click(within(dialog).getByRole("button", { name: "Conserver" }));

    expect(client.calls).toEqual([]);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: ASSISTANT })).toHaveFocus();
    });
  });

  it("withdraws it from the client chosen, says so, and gives the focus to the list once its row is gone [WF-SEC-0020-A]", async () => {
    const user = userEvent.setup();
    const client = serve({ [REVOKE]: { status: 204 } });
    const view = render(card(GRANTS));

    await withdraw(user, ASSISTANT);

    await waitFor(() => {
      expect(announced(DONE)).toBe(true);
    });
    expect(client.calls.map((call) => call.path)).toEqual(["/me/client-grants/assistant-planning"]);
    expect(refresh).toHaveBeenCalledOnce();
    // The page read anew no longer holds the row, which had the focus.
    view.rerender(card(GRANTS.slice(1)));
    expect(screen.queryByRole("button", { name: ASSISTANT })).toBeNull();
    expect(screen.getByRole("group", { name: "Clients autorisés" })).toHaveFocus();
  });

  it("waits on its row until answered, the others still offered [US-5280]", async () => {
    const user = userEvent.setup();
    const answer = held();
    const client = fakeClient({ [REVOKE]: { status: 204 } }, answer.timing);
    server.client = client;
    render(card(GRANTS));

    await withdraw(user, ASSISTANT);
    const button = screen.getByRole("button", { name: ASSISTANT });
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: SHEET })).toHaveAttribute("aria-busy", "false");
    await user.click(button);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(announced(DONE)).toBe(false);

    await act(async () => {
      answer.release();
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(button).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(1);
  });

  it("does not say done what the provider does not record, and keeps the client listed [US-5280]", async () => {
    const user = userEvent.setup();
    serve({ [REVOKE]: UNAVAILABLE });
    render(card(GRANTS));

    await withdraw(user, ASSISTANT);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Un composant du service est indisponible.",
    );
    expect(announced(DONE)).toBe(false);
    expect(screen.getByRole("button", { name: ASSISTANT })).toHaveAttribute("aria-busy", "false");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("says an agreement already withdrawn elsewhere as such [US-5280]", async () => {
    const user = userEvent.setup();
    serve({ [REVOKE]: { problem: { code: "NOT_FOUND", status: 404 } } });
    render(card(GRANTS));

    await withdraw(user, ASSISTANT);

    await waitFor(() => {
      expect(announced("Assistant de planning n’avait déjà plus votre accord.")).toBe(true);
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(refresh).toHaveBeenCalledOnce();
  });
});
