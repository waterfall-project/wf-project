// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SignedOut } from "@/api/problem";
import { SCREEN } from "@/components/shell/page-header";
import { SESSION_REQUIRED_DIGEST } from "@/components/system/failure";
import { CATALOGUES } from "@/i18n/catalogues";
import { TIME_ZONE } from "@/i18n/format";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import AvatarPage, { generateMetadata as avatarMetadata } from "./avatar/page";
import AccountPage, { generateMetadata as accountMetadata } from "./page";
import { text } from "@/test/markup";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const client = fakeClient(server.answers);
    server.clients.push(client);
    return client;
  },
}));
// The forms read the screen anew when a write is lost once sent (`useReadAnew`, US-2240).
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: () => undefined }),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

/** Render a page in French, as the shell hands it its texts. */
function html(page: ReactNode): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone={TIME_ZONE}>
      {page}
    </NextIntlClientProvider>,
  );
}

/** The routes the pages called, in order. */
function routes(): string[] {
  return server.clients.flatMap((client) => client.calls.map((call) => call.path));
}

/** The value chosen in each choice of a page — the language, then the mode —, as Radix marks it. */
function choices(markup: string): (string | undefined)[] {
  return markup
    .split('role="radiogroup"')
    .slice(1)
    .map((group) => {
      const radios = group.match(/<button[^>]*role="radio"[^>]*>/g) ?? [];
      const checked = radios.find((radio) => radio.includes('aria-checked="true"'));
      return checked === undefined ? undefined : /value="([^"]*)"/.exec(checked)?.[1];
    });
}

beforeEach(() => {
  server.answers = {
    "GET /me": "me",
    "GET /installation": "installation",
    "GET /me/client-grants": "client_grants",
  };
  server.clients = [];
});

describe("the screen of the account", () => {
  it("says what the account is, and offers its preferences as the account holds them", async () => {
    const page = html(await AccountPage());
    expect(text(page)).toContain(
      "Informations du compte Nom CM Camille Martin Adresse électronique camille.martin@example.com Origine du compte Créé dans Waterfall",
    );
    // The name after its avatar, the initials of an account without one, hidden to the readers of
    // the screen, who read the name beside them [WF-ADM-0080-A].
    expect(page).toMatch(
      /<span[^>]*aria-hidden="true"[^>]*><span[^>]*>CM<\/span><\/span>Camille Martin/,
    );
    expect(text(page)).toContain("Préférences d’affichage");
    expect(choices(page)).toEqual(["default", "default"]);
    expect(page).toMatch(/<h1[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Mon compte<\/h1>/);
    expect([...page.matchAll(/<a [^>]*href="([^"]*)"/g)].map(([, href]) => href)).toEqual([
      "/account/avatar",
    ]);
    expect(routes()).toEqual(["/me", "/me/client-grants"]);
    expect(await accountMetadata()).toEqual({ title: "Mon compte — Waterfall" });
  });

  it.each([
    ["a local account, to its page at the realm, which holds its password", "me", true],
    ["an account of the directory, which has no password there to change", "me_directory", false],
  ] as const)("leads %s", async (_, me, offered) => {
    vi.stubEnv("WATERFALL_KEYCLOAK_ADDRESS", "https://keycloak.example/auth/");
    try {
      server.answers = { ...server.answers, "GET /me": me };
      const page = html(await AccountPage());
      const realm = "https://keycloak.example/auth/realms/waterfall/account";
      const links = [...page.matchAll(/<a [^>]*>/g)].map(([tag]) => tag);
      // Another site, in another tab, which gets no hold on this one.
      const apart = /^(?=.* target="_blank")(?=.* rel="[^"]*\b(noopener|noreferrer)\b)/;
      expect(links.filter((tag) => tag.includes(`href="${realm}"`))).toEqual(
        offered ? [expect.stringMatching(apart)] : [],
      );
      expect(text(page).includes("Ouvrir mon compte du fournisseur d’identité")).toBe(offered);
    } finally {
      vi.unstubAllEnvs();
    }
  });

  it("offers the preferences the account chose", async () => {
    server.answers = { ...server.answers, "GET /me": "me_english" };
    const page = html(await AccountPage());
    expect(choices(page)).toEqual(["en", "default"]);
  });

  it("leads to the sign-in page when the session is gone", async () => {
    server.answers = {
      ...server.answers,
      "GET /me": { problem: { code: "SESSION_EXPIRED", status: 401 } },
    };
    const failure = AccountPage();
    await expect(failure).rejects.toBeInstanceOf(SignedOut);
    await expect(failure).rejects.toMatchObject({ digest: SESSION_REQUIRED_DIGEST });
  });
});

