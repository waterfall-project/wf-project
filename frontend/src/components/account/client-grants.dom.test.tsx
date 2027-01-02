// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { revokeClientGrant } from "@/api/actions/account";
import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";

import { ClientGrants } from "./client-grants";
import type { ClientGrant } from "./grants";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
// The page read anew by the browser, once a write was lost after it left.
const readAnew = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
// The server action as it is, save where a test makes its connection lost.
vi.mock("@/api/actions/account", async (original) => {
  const actual = await original<typeof import("@/api/actions/account")>();
  return { ...actual, revokeClientGrant: vi.fn(actual.revokeClientGrant) };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: readAnew }),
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
  readAnew.mockReset();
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

  it("withdraws it from the client chosen, says so, and gives the focus to the list once its row is gone [US-5280]", async () => {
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

  it("gives the focus to the list when a withdrawal lost once sent had been done [US-5280]", async () => {
    const user = userEvent.setup();
    serve({});
    vi.mocked(revokeClientGrant).mockResolvedValueOnce({ kind: "unreachable", sent: true });
    const view = render(card(GRANTS));

    await withdraw(user, ASSISTANT);

    expect(await screen.findByRole("alert")).toHaveTextContent("a pu aboutir");
    expect(screen.getByRole("button", { name: ASSISTANT })).toHaveFocus();
    await waitFor(() => {
      expect(readAnew).toHaveBeenCalledOnce();
    });
    // The list read anew no longer holds the row: the write had been done.
    view.rerender(card(GRANTS.slice(1)));
    expect(screen.getByRole("group", { name: "Clients autorisés" })).toHaveFocus();
  });

  it("dismisses the notice of a client gone from the list, the focus given to the list [US-5280]", async () => {
    const user = userEvent.setup();
    serve({});
    vi.mocked(revokeClientGrant).mockResolvedValueOnce({ kind: "unreachable", sent: true });
    const view = render(card(GRANTS));

    await withdraw(user, ASSISTANT);
    await screen.findByRole("alert");
    // No row left to try again from: the notice stays until dismissed.
    view.rerender(card(GRANTS.slice(1)));
    await user.click(
      within(screen.getByRole("alert")).getByRole("button", { name: "Fermer l’avis" }),
    );

    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("group", { name: "Clients autorisés" })).toHaveFocus();
  });

  it("keeps each refusal told, under the name of its client, when two withdrawals are under way [US-5280]", async () => {
    const user = userEvent.setup();
    const first = held();
    const second = held();
    server.client = fakeClient(
      { [REVOKE]: UNAVAILABLE },
      { hold: (_, index) => (index === 0 ? first.until : second.until) },
    );
    render(card(GRANTS));

    await withdraw(user, ASSISTANT);
    await withdraw(user, SHEET);
    await act(async () => {
      first.release();
      await Promise.resolve();
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("Assistant de planning");
    await act(async () => {
      second.release();
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(screen.getAllByRole("alert")).toHaveLength(2);
    });
    const [assistant, sheet] = screen.getAllByRole("alert");
    expect(assistant).toHaveTextContent(/^Assistant de planning.*indisponible/);
    expect(sheet).toHaveTextContent(/^tableur-devis.*indisponible/);
  });

  it("does not take a 404 of another code for an agreement already withdrawn [US-5280]", async () => {
    const user = userEvent.setup();
    serve({ [REVOKE]: { problem: { code: "INTERNAL_ERROR", status: 404 } } });
    render(card(GRANTS));

    await withdraw(user, ASSISTANT);

    expect(await screen.findByRole("alert")).toHaveTextContent("Assistant de planning");
    expect(announced("Assistant de planning n’avait déjà plus votre accord.")).toBe(false);
  });
});
