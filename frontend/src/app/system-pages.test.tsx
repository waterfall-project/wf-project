// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { SCREEN } from "@/components/shell/page-header";
import { UNREACHABLE_DIGEST } from "@/components/system/failure";
import { CATALOGUES } from "@/i18n/catalogues";
import { SIGN_IN_REFUSED_COOKIE } from "@/session/tokens";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";
import { cookieJar } from "@/test/session";

import GlobalError from "./global-error";
import NotFound from "./not-found";

const server = vi.hoisted(
  (): { client: FakeClient | undefined; cookies: Record<string, string> } => ({
    client: undefined,
    cookies: {},
  }),
);

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/headers", () => ({ cookies: () => Promise.resolve(cookieJar(server.cookies)) }));
// The address shown, a screen with its query, which the sign-in comes back to.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams("states=active"),
}));

/** What a page says, its tags left out: the texts a reader reads, one space apart. */
function text(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * The screen not found, for a request whose session the API reads as it answers `getMe`, in a
 * browser that holds these cookies.
 */
async function notFound(
  me: NonNullable<FakeAnswers["GET /me"]>,
  cookies: Record<string, string> = {},
): Promise<string> {
  server.client = fakeClient({ "GET /me": me });
  server.cookies = cookies;
  const screen = await NotFound();
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      {screen}
    </NextIntlClientProvider>,
  );
}

describe("the screen not found", () => {
  it("says the address leads to nothing the user may consult, whether it exists or not, and leads home", async () => {
    const html = await notFound("me");
    expect(text(html)).toBe(
      "Introuvable Cette adresse ne mène à rien que vous puissiez consulter. Retour à l’accueil",
    );
    expect(html).toMatch(
      /^<main[^>]*>.*<h1[^>]*><svg[^>]*aria-hidden="true".*<\/svg>Introuvable<\/h1>/,
    );
    expect(html).toMatch(/<a class="[^"]*" href="\/"><svg[^>]*aria-hidden="true"/);
  });

  it.each([
    ["for an open session", "me"],
    ["for a session refused", { problem: { code: "SESSION_REVOKED", status: 401 } }],
  ] as const)(
    "is set in the airy column, its title at the size of the airy ones, %s (US-2130)",
    async (_, me) => {
      const html = await notFound(me);
      expect(html.startsWith(`<main class="${SCREEN.airy}">`)).toBe(true);
      expect(/<div class="([^"]*)"><h1/.exec(html)?.[1]?.split(" ")).toContain("text-xl");
      expect(html).not.toContain("bg-primary");
    },
  );

  it("says the same when the session cannot be read, the API out of reach: nothing to sign in to", async () => {
    const html = await notFound({ problem: { code: "COMPONENT_UNAVAILABLE", status: 503 } });
    expect(text(html)).toBe(
      "Introuvable Cette adresse ne mène à rien que vous puissiez consulter. Retour à l’accueil",
    );
  });

  it("without a session, asks for one and offers the sign-in page, which comes back to the address shown, the home included — never « not found » (#1000) [WF-SEC-0020-A]", async () => {
    const html = await notFound({ problem: { code: "SESSION_REQUIRED", status: 401 } });
    expect(text(html)).toBe(
      "Session requise L’écran demande une session ouverte : connectez-vous, vous y reviendrez ensuite. " +
        "Se connecter",
    );
    expect(html).toMatch(/<h1[^>]*><svg[^>]*aria-hidden="true".*<\/svg>Session requise<\/h1>/);
    expect(html).toContain(`href="/login?next=${encodeURIComponent("/?states=active")}"`);
    expect(html).not.toContain("Retour à l’accueil");
  });

  it("without a session just after a sign-in the realm refused, says the refusal in place of « Session requise », and offers to sign in again by a link [WF-SEC-0020-A]", async () => {
    const html = await notFound(
      { problem: { code: "SESSION_REQUIRED", status: 401 } },
      { [SIGN_IN_REFUSED_COOKIE]: "1" },
    );
    expect(text(html)).toBe(
      "Connexion refusée Le fournisseur d’identité a refusé la connexion : recommencez, et si le " +
        "refus se répète, contactez un administrateur. Se connecter",
    );
    expect(html).toMatch(/<h1[^>]*><svg[^>]*aria-hidden="true".*<\/svg>Connexion refusée<\/h1>/);
    expect(html).toContain(`href="/login?next=${encodeURIComponent("/?states=active")}"`);
    // A session closed is said as such, the cookie of a refusal or not.
    const closed = await notFound(
      { problem: { code: "SESSION_REVOKED", status: 401 } },
      { [SIGN_IN_REFUSED_COOKIE]: "1" },
    );
    expect(closed).toContain("Session fermée");
  });

  it("for a session closed, says so and offers a sign-in that asks for the identifiers again (#855) [WF-SEC-0020-A]", async () => {
    const html = await notFound({ problem: { code: "SESSION_REVOKED", status: 401 } });
    expect(html).toMatch(/<h1[^>]*><svg[^>]*aria-hidden="true".*<\/svg>Session fermée<\/h1>/);
    expect(text(html)).toContain("saisissant à nouveau vos identifiants");
    expect(html).toContain(
      `href="/login?next=${encodeURIComponent("/?states=active")}&amp;reauthenticate=1"`,
    );
    expect(html).not.toContain("Introuvable");
  });

  it("for a session expired, asks for one without asking for the identifiers again (#855) [WF-SEC-0020-A]", async () => {
    const html = await notFound({ problem: { code: "SESSION_EXPIRED", status: 401 } });
    expect(html).toMatch(/<h1[^>]*><svg[^>]*aria-hidden="true".*<\/svg>Session requise<\/h1>/);
    expect(html).toContain(`href="/login?next=${encodeURIComponent("/?states=active")}"`);
    expect(html).not.toContain("reauthenticate");
  });

  it.each([
    ["ACCOUNT_DEACTIVATED", "Compte désactivé", false],
    ["ACCOUNT_NOT_ADMITTED", "Compte non admis", true],
  ] as const)(
    "for an account the API refuses (%s), says which, never « not found », and does not lead to the sign-in page, which would loop (#664)",
    async (code, title, signsOut) => {
      const html = await notFound({ problem: { code, status: 401 } });
      expect(html).toMatch(new RegExp(`<h1[^>]*><svg[^>]*aria-hidden="true".*</svg>${title}</h1>`));
      expect(html).not.toContain("Introuvable");
      expect(html).not.toContain("/login");
      // The way out of the session of the realm, for the account not admitted alone.
      expect(html.includes('href="/auth/sign-out"')).toBe(signsOut);
    },
  );
});

describe("the screen of failure of the root layout", () => {
  it("is a document of its own, in the reference language on the server, never a blank page", () => {
    const error = Object.assign(new Error("An error occurred."), { digest: UNREACHABLE_DIGEST });
    const html = renderToStaticMarkup(<GlobalError error={error} retry={vi.fn()} />);
    expect(html).toMatch(
      /^<html lang="fr" class="font-geist-sans"><head><title>Waterfall<\/title>/,
    );
    expect(text(html)).toBe(
      "Waterfall Service injoignable " +
        "Le service ne répond pas : l’écran n’a pas pu lire ses données. " +
        "Réessayez dans un instant. Réessayer",
    );
  });
});