describe("the clients the account has let act in its name [US-5280]", () => {
  const REVOKE = /<button[^>]*aria-label="(Retirer l’accord à [^"]*)"/g;

  it("names each by the name the provider gives, by its identifier otherwise, each to withdraw, and no other [US-5280]", async () => {
    const page = html(await AccountPage());
    expect(text(page)).toContain("Clients autorisés");
    expect([...page.matchAll(REVOKE)].map(([, label]) => label)).toEqual([
      "Retirer l’accord à Assistant de planning",
      "Retirer l’accord à tableur-devis",
    ]);
    expect([...page.matchAll(/<li[^>]*>/g)]).toHaveLength(2);
  });

  it("says the list empty to whoever accepted none [US-5280]", async () => {
    server.answers = { ...server.answers, "GET /me/client-grants": "client_grants_empty" };
    const page = html(await AccountPage());
    expect(text(page)).toContain("Vous n’avez donné votre accord à aucun client.");
    expect(page).not.toMatch(REVOKE);
  });

  it("says the list unread, never empty, when the identity provider does not answer, and shows the rest [US-5280]", async () => {
    server.answers = {
      ...server.answers,
      "GET /me/client-grants": {
        problem: {
          code: "COMPONENT_UNAVAILABLE",
          status: 503,
          params: { component: "identity_provider" },
        },
      },
    };
    const page = text(html(await AccountPage()));
    expect(page).toContain("La liste des clients autorisés ne peut pas être lue.");
    expect(page).not.toContain("à aucun client");
    expect(page).toContain("Préférences d’affichage");
  });

  it("greys the withdrawals for the public account [US-5280]", async () => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", "camille.martin@example.com");
    try {
      const page = html(await AccountPage());
      const buttons = [...page.matchAll(/<button[^>]*aria-label="Retirer l’accord[^>]*>/g)];
      expect(buttons).toHaveLength(2);
      for (const [button] of buttons) {
        expect(button).toContain('aria-disabled="true"');
        expect(button).toContain('aria-describedby="public-account-reason"');
      }
    } finally {
      vi.unstubAllEnvs();
    }
  });
});

describe("the screens of the account, in the charter (US-2130)", () => {
  it.each([
    ["the account", () => AccountPage(), true],
    ["its avatar", () => AvatarPage(), false],
  ])(
    "sets %s in the airy column, its title at the size of the airy ones, its commands outlined",
    async (_, open, hasCommands) => {
      const page = html(await open());
      expect(page.startsWith(`<main class="${SCREEN.airy}">`)).toBe(true);
      // Whatever the order of the classes of the title.
      expect(/<div class="([^"]*)"><h1/.exec(page)?.[1]?.split(" ")).toContain("text-xl");
      // The avatar has no command beside its title: the slot is there for the account alone.
      const commands = /data-slot="screen-commands"[^>]*>(.*?)<\/div>/.exec(page)?.[1];
      expect(commands !== undefined).toBe(hasCommands);
      expect(commands ?? "").not.toContain("bg-primary");
    },
  );
});

describe("the avatar of the account", () => {
  it("names the image of the account by its version, for the browser to read from the route of the front, and reads no image itself [US-4600]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_with_avatar" };
    const screen = await AvatarPage();
    const page = html(screen);
    // The image is the browser's to load (AvatarImage), from the route that relays it: the server
    // writes neither the image nor its address into the markup until then, only the initials.
    expect(page).not.toContain("data:image");
    expect(text(page)).toContain("CM");
    expect(screen.props).toMatchObject({ account: { has_avatar: true, avatar_version: 1 } });
    expect(routes()).toEqual(["/me", "/installation"]);
    expect(text(page)).not.toContain("Aucune image");
    expect(text(page)).toContain("Retirer l’avatar");
    expect(await avatarMetadata()).toEqual({ title: "Changer l’avatar — Waterfall" });
  });

  it("shows the initials of an account without an image, reads none, and offers nothing to withdraw", async () => {
    const page = html(await AvatarPage());
    expect(page).not.toMatch(/<img/);
    expect(text(page)).toContain("CM Aucune image : vos initiales en tiennent lieu.");
    expect(text(page)).not.toContain("Retirer l’avatar");
    expect(routes()).toEqual(["/me", "/installation"]);
    expect(page).toMatch(/<input[^>]*type="file"[^>]*accept="image\/png,image\/jpeg"/);
  });

  it("says the largest image the installation admits, as getInstallation gives it", async () => {
    const page = html(await AvatarPage());
    expect(text(page)).toContain("Image PNG ou JPEG Une image de 2 mégaoctets au plus.");
  });

  it("does not offer the form when the installation cannot be read: the screen of failure says so", async () => {
    server.answers = {
      ...server.answers,
      "GET /installation": { problem: { code: "COMPONENT_UNAVAILABLE", status: 503 } },
    };
    await expect(AvatarPage()).rejects.toMatchObject({ operation: "getInstallation" });
  });
});

describe("the screens of the public account, shared by its visitors", () => {
  const REASON = "Compte de démonstration partagé : ce réglage n’est pas modifiable.";

  beforeEach(() => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", "camille.MARTIN@example.com");
    vi.stubEnv("WATERFALL_KEYCLOAK_ADDRESS", "https://front.test/auth");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("says why under the title, and greys the preferences and the page at the realm", async () => {
    const page = html(await AccountPage());
    expect(text(page)).toContain(REASON);
    expect(page).toContain("<fieldset disabled");
    expect(page).not.toContain("/auth/realms/waterfall/account");
  });

  it("says why under the title, and greys the form of the avatar", async () => {
    const page = html(await AvatarPage());
    expect(text(page)).toContain(REASON);
    expect(page).toContain("<fieldset disabled");
  });

  it("changes nothing for another account", async () => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", "demo@example.com");
    for (const page of [html(await AccountPage()), html(await AvatarPage())]) {
      expect(text(page)).not.toContain("démonstration");
      expect(page).not.toContain("<fieldset disabled");
    }
    expect(html(await AccountPage())).toContain("/auth/realms/waterfall/account");
  });
});
