// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { updateDisplay } from "@/api/actions/preferences";
import type { ApiClient } from "@/api/client";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import type { components } from "@/api/generated/schema";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { atCommit } from "@/test/committed";
import { heldLink } from "@/test/held-link";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { browserOffline } from "@/test/offline";

import { AvatarForm } from "./avatar-form";
import { AvatarPicture } from "./avatar-picture";
import type { Me } from "./me";
import { PreferencesForm } from "./preferences-form";

// The server of Next, as far as the forms need it: the fake back behind serverClient, and the
// refresh a server action asks for, which renders the page again.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
// The router of the page, whose refresh a test makes a reading held (`held-reading.tsx`).
const router = vi.hoisted(() => ({ refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
// The server action of the preferences as it is, save where a test makes it reject.
vi.mock("@/api/actions/preferences", async (original) => {
  const actual = await original<typeof import("@/api/actions/preferences")>();
  return { ...actual, updateDisplay: vi.fn(actual.updateDisplay) };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/account",
  useSearchParams: () => new URLSearchParams(),
}));

const PREFERENCES = "PATCH /me/preferences";
// The eight bytes that open every PNG file, standing for an image.
const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
// The largest avatar the installation admits: two megabytes.
const { avatar_max_bytes: MAX_BYTES } = example(
  "installation",
) as components["schemas"]["Installation"];

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** A page in French, as the shell hands it its texts. */
function inFrench(page: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      {page}
    </NextIntlClientProvider>
  );
}

/**
 * Serve the fake back, its answers held until the test lets them go: what the screen shows while
 * a request is under way.
 */
function holding(answers: FakeAnswers): () => void {
  const answer = held();
  server.client = fakeClient(answers, answer.timing);
  return () => {
    answer.release();
  };
}

/** The bodies sent to an operation. */
function sent(client: FakeClient, route: string): unknown[] {
  return client.calls.filter((call) => call.route === route).map((call) => call.body);
}

beforeEach(() => {
  router.refresh.mockReset();
  refresh.mockReset();
  forgetMessages();
});

beforeEach(browserOffline);

describe("the preferences on the screen of the account", () => {
  it("records the language and the mode chosen, the same fields the menu of the account writes", async () => {
    const client = serve({ [PREFERENCES]: "preferences_dark" });
    const { container } = render(
      inFrench(<PreferencesForm language="default" theme="default" patterns={false} />),
    );
    await expectAccessible(container);
    const language = screen.getByRole("radiogroup", { name: "Langue" });
    const mode = screen.getByRole("radiogroup", { name: "Mode d’affichage" });
    expect(within(language).getByRole("radio", { name: "Langue du navigateur" })).toBeChecked();

    await userEvent.click(within(language).getByRole("radio", { name: "English" }));
    await userEvent.click(within(mode).getByRole("radio", { name: "Sombre" }));
    // Choosing sends nothing: the preferences go when the user saves them.
    expect(sent(client, PREFERENCES)).toEqual([]);
    // Whether the form was still busy in the commit that told the choice saved: the request over,
    // never while it holds the values (#1484).
    const form = container.querySelector("form") ?? container;
    const busyWhenTold = atCommit(
      form,
      () => form.textContent.includes("Vos préférences sont enregistrées."),
      () => form.getAttribute("aria-busy"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Vos préférences sont enregistrées.");
    });
    expect(busyWhenTold.stop()).toEqual(["false"]);

    expect(sent(client, PREFERENCES)).toEqual([
      { language: "en", theme: "dark", chart_series_patterns: false },
    ]);
    expect(refresh).toHaveBeenCalledOnce();
    // Kept in the history of the messages (#1043), by an effect of the commit that tells it.
    await waitFor(() => {
      expect(readMessages().messages).toEqual([
        expect.objectContaining({
          tone: "success",
          sentence: "Vos préférences sont enregistrées.",
        }),
      ]);
    });
  });

  it("sends the mode alone when the language is left as it was: the language goes to the identity provider (#877)", async () => {
    const client = serve({ [PREFERENCES]: "preferences_dark" });
    render(inFrench(<PreferencesForm language="fr" theme="default" patterns={false} />));
    await userEvent.click(screen.getByRole("radio", { name: "Sombre" }));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(sent(client, PREFERENCES)).toEqual([{ theme: "dark", chart_series_patterns: false }]);
  });

  it("offers the patterns of the series of the charts beside the language and the mode, off until the account asks for them, and records them in its own preferences [WF-ADM-0040-A]", async () => {
    const client = serve({ [PREFERENCES]: "preferences_chart_series_patterns" });
    const { container } = render(
      inFrench(<PreferencesForm language="default" theme="default" patterns={false} />),
    );
    const form = container.querySelector("form") ?? container;
    // In the same form as the language and the mode, after them.
    const groups = [...form.querySelectorAll("fieldset fieldset legend")].map(
      (legend) => legend.textContent,
    );
    expect(groups).toEqual(["Langue", "Mode d’affichage", "Graphiques"]);
    const patterns = screen.getByRole("switch", { name: "Motifs des séries" });
    expect(patterns).not.toBeChecked();
    expect(patterns).toHaveAccessibleDescription(
      "Distingue les séries d’un graphique par un motif ou un symbole en plus de leur couleur, à l’écran et dans l’image exportée.",
    );

    await userEvent.click(patterns);
    expect(patterns).toBeChecked();
    // Turning it sends nothing: the preferences go when the user saves them.
    expect(sent(client, PREFERENCES)).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Vos préférences sont enregistrées.");
    });
    // The preferences of the account of the session, the only ones the operation writes: no
    // account is named, no other can be.
    expect(client.calls.map((call) => call.route)).toEqual([PREFERENCES]);
    expect(sent(client, PREFERENCES)).toEqual([{ theme: "default", chart_series_patterns: true }]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("sends nothing while the keyboard moves through the values", async () => {
    const client = serve({ [PREFERENCES]: "preferences" });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    await userEvent.tab();
    expect(screen.getByRole("radio", { name: "Langue du navigateur" })).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getByRole("radio", { name: "English" })).toHaveFocus();
    await userEvent.keyboard(" ");
    expect(screen.getByRole("radio", { name: "English" })).toBeChecked();
    expect(sent(client, PREFERENCES)).toEqual([]);
  });

  it("holds the values while the choice is recorded, so that none chosen meanwhile is lost", async () => {
    const answer = holding({ [PREFERENCES]: "preferences" });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    await userEvent.click(screen.getByRole("radio", { name: "English" }));
    const save = screen.getByRole("button", { name: "Enregistrer" });
    await userEvent.click(save);

    expect(screen.getByRole("radio", { name: "Français" })).toBeDisabled();
    expect(screen.getByRole("radio", { name: "Sombre" })).toBeDisabled();
    expect(screen.getByRole("switch", { name: "Motifs des séries" })).toBeDisabled();
    // The button stays where the focus is, and does nothing more meanwhile.
    expect(save).toHaveFocus();
    expect(save).toHaveAttribute("aria-disabled", "true");

    answer();
    await waitFor(() => {
      expect(screen.getByRole("radio", { name: "Français" })).toBeEnabled();
    });
    expect(screen.getByRole("radio", { name: "English" })).toBeChecked();
  });

  it("starts again from the preferences a new render gives: those saved, or those chosen in the menu", () => {
    const view = render(
      inFrench(<PreferencesForm language="default" theme="default" patterns={false} />),
    );
    view.rerender(inFrench(<PreferencesForm language="fr" theme="light" patterns />));
    expect(screen.getByRole("radio", { name: "Français" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "Clair" })).toBeChecked();
    expect(screen.getByRole("switch", { name: "Motifs des séries" })).toBeChecked();
  });

  it("says a deactivated account instead of leading to the sign-in page, which would loop", async () => {
    serve({ [PREFERENCES]: { problem: { code: "ACCOUNT_DEACTIVATED", status: 401 } } });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    await userEvent.click(screen.getByRole("radio", { name: "Français" }));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Ce compte est désactivé ; contactez un administrateur.");
    expect(within(alert).queryByRole("link", { name: "Se connecter" })).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("leads to the sign-in page when the session is gone, and keeps the choice", async () => {
    serve({ [PREFERENCES]: { problem: { code: "SESSION_EXPIRED", status: 401 } } });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    await userEvent.click(screen.getByRole("radio", { name: "Français" }));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      "/login?next=%2Faccount",
    );
    expect(screen.getByRole("radio", { name: "Français" })).toBeChecked();
    expect(refresh).not.toHaveBeenCalled();
  });
  it("holds a link clicked while the choice is recorded, and does not follow it when the session is gone: the refusal is told under the form (#688)", async () => {
    const release = holding({
      [PREFERENCES]: { problem: { code: "SESSION_EXPIRED", status: 401 } },
    });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    const link = heldLink();
    try {
      await userEvent.click(screen.getByRole("radio", { name: "Français" }));
      await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
      link.click();
      await act(async () => {
        release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
      const alert = await screen.findByRole("alert");
      expect(within(alert).getByRole("link", { name: "Se connecter" })).toBeInTheDocument();
      expect(link.followed).not.toHaveBeenCalled();
    } finally {
      link.remove();
    }
  });

  it("says the service out of reach when the server action itself fails, rather than lose the choice", async () => {
    // The browser cannot reach the server of Next: its fetch of the action rejects.
    serve({});
    vi.mocked(updateDisplay).mockRejectedValueOnce(new TypeError("Failed to fetch"));
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />));
    await userEvent.click(screen.getByRole("radio", { name: "Français" }));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect((await screen.findByRole("alert")).textContent).toBe(CATALOGUES.fr.outcome.unreachable);
    expect(screen.getByRole("radio", { name: "Français" })).toBeChecked();
  });
});

describe("the preferences, a write whose connection was lost once sent (US-2240)", () => {
  it("holds the save, aria-disabled, until the screen has been read anew, then gives it back (US-2240)", async () => {
    serve({});
    holdReading(router.refresh);
    vi.mocked(updateDisplay).mockResolvedValueOnce({ kind: "unreachable", sent: true });
    render(inFrench(<PreferencesForm language="default" theme="default" patterns={false} />), {
      wrapper: Reading,
    });
    const save = screen.getByRole("button", { name: "Enregistrer" });
    await userEvent.click(screen.getByRole("radio", { name: "Français" }));
    await userEvent.click(save);
    expect(await screen.findByRole("alert")).toHaveTextContent("a pu aboutir");
    // The screen not yet read anew: the save waits, and a press sends nothing more.
    expect(save).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(save);
    expect(updateDisplay).toHaveBeenCalledTimes(1);
    expect(router.refresh).toHaveBeenCalledOnce();

    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    expect(save).toHaveAttribute("aria-disabled", "false");
  });
});

describe("the avatar of the account", () => {
  it("puts the PNG or JPEG image chosen, and says it is saved [WF-ADM-0080-A]", async () => {
    const client = serve({ "PUT /me/avatar": { status: 204 } });
    const { container } = render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    await expectAccessible(container);
    const upload = screen.getByRole("button", { name: "Déposer l’image" });
    expect(upload).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("button", { name: "Retirer l’avatar" })).toBeNull();

    await userEvent.upload(
      screen.getByLabelText("Image PNG ou JPEG"),
      new File([PNG], "camille.png", { type: "image/png" }),
    );
    await userEvent.click(upload);

    const [body] = sent(client, "PUT /me/avatar");
    expect(body).toBeInstanceOf(Blob);
    expect((body as Blob).type).toBe("image/png");
    expect(refresh).toHaveBeenCalledOnce();
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Votre avatar est enregistré.");
    });
    // Kept in the history of the messages (#1043), by an effect of the commit that tells it.
    await waitFor(() => {
      expect(readMessages().messages).toEqual([
        expect.objectContaining({ tone: "success", sentence: "Votre avatar est enregistré." }),
      ]);
    });
    await waitFor(() => {
      expect(upload).toHaveAttribute("aria-disabled", "true");
    });
  });

  it("says a file of another kind is no avatar, rather than send what the API would refuse", async () => {
    const client = serve({ "PUT /me/avatar": { status: 204 } });
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    const field = screen.getByLabelText("Image PNG ou JPEG");
    await userEvent.upload(field, new File([PNG], "camille.gif", { type: "image/gif" }), {
      applyAccept: false,
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Choisissez une image PNG ou JPEG.");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription(
      "Une image de 2\u00A0mégaoctets au plus. Choisissez une image PNG ou JPEG.",
    );
    const upload = screen.getByRole("button", { name: "Déposer l’image" });
    expect(upload).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(upload);
    expect(client.calls).toEqual([]);
  });

  it("holds the choice of an image while one is sent", async () => {
    const answer = holding({ "PUT /me/avatar": { status: 204 } });
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    const field = screen.getByLabelText("Image PNG ou JPEG");
    await userEvent.upload(field, new File([PNG], "camille.png", { type: "image/png" }));
    await userEvent.click(screen.getByRole("button", { name: "Déposer l’image" }));
    expect(field).toBeDisabled();

    answer();
    await waitFor(() => {
      expect(field).toBeEnabled();
    });
    expect(screen.getByRole("status")).toHaveTextContent("Votre avatar est enregistré.");
  });

  it("says the largest image the installation admits before one is chosen", () => {
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    expect(screen.getByLabelText("Image PNG ou JPEG")).toHaveAccessibleDescription(
      "Une image de 2\u00A0mégaoctets au plus.",
    );
  });

  it("refuses an image larger than the installation admits, says so, and sends nothing", async () => {
    const client = serve({ "PUT /me/avatar": { status: 204 } });
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    const field = screen.getByLabelText("Image PNG ou JPEG");
    const heavy = new Uint8Array(MAX_BYTES + 1);
    heavy.set(PNG);
    await userEvent.upload(field, new File([heavy], "camille.png", { type: "image/png" }));
    const refusal = "Cette image dépasse 2\u00A0mégaoctets\u00A0: choisissez-en une plus légère.";
    // The text content of an element reads every space as a plain one.
    expect(screen.getByRole("alert")).toHaveTextContent(refusal.replaceAll("\u00A0", " "));
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription(`Une image de 2\u00A0mégaoctets au plus. ${refusal}`);
    const upload = screen.getByRole("button", { name: "Déposer l’image" });
    expect(upload).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(upload);
    expect(client.calls).toEqual([]);

    // An image of the bound exactly is sent.
    await userEvent.upload(
      field,
      new File([heavy.subarray(0, MAX_BYTES)], "camille.png", { type: "image/png" }),
    );
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(upload);
    expect(sent(client, "PUT /me/avatar")).toHaveLength(1);
  });

  it("tells an image the API cannot decode, its refusal pointing at the whole body by /body [US-4500]", async () => {
    // The whole body refused is designated by `/body`, as any refusal by field: the form says it
    // by the sentence of its code, with no case of its own for the pointer (CTA-06).
    serve({
      "PUT /me/avatar": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [{ pointer: "/body", code: "VALIDATION_FAILED" }],
        },
      },
    });
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    await userEvent.upload(
      screen.getByLabelText("Image PNG ou JPEG"),
      new File([PNG], "camille.png", { type: "image/png" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Déposer l’image" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      CATALOGUES.fr.errors.VALIDATION_FAILED,
    );
    expect(refresh).not.toHaveBeenCalled();
  });

  it("tells an image the API finds too large", async () => {
    serve({ "PUT /me/avatar": { problem: { code: "FILE_TOO_LARGE", status: 413 } } });
    render(inFrench(<AvatarForm hasAvatar={false} maxBytes={MAX_BYTES} />));
    await userEvent.upload(
      screen.getByLabelText("Image PNG ou JPEG"),
      new File([PNG], "camille.jpg", { type: "image/jpeg" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Déposer l’image" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Le fichier dépasse la taille admise.",
    );
    expect(refresh).not.toHaveBeenCalled();
  });

  it("withdraws the avatar the account has, and says it is withdrawn [WF-ADM-0080-A]", async () => {
    const client = serve({ "DELETE /me/avatar": { status: 204 } });
    const { container } = render(inFrench(<AvatarForm hasAvatar maxBytes={MAX_BYTES} />));
    // Whether the form was still busy in the commit that told the avatar withdrawn: the request
    // over, never while its fieldset is inactive, the choice of an image refusing the focus
    // (#1484).
    const form = container.querySelector("form") ?? container;
    const busyWhenTold = atCommit(
      form,
      () => form.textContent.includes("Votre avatar est retiré."),
      () => form.getAttribute("aria-busy"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Retirer l’avatar" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Votre avatar est retiré.");
    });
    expect(busyWhenTold.stop()).toEqual(["false"]);
    expect(client.calls.map((call) => call.route)).toEqual(["DELETE /me/avatar"]);
    expect(refresh).toHaveBeenCalledOnce();
    // Its button goes with the avatar: the focus goes to the choice of an image, by an effect of
    // the commit that tells it.
    await waitFor(() => {
      expect(screen.getByLabelText("Image PNG ou JPEG")).toHaveFocus();
    });
  });
  it("holds a link clicked while the avatar is withdrawn, and does not follow it when the server refuses (#688)", async () => {
    const release = holding({
      "DELETE /me/avatar": { problem: { code: "SESSION_EXPIRED", status: 401 } },
    });
    render(inFrench(<AvatarForm hasAvatar maxBytes={MAX_BYTES} />));
    const link = heldLink();
    try {
      await userEvent.click(screen.getByRole("button", { name: "Retirer l’avatar" }));
      link.click();
      await act(async () => {
        release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
      const alert = await screen.findByRole("alert");
      expect(within(alert).getByRole("link", { name: "Se connecter" })).toBeInTheDocument();
      expect(link.followed).not.toHaveBeenCalled();
    } finally {
      link.remove();
    }
  });
});

describe("the picture of the avatar", () => {
  it("shows the image the route of the front relays, named by the version of the avatar and after the account, once loaded [US-4600]", async () => {
    const account = example("me_with_avatar") as Me;
    // happy-dom loads an image without decoding it: its width, which says a browser decoded it,
    // is given here.
    const decoded = vi
      .spyOn(window.HTMLImageElement.prototype, "naturalWidth", "get")
      .mockReturnValue(96);
    render(inFrench(<AvatarPicture account={account} />));
    const image = await screen.findByRole("img", { name: "Camille Martin" });
    // The page holds the address of the image, never the image itself.
    expect(image).toHaveAttribute("src", `/users/${account.user_id}/avatar?v=1`);
    expect(screen.queryByText("CM")).toBeNull();
    decoded.mockRestore();
  });

  it("shows the initials of an account without an image, its default image, and asks for none [WF-ADM-0080-A]", () => {
    render(inFrench(<AvatarPicture account={example("me") as Me} />));
    expect(screen.getByText("CM")).toBeInTheDocument();
    expect(screen.getByText("Aucune image : vos initiales en tiennent lieu.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });
});
