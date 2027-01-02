// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import type { PageSearchParams } from "@/navigation/context";
import {
  behindTheContract,
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
  type Route,
} from "@/test/fixtures";
import { buttons, instants, links, rows, sortable, text } from "@/test/markup";
import { queryOfCall } from "@/test/queries";

import SystemStatusPage, { generateMetadata as statusMetadata } from "../system/page";
import AccessRolesPage, { generateMetadata as rolesMetadata } from "./access-roles/page";
import UsersPage, { generateMetadata as usersMetadata } from "./users/page";

const server = vi.hoisted(
  (): {
    answers: FakeAnswers;
    clients: FakeClient[];
    behind: { readonly route: Route; readonly problem: Problem } | undefined;
  } => ({
    answers: {},
    clients: [],
    behind: undefined,
  }),
);

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const client = fakeClient(server.answers);
    server.clients.push(client);
    // A read the service, behind the contract, does not serve yet: answered what the contract no
    // longer declares for it.
    const behind = server.behind;
    return behind === undefined ? client : behindTheContract(client, behind.route, behind.problem);
  },
}));
// The path of the screen rendered, which the links of the client components keep.
const shown = vi.hoisted(() => ({ path: "/admin/users" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => shown.path,
  useSearchParams: () => new URLSearchParams(),
}));
// The session of the contract, some of its permissions withdrawn for a test: no example lacks the
// modification of the backups alone, and one would ripple through the accounts, the roles and the
// journal of the witness.
// The sizes of pages the account keeps, set for a test.
const kept = vi.hoisted((): { grids: Record<string, { page_size: number }> } => ({ grids: {} }));
const withdrawn = vi.hoisted(() => ({ permissions: [] as string[] }));
vi.mock("@/session/request", async (original) => {
  const actual = await original<typeof import("@/session/request")>();
  return {
    ...actual,
    requestSession: async () => {
      const session = await actual.requestSession();
      return session === undefined
        ? undefined
        : {
            ...session,
            display_preferences: {
              ...session.display_preferences,
              grids: { ...session.display_preferences?.grids, ...kept.grids },
            },
            permissions: session.permissions.filter(
              (permission) => !withdrawn.permissions.includes(permission),
            ),
          };
    },
  };
});
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const NOT_FOUND = { problem: { code: "NOT_FOUND", status: 404 } } as const;

/** Render a page of the administration in French, within the shell that follows the tasks. */
function rendered(page: unknown): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TaskTracker>{page as ReactNode}</TaskTracker>
    </NextIntlClientProvider>,
  );
}

/** The search parameters of an address. */
function searched(search: PageSearchParams = {}) {
  return { searchParams: Promise.resolve(search) };
}

/** The queries of the calls the pages made to an operation. */
function queriesOf(route: string) {
  return server.clients
    .flatMap((client) => client.calls)
    .filter((call) => call.route === route)
    .map((call) => queryOfCall(call.query));
}

beforeEach(() => {
  kept.grids = {};
  withdrawn.permissions = [];
  shown.path = "/admin/users";
  server.clients = [];
  server.behind = undefined;
  server.answers = {
    "GET /me": "me",
    "GET /users": "users",
    "GET /identity-syncs/latest": "identity_sync_report",
    "GET /identity-sync-schedule": "identity_sync_schedule",
    "GET /reference/org-nodes": "org_nodes",
    "GET /access-roles": "access_roles",
    "GET /permissions": "permissions",
    "GET /system/status": "system_status",
    "GET /backups": "backups",
    "GET /backup-schedule": "backup_schedule",
    "GET /external-backup-locations": "external_backup_locations",
  };
});

describe("the accounts", () => {
  it("title the tab with the function", async () => {
    expect((await usersMetadata()).title).toBe("Gestion des utilisateurs — Waterfall");
  });

  it("put the reading of the accounts of the identity provider in a section of that name, after the command creating a local account, its report read for it, its command offered [US-2100]", async () => {
    const page = rendered(await UsersPage(searched()));
    const card = page.indexOf('aria-label="Lecture des comptes du fournisseur d’identité"');
    expect(card).toBeGreaterThan(-1);
    expect(buttons(page)).toContain("Créer un compte local");
    expect(buttons(page)).toContain("Lire les comptes");
    // The command creating a local account first, the section of the reading then.
    expect(page.indexOf("Créer un compte local")).toBeLessThan(card);
    expect(text(page)).toContain("Dernière lecture achevée le");
    expect(queriesOf("GET /identity-syncs/latest")).toEqual([{}]);
  });

  it("read the periodicity of the reading of the accounts for the menu [WF-ADM-0070-A]", async () => {
    rendered(await UsersPage(searched()));
    expect(queriesOf("GET /identity-sync-schedule")).toEqual([{}]);
  });

  it("offer no command to create an account nor to read the accounts of the provider to a session that may not modify them, the card of the reading still there", async () => {
    server.answers = {
      ...server.answers,
      "GET /me": "me_estimator",
      "GET /identity-syncs/latest": NOT_FOUND,
    };
    const page = rendered(await UsersPage(searched()));
    expect(buttons(page)).not.toContain("Créer un compte local");
    expect(buttons(page)).not.toContain("Lire les comptes");
    expect(page).toContain('aria-label="Lecture des comptes du fournisseur d’identité"');
    expect(text(page)).toContain("Aucune lecture des comptes n’a encore abouti.");
  });

  it("present each account with its origin, its roles and its node as the server names them, deactivated ones listed, on a grid sorted by each of its columns [WF-IHM-0060-A]", async () => {
    // A session that may not modify the accounts: no column of commands.
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const page = rendered(await UsersPage(searched()));
    expect(rows(page, "Comptes utilisateurs")).toEqual([
      "Aucune ligne n’est sélectionnée N° Nom Prénom Adresse électronique Origine Rattachement Rôles d’habilitation État Créé le Créé par Modifié le Modifié par",
      "1 DB Bernard Dominique dominique.bernard@example.com Importé de l’annuaire Aucun Manager Actif La plateforme La plateforme",
      "2 SL Lefèvre Sacha sacha.lefevre@example.com Créé par le fournisseur d’identité Atelier de câblage Aucun rôle Actif La plateforme La plateforme",
      "3 CM Martin Camille camille.martin@example.com Créé dans Waterfall Aucun Direction de projet Actif La plateforme CM Camille Martin",
      "4 AM Moreau Alix alix.moreau@example.com Créé dans Waterfall Bureau d'études électricité Chef de projet Désactivé CM Camille Martin CM Camille Martin",
      "5 LP Petit Lucas lucas.petit@example.com Créé dans Waterfall Aucun Chiffreur Actif CM Camille Martin CM Camille Martin",
      "6 IR Roux Inès ines.roux@example.com Créé dans Waterfall Aucun Pilotage de projet Actif CM Camille Martin CM Camille Martin",
      "7 NV Vidal Noé noe.vidal@example.com Créé dans Waterfall Aucun Auditeur Actif CM Camille Martin CM Camille Martin",
      "7 comptes",
    ]);
    expect(sortable(page, "Comptes utilisateurs")).toEqual([
      "Nom",
      "Prénom",
      "Adresse électronique",
      "Origine",
      "Rattachement",
      "Rôles d’habilitation",
      "État",
      "Créé le",
      "Créé par",
      "Modifié le",
      "Modifié par",
    ]);
    // Each instant written for the browser to show in its local time.
    expect(instants(page)).toContain("2026-03-02T16:20:00Z");
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true" }]);
    expect(page).not.toContain("<nav");
  });

  it("offer the filters of the origins and of the node, the nodes in the order of the tree", async () => {
    const page = text(rendered(await UsersPage(searched())));
    expect(page).toContain("Filtrer par origine Toutes les origines");
    expect(page).toContain("Nœud d’organisation Tous les nœuds DT · Direction technique");
    expect(queriesOf("GET /reference/org-nodes")).toEqual([{}]);
  });

  it("ask the server for the sort, the search, the filters and the page the address names, under the names of the contract", async () => {
    await UsersPage(
      searched({
        sort_by: "org_node",
        sort_order: "desc",
        search: "Mor",
        origins: "identity_provider,local,unknown",
        org_node_id: "01926f3a-7c00-7000-8000-000000000471",
        offset: "50",
      }),
    );
    expect(queriesOf("GET /users")).toEqual([
      {
        include_inactive: "true",
        offset: "50",
        search: "Mor",
        origins: "local,identity_provider",
        org_node_id: "01926f3a-7c00-7000-8000-000000000471",
        sort_by: "org_node",
        sort_order: "desc",
      },
    ]);
  });

  it("ask no sort, no filter and the first page of an address whose values no server could take", async () => {
    await UsersPage(
      searched({ sort_by: "avatar", origins: "nowhere", org_node_id: "a.b", offset: "-3" }),
    );
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true" }]);
  });

  it("reads the accounts, with no node to choose and no error, when the service refuses the nodes (404, no resource_settings.read) [US-3500] [WF-ADM-0020-A]", async () => {
    // The reading of the nodes is under `resource_settings.read`: a role composed without it still
    // opens the accounts. Masking the attachment is US-3510.
    server.behind = { route: "GET /reference/org-nodes", problem: NOT_FOUND.problem };
    const page = text(rendered(await UsersPage(searched())));
    expect(page).toContain("Comptes utilisateurs");
    expect(page).toContain("dominique.bernard@example.com");
    expect(page).not.toContain("Not found");
    expect(page).not.toContain("DT · Direction technique");
  });

  it("offer the attachment of an account (its cell; the bar's « Rattacher à » is withdrawn with it) only with resource_settings.read, however users.write [US-3510] [WF-ADM-0020-A]", async () => {
    const offered = rendered(await UsersPage(searched()));
    expect(offered).toContain("Rattachement de");

    withdrawn.permissions = ["resource_settings.read"];
    const page = rendered(await UsersPage(searched()));
    // Still the session that modifies the accounts: only the attachment is withdrawn.
    expect(buttons(page)).toContain("Créer un compte local");
    expect(page).not.toContain("Rattachement de");
    expect(page).not.toContain("Rattacher à");
  });

  it("ignores the node an address names without resource_settings.read: not asked of the server, no chip built from it [US-3600] [WF-ADM-0020-A]", async () => {
    const node = "01926f3a-7c00-7000-8000-000000000471";
    const offered = text(rendered(await UsersPage(searched({ org_node_id: node }))));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true", org_node_id: node }]);
    expect(offered).toContain("DT · Direction technique");

    server.clients = [];
    withdrawn.permissions = ["resource_settings.read"];
    const page = text(rendered(await UsersPage(searched({ org_node_id: node }))));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true" }]);
    expect(page).not.toContain("Nœud d’organisation");
  });

  it("ask the server for the access roles the address names among those it gives, an identifier of none not asked [WF-IHM-0130-A] [US-0360]", async () => {
    const manager = "01926f3a-7c00-7000-8000-000000000702";
    const chief = "01926f3a-7c00-7000-8000-000000000703";
    server.answers = { ...server.answers, "GET /users": "users_by_access_role" };
    const page = text(
      rendered(
        await UsersPage(
          searched({
            access_role_ids: `${manager},01926f3a-7c00-7000-8000-000000000799,${chief},a.b`,
          }),
        ),
      ),
    );
    expect(queriesOf("GET /users")).toEqual([
      { include_inactive: "true", access_role_ids: `${chief},${manager}` },
    ]);
    expect(page).toContain("2 comptes");
  });

  it("ask the server for the state the address names, the deactivated accounts alone said as the server reads them [WF-IHM-0130-A] [US-0360]", async () => {
    server.answers = { ...server.answers, "GET /users": "users_inactive" };
    const page = text(rendered(await UsersPage(searched({ is_active: "false" }))));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true", is_active: "false" }]);
    expect(page).toContain("Moreau Alix alix.moreau@example.com");
    expect(page).toContain("1 compte");
    server.clients = [];
    await UsersPage(searched({ is_active: "maybe" }));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true" }]);
  });

  it("ask the server for the periods and the authors of the audit columns the address names, under the names of the contract, a value no server could take not asked [WF-IHM-0130-A] [US-0360]", async () => {
    server.answers = { ...server.answers, "GET /users": "users_created_by_platform" };
    const page = text(
      rendered(
        await UsersPage(
          searched({
            created_at_from: "2025-09-01T00:00:00Z",
            created_at_to: "2026-02-30T00:00:00Z",
            created_by_kind: "platform",
            updated_at_to: "2026-06-04T00:00:00Z",
            updated_by_user_id: "01926f3a-7c00-7000-8000-000000000301",
            updated_by_kind: "nobody",
          }),
        ),
      ),
    );
    expect(queriesOf("GET /users")).toEqual([
      {
        include_inactive: "true",
        created_at_from: "2025-09-01T00:00:00Z",
        created_by_kind: "platform",
        updated_at_to: "2026-06-04T00:00:00Z",
        updated_by_user_id: "01926f3a-7c00-7000-8000-000000000301",
      },
    ]);
    expect(page).toContain("3 comptes");
    // The authors chosen, named as the page names them: the menu is closed, it says the choice.
    expect(page).toContain("Créé par La plateforme");
    expect(page).toContain("Modifié par Camille Martin");
  });

  it("say at its field the end of a period the API refuses for preceding its start, the grid unread", async () => {
    server.answers = {
      ...server.answers,
      "GET /users": {
        problem: example("users_period_inverted") as Problem & { status: 422 },
      },
    };
    const page = rendered(
      await UsersPage(
        searched({
          created_at_from: "2026-03-01T00:00:00Z",
          created_at_to: "2026-01-01T00:00:00Z",
        }),
      ),
    );
    expect(page).not.toContain('aria-label="Comptes utilisateurs" role="grid"');
    expect(text(page)).toContain(text(CATALOGUES.fr.reference.boundsRefused));
    // Only the browser knows its time zone: the start is named once the page is hydrated.
    expect(text(page)).toContain(CATALOGUES.fr.grid.period.invertedUndated);
    expect(page).toMatch(/<input[^>]*aria-invalid="true"/);
  });

  it("say any refusal of the list in its place, even one that names no period, the filters kept, never an empty list", async () => {
    server.answers = {
      ...server.answers,
      "GET /users": {
        problem: {
          status: 422,
          code: "VALIDATION_FAILED",
          fields: [{ pointer: "/query/search", code: "VALUE_REQUIRED" }],
        },
      },
    };
    const page = rendered(await UsersPage(searched({ search: "x" })));
    expect(page).not.toContain('aria-label="Comptes utilisateurs" role="grid"');
    expect(text(page)).toContain(text(CATALOGUES.fr.reference.boundsRefused));
    expect(text(page)).toContain("Créé par Tous les auteurs");
    expect(text(page)).not.toContain("0 comptes");
    expect(text(page)).not.toContain(text(CATALOGUES.fr.admin.users.none));
  });

  it("ask the technical accounts alone by their origin, and name each by its label [WF-ADM-0210-A] [US-5290]", async () => {
    server.answers = { ...server.answers, "GET /users": "users_technical" };
    const page = rendered(await UsersPage(searched({ origins: "technical" })));
    expect(queriesOf("GET /users")[0]).toMatchObject({ origins: "technical" });
    expect(text(page)).toContain("Suivi des engagements");
    expect(text(page)).not.toContain("Compte anonymisé");
  });

  it("name a technical account chosen as an author that the page does not offer by its label [WF-ADM-0210-A] [US-5290] #7783", async () => {
    const technical = "01926f3a-7c00-7000-8000-000000000390";
    server.answers = {
      ...server.answers,
      "GET /users": { problem: example("users_period_inverted") as Problem & { status: 422 } },
      "GET /users/{user_id}": "user_technical",
    };
    const page = rendered(
      await UsersPage(
        searched({
          created_at_from: "2026-03-01T00:00:00Z",
          created_at_to: "2026-01-01T00:00:00Z",
          created_by_user_id: technical,
        }),
      ),
    );
    expect(text(page)).toContain("Créé par Suivi des engagements");
  });

  it("name an account chosen as an author that the page does not offer by its names, deactivated since, never by its identifier [WF-ADM-0060-A]", async () => {
    const vidal = "01926f3a-7c00-7000-8000-000000000307";
    server.answers = {
      ...server.answers,
      "GET /users": {
        problem: example("users_period_inverted") as Problem & { status: 422 },
      },
      "GET /users/{user_id}": "user_deactivated",
    };
    const page = rendered(
      await UsersPage(
        searched({
          created_at_from: "2026-03-01T00:00:00Z",
          created_at_to: "2026-01-01T00:00:00Z",
          created_by_user_id: vidal,
        }),
      ),
    );
    expect(text(page)).toContain("Créé par Noé Vidal");
    expect(text(page)).not.toContain(vidal);
    expect(
      server.clients
        .flatMap((client) => client.calls)
        .filter((call) => call.route === "GET /users/{user_id}")
        .map((call) => call.path),
    ).toEqual([`/users/${vidal}`]);
  });

  it("read no account chosen as an author that the page offers, and leave one the API does not find chosen by its identifier", async () => {
    const camille = "01926f3a-7c00-7000-8000-000000000301";
    const unknown = "01926f3a-7c00-7000-8000-000000000399";
    server.answers = { ...server.answers, "GET /users/{user_id}": NOT_FOUND };
    const page = text(
      rendered(
        await UsersPage(searched({ created_by_user_id: camille, updated_by_user_id: unknown })),
      ),
    );
    expect(queriesOf("GET /users/{user_id}")).toHaveLength(1);
    expect(page).toContain("Créé par Camille Martin");
    expect(page).toContain(`Modifié par ${unknown}`);
  });

  it("present an anonymised account under the neutral label, nowhere by its name nor its address, its reactivation and its anonymisation unavailable [WF-ADM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /users": "users_anonymized" };
    const page = rendered(await UsersPage(searched({ is_active: "false" })));
    expect(rows(page, "Comptes utilisateurs").slice(1, 2)).toEqual([
      "1 Compte anonymisé Créé dans Waterfall Bureau d'études électricité Chef de projet Condition non remplie : compte non anonymisé. Désactivé CM Camille Martin CM Camille Martin Anonymiser Condition non remplie : compte non anonymisé.",
    ]);
    expect(text(page)).not.toMatch(/Alix|Moreau|alix\.moreau/);
    // Its reactivation, on the switch of its state, and its anonymisation: both unavailable.
    expect(page).toMatch(
      /<[^>]*aria-label="Compte de «\u00a0Compte anonymisé\u00a0» actif"[^>]*aria-disabled="true"/,
    );
    expect(page).toMatch(
      /<[^>]*aria-label="Anonymiser «\u00a0Compte anonymisé\u00a0»"[^>]*aria-disabled="true"/,
    );
  });

  it("offer to a session that may not read the roles only « Sans rôle » to filter by access role, and ask no role of the service [WF-ADM-0180-A]", async () => {
    server.answers = { ...server.answers, "GET /access-roles": NOT_FOUND };
    const page = text(
      rendered(
        await UsersPage(searched({ access_role_ids: "01926f3a-7c00-7000-8000-000000000702" })),
      ),
    );
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true" }]);
    expect(page).toContain("Filtrer par rôle Tous les rôles");
    expect(page).toContain("Nœud d’organisation Tous les nœuds");
  });

  it("offer to delete no account [WF-ADM-0060-A]; to a session that may modify the accounts, the table its own entry, « Créer un compte local » at its head, and the anonymisation of a deactivated one", async () => {
    const page = rendered(await UsersPage(searched()));
    expect(text(page)).not.toMatch(/Supprimer/);
    expect(buttons(page)).toContain("Créer un compte local");
    expect(rows(page, "Comptes utilisateurs")[0]).toBe(
      "Aucune ligne n’est sélectionnée N° Nom Prénom Adresse électronique Origine Rattachement Rôles d’habilitation État Créé le Créé par Modifié le Modifié par Lien de fixation Renvoi du courriel Anonymisation",
    );
    expect(page).toContain('aria-label="Anonymiser «\u00a0Alix Moreau\u00a0»"');
    expect(page).toContain('aria-label="Compte de «\u00a0Alix Moreau\u00a0» actif"');
    expect(page).toContain('aria-label="Rôles de «\u00a0Inès Roux\u00a0» : Pilotage de projet"');
    expect(page).toContain(
      'aria-label="Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»"',
    );
  });

  it("lead an address that says nothing of the table to the search and the filters the account keeps for it, before anything is read [WF-IHM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_grid_settings" };
    await expect(UsersPage(searched())).rejects.toMatchObject({
      digest: expect.stringContaining(";/admin/users?origins=local&is_active=true;") as unknown,
    });
    expect(queriesOf("GET /users")).toEqual([]);
    // A reading lifted, or a sort alone, reads the accounts as the address says.
    await UsersPage(searched({ search: "" }));
    await UsersPage(searched({ sort_by: "email", sort_order: "asc" }));
    expect(queriesOf("GET /users")).toEqual([
      { include_inactive: "true", limit: "25" },
      { include_inactive: "true", sort_by: "email", sort_order: "asc", limit: "25" },
    ]);
  });

  it("offer no command of the accounts to a session that may not modify them", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const page = rendered(await UsersPage(searched()));
    expect(buttons(page).filter((name) => /Supprimer|Créer|Lien|Anonymiser/.test(name))).toEqual(
      [],
    );
    expect(page).not.toContain('role="switch"');
    expect(page).not.toMatch(/aria-label="(Rôles de|Lien de fixation)/);
  });

  it("ask the deactivated accounts too, and ignore `include_inactive` in the address, which hid them before: the state is the filter's alone [WF-ADM-0060-A] (#3076)", async () => {
    const page = rendered(await UsersPage(searched({ include_inactive: "false", offset: "2" })));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true", offset: "2" }]);
    expect(text(page)).not.toContain("État du compte : Actif");
    expect(page).not.toContain("les désactivés</a>");
  });

  it("find again the filters the account keeps for an address that says `include_inactive` alone, which says nothing of the table [WF-IHM-0060-A] (#3076)", async () => {
    server.answers = { ...server.answers, "GET /me": "me_grid_settings" };
    await expect(UsersPage(searched({ include_inactive: "false" }))).rejects.toMatchObject({
      digest: expect.stringContaining(";/admin/users?origins=local&is_active=true;") as unknown,
    });
  });

  it("ask the page the address names, and lead back to the one before it", async () => {
    server.answers = {
      ...server.answers,
      "GET /users": "users_page",
      "GET /me": "me_estimator",
    };
    const page = rendered(await UsersPage(searched({ offset: "2" })));
    expect(queriesOf("GET /users")).toEqual([{ include_inactive: "true", offset: "2" }]);
    expect(rows(page, "Comptes utilisateurs").slice(1)).toEqual([
      "1 CM Martin Camille camille.martin@example.com Créé dans Waterfall Aucun Direction de projet Actif La plateforme CM Camille Martin",
      "2 AM Moreau Alix alix.moreau@example.com Créé dans Waterfall Bureau d'études électricité Chef de projet Désactivé CM Camille Martin CM Camille Martin",
      "7 comptes",
    ]);
    // The pages before and after: the state of the accounts is a choice, no link.
    expect(links(page)).toEqual(["/admin/users", "/admin/users?offset=4"]);
  });

  it("are not found when the API refuses or does not find the list", async () => {
    server.answers = { ...server.answers, "GET /users": NOT_FOUND };
    await expect(UsersPage(searched())).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
  });

  it("list the accounts without the periodicity of the reading where the service does not serve it yet (404, EP-04) [WF-ADM-0070-A]", async () => {
    server.answers = { ...server.answers, "GET /identity-sync-schedule": NOT_FOUND };
    const said = text(rendered(await UsersPage(searched())));
    expect(said).toContain("Comptes utilisateurs");
  });

  it("ask the accounts without a role of the service when the address says « Sans rôle », in union with the roles [WF-ADM-0180-A]", async () => {
    rendered(await UsersPage(searched({ without_access_role: "true" })));
    expect(queriesOf("GET /users")).toEqual([
      expect.objectContaining({ without_access_role: "true" }),
    ]);
  });
});

describe("the access roles", () => {
  it("title the tab with the function", async () => {
    expect((await rolesMetadata()).title).toBe("Gestion des rôles d’habilitation — Waterfall");
  });

  it("present each role, predefined or composed, with how many accounts hold it, on a grid sorted by each of its columns [WF-IHM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const page = rendered(await AccessRolesPage(searched()));
    expect(rows(page, "Rôles d’habilitation")).toEqual([
      "Libellé Nature Comptes porteurs Créé le Créé par Modifié le Modifié par",
      "Administrateur Prédéfini 0 La plateforme La plateforme",
      "Auditeur Composé 1 CM Camille Martin CM Camille Martin",
      "Chef de projet Prédéfini 1 La plateforme La plateforme",
      "Chiffreur Composé 1 CM Camille Martin CM Camille Martin",
      "Direction de projet Composé 1 CM Camille Martin CM Camille Martin",
      "Manager Prédéfini 1 La plateforme La plateforme",
      "Pilotage de projet Composé 1 CM Camille Martin CM Camille Martin",
      "7 rôles",
    ]);
    expect(sortable(page, "Rôles d’habilitation")).toEqual([
      "Libellé",
      "Nature",
      "Comptes porteurs",
      "Créé le",
      "Créé par",
      "Modifié le",
      "Modifié par",
    ]);
    expect(queriesOf("GET /access-roles")).toEqual([{}]);
  });

  it("ask the server for the search and the sort the address names, which the matrix shows too, and the roles unfiltered for the authors to choose", async () => {
    await AccessRolesPage(
      searched({ search: "Chef", sort_by: "holder_count", sort_order: "desc" }),
    );
    expect(queriesOf("GET /access-roles")).toEqual([
      { search: "Chef", sort_by: "holder_count", sort_order: "desc" },
      {},
    ]);
    // A sort alone narrows nothing: the roles are read once.
    server.clients = [];
    await AccessRolesPage(searched({ sort_by: "updated_by", sort_order: "asc" }));
    expect(queriesOf("GET /access-roles")).toEqual([{ sort_by: "updated_by", sort_order: "asc" }]);
  });

  it("ask the server for the kind and the bounds of the holders the address names, the matrix showing the roles the table retains [WF-IHM-0130-A] [US-0380]", async () => {
    server.answers = { ...server.answers, "GET /access-roles": "access_roles_unheld" };
    const page = rendered(
      await AccessRolesPage(searched({ is_predefined: "true", holder_count_max: "0" })),
    );
    expect(queriesOf("GET /access-roles")).toEqual([
      { is_predefined: "true", holder_count_max: "0" },
      {},
    ]);
    expect(rows(page, "Rôles d’habilitation").slice(1)).toEqual([
      "Administrateur Prédéfini 0 La plateforme La plateforme Supprimer",
      "1 rôle",
    ]);
    // The matrix has a column for the roles the table retains, and none for another.
    expect(rows(page, "Permissions par fonction")[0]).toBe("Fonction Permission Administrateur");
  });

  it("lead an address that says nothing of the table — the link of the navigation, from the screen too — to the filters the account keeps for it before anything is read, which reads the roles filtered, and unfiltered for their authors [WF-IHM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_grid_settings" };
    await expect(AccessRolesPage(searched())).rejects.toMatchObject({
      digest: expect.stringContaining(
        ";/admin/access-roles?is_predefined=false&holder_count_min=1;",
      ) as unknown,
    });
    expect(queriesOf("GET /access-roles")).toEqual([]);
    await AccessRolesPage(searched({ is_predefined: "false", holder_count_min: "1" }));
    expect(queriesOf("GET /access-roles")).toEqual([
      { is_predefined: "false", holder_count_min: "1" },
      {},
    ]);
  });

  it("read the roles unfiltered at an address that says the reading lifted, or a sort alone, whatever the account keeps", async () => {
    server.answers = { ...server.answers, "GET /me": "me_grid_settings" };
    await AccessRolesPage(searched({ search: "" }));
    await AccessRolesPage(searched({ sort_by: "label", sort_order: "desc" }));
    expect(queriesOf("GET /access-roles")).toEqual([{}, { sort_by: "label", sort_order: "desc" }]);
  });

  it("ask no bound that is no count, nor a kind that is none", async () => {
    await AccessRolesPage(
      searched({ is_predefined: "yes", holder_count_min: "-1", holder_count_max: "1.5" }),
    );
    expect(queriesOf("GET /access-roles")).toEqual([{}]);
  });

  it("say at its field the bound the API refuses, the grid unread, the matrix without a role", async () => {
    server.answers = {
      ...server.answers,
      // The list refused, then the roles unfiltered, read for their authors.
      "GET /access-roles": [
        { problem: example("access_roles_bounds_inverted") as Problem & { status: 422 } },
        "access_roles",
      ],
    };
    const page = rendered(
      await AccessRolesPage(searched({ holder_count_min: "2", holder_count_max: "1" })),
    );
    expect(page).not.toContain('aria-label="Rôles d’habilitation" role="grid"');
    expect(text(page)).toContain(text(CATALOGUES.fr.reference.boundsRefused));
    expect(text(page)).toContain("La borne supérieure ne peut précéder la borne inférieure, 2.");
    expect(rows(page, "Permissions par fonction")[0]).toBe("Fonction Permission");
  });

  it("name an author deactivated since in its audit columns, and an anonymised one by the neutral label, never by a name it no longer has [WF-ADM-0060-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /me": "me_estimator",
      "GET /access-roles": "access_roles_updated_by_deactivated",
    };
    const asked = { updated_by_user_id: "01926f3a-7c00-7000-8000-000000000303" };
    const deactivated = rendered(await AccessRolesPage(searched(asked)));
    expect(rows(deactivated, "Rôles d’habilitation").slice(1, 2)).toEqual([
      "Chef de projet Prédéfini 1 La plateforme AM Alix Moreau",
    ]);
    // The author chosen in the filter of its column, by the same name.
    expect(text(deactivated)).toContain("Modifié par Alix Moreau");
    server.answers = {
      ...server.answers,
      "GET /access-roles": "access_roles_updated_by_anonymized",
    };
    const anonymized = rendered(await AccessRolesPage(searched(asked)));
    expect(rows(anonymized, "Rôles d’habilitation").slice(1, 2)).toEqual([
      "Chef de projet Prédéfini 1 La plateforme Compte anonymisé",
    ]);
    expect(anonymized).toContain("data-anonymized");
    expect(text(anonymized)).not.toMatch(/Alix|Moreau/);
  });

  it("name an account chosen as an author that no role cites by the neutral label once anonymised, never by a name it no longer has [WF-ADM-0060-A]", async () => {
    const alix = "01926f3a-7c00-7000-8000-000000000303";
    server.answers = { ...server.answers, "GET /users/{user_id}": "user_anonymized" };
    const page = text(rendered(await AccessRolesPage(searched({ updated_by_user_id: alix }))));
    // The account chosen that none of the roles cites, named by the neutral label.
    expect(page).toContain("Modifié par Compte anonymisé");
    expect(page).not.toMatch(/Alix|Moreau/);
    expect(page).not.toContain(alix);
  });

  it("ask the server for the periods and the authors of the audit columns the address names, the authors offered those of the roles unfiltered [US-0380]", async () => {
    server.answers = {
      ...server.answers,
      "GET /access-roles": ["access_roles_by_updated_by", "access_roles"],
    };
    const page = text(
      rendered(
        await AccessRolesPage(
          searched({
            sort_by: "updated_by",
            sort_order: "asc",
            created_by_kind: "user",
            updated_at_from: "2025-01-01T00:00:00Z",
          }),
        ),
      ),
    );
    expect(queriesOf("GET /access-roles")).toEqual([
      {
        sort_by: "updated_by",
        sort_order: "asc",
        created_by_kind: "user",
        updated_at_from: "2025-01-01T00:00:00Z",
      },
      {},
    ]);
    expect(page).toContain("Créé par Un compte");
    // No search of the accounts on the screen of the roles: their authors are all offered.
    expect(page).not.toContain("Chercher un compte");
  });

  it("say at its field the end of a period the API refuses for preceding its start, the grid unread", async () => {
    server.answers = {
      ...server.answers,
      "GET /access-roles": [
        { problem: example("access_roles_period_inverted") as Problem & { status: 422 } },
        "access_roles",
      ],
    };
    const page = rendered(
      await AccessRolesPage(
        searched({
          updated_at_from: "2026-06-01T00:00:00Z",
          updated_at_to: "2026-05-01T00:00:00Z",
        }),
      ),
    );
    expect(page).not.toContain('aria-label="Rôles d’habilitation" role="grid"');
    expect(text(page)).toContain(text(CATALOGUES.fr.reference.boundsRefused));
    expect(text(page)).toContain(CATALOGUES.fr.grid.period.invertedUndated);
    expect(rows(page, "Permissions par fonction")[0]).toBe("Fonction Permission");
  });

  it("offer to a session that may modify the roles to create one by « Nouveau rôle », which opens a dialog and leaves no field in line, to delete each, and to write their permissions in the matrix", async () => {
    const page = rendered(await AccessRolesPage(searched()));
    expect(rows(page, "Rôles d’habilitation")[0]).toBe(
      "Libellé Nature Comptes porteurs Créé le Créé par Modifié le Modifié par Supprimer",
    );
    expect(buttons(page)).toContain("Nouveau rôle");
    expect(page).not.toContain('aria-label="Création d’un rôle"');
    expect(page).toContain('aria-label="Supprimer «\u00a0Chiffreur\u00a0»"');
    expect(page).toContain(
      'aria-label="«\u00a0Restaurer la plateforme\u00a0» pour «\u00a0Administrateur\u00a0»"',
    );
  });

  it("present the permissions of the catalogue in its order, under the function of the second level each covers, and whether each role holds it", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const matrix = rows(rendered(await AccessRolesPage(searched())), "Permissions par fonction");
    // A header, thirty-eight permissions of the functions — the functions in reading alone read
    // only (#739) —, the consultation of the journal of audit, the two of the installation
    // (FBS-1.6), eight irreversible and two structuring.
    expect(matrix).toHaveLength(52);
    // Named by the catalogue, never by a code of the FBS (#518).
    expect(matrix).toContain(
      "Journal d’audit Consulter le journal d’audit Accordée Accordée Non accordée Non accordée Accordée Non accordée Non accordée",
    );
    expect(matrix.slice(0, 3)).toEqual([
      "Fonction Permission Administrateur Auditeur Chef de projet Chiffreur Direction de projet Manager Pilotage de projet",
      "Gestion des utilisateurs Consulter les utilisateurs Accordée Non accordée Non accordée Non accordée Accordée Non accordée Non accordée",
      "Modifier les utilisateurs Accordée Non accordée Non accordée Non accordée Accordée Non accordée Non accordée",
    ]);
    expect(matrix).toContain(
      "Installation Consulter l’installation Accordée Non accordée Non accordée Non accordée Accordée Non accordée Non accordée",
    );
    expect(matrix).toContain(
      "Modifier l’installation Accordée Non accordée Non accordée Non accordée Accordée Non accordée Non accordée",
    );
    expect(matrix).toContain(
      "Paramètres de coûts Consulter les paramètres de coûts Non accordée Non accordée Accordée Accordée Accordée Accordée Accordée",
    );
    expect(matrix.slice(-11)).toEqual([
      "Cycle de vie du projet Consulter le cycle de vie du projet Non accordée Non accordée Accordée Non accordée Accordée Accordée Accordée",
      "Action irréversible Marquer une révision Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Abandonner une révision en cours Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Désigner la révision de référence Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Contractualiser un avenant Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Clore un projet : terminé, perdu ou abandonné Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Déclarer la survenance d’un risque Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Exclure des lignes de coût réel Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Restaurer la plateforme Accordée Non accordée Non accordée Non accordée Accordée Non accordée Non accordée",
      "Permission structurante Créer un projet Non accordée Non accordée Accordée Non accordée Accordée Non accordée Accordée",
      "Consulter tous les projets Non accordée Non accordée Non accordée Non accordée Accordée Accordée Non accordée",
    ]);
  });

  it("offer to create no permission, nor any command of the roles to a session that may not modify them [WF-ADM-0100-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const page = rendered(await AccessRolesPage(searched()));
    expect(buttons(page).filter((name) => /Créer|Modifier|Supprimer/.test(name))).toEqual([]);
    expect(links(page)).toEqual([]);
  });
});

describe("the codes of the FBS", () => {
  it("are shown nowhere on the screen of the roles: no text of it holds one", async () => {
    const page = rendered(await AccessRolesPage(searched()));
    // The texts of the page, between its tags; an attribute may keep a code as an internal key.
    const texts = [...page.matchAll(/>([^<]+)</g)].map((match) => match[1] ?? "");
    expect(texts.length).toBeGreaterThan(100);
    expect(texts.filter((each) => each.includes("FBS-"))).toEqual([]);
  });
});

describe("the state of the system", () => {
  it("title the tab with the function", async () => {
    expect((await statusMetadata()).title).toBe("Surveillance de l’état du système — Waterfall");
  });

  it("say the version installed, and date the last reading of the accounts of the identity provider and the last restoration test [WF-ADM-0130-A]", async () => {
    const page = rendered(await SystemStatusPage());
    expect(text(page)).toContain("Version installée : 1.0.0");
    expect(rows(page, "Dernières opérations")).toEqual([
      "Opération Date Résultat Motif",
      "Lecture des comptes du fournisseur d’identité Réussie",
      "Sauvegarde Réussie",
      "Copie externe de la sauvegarde Réussie",
      "Test de restauration Réussie",
    ]);
    expect(instants(page)).toEqual(
      expect.arrayContaining([
        "2026-06-03T02:00:00Z",
        "2026-06-03T01:00:00Z",
        "2026-06-03T01:14:00Z",
        "2026-06-01T03:00:00Z",
      ]),
    );
  });

  it("present the operating parameters in force, the validity of the cache among them [WF-ADM-0130-A]", async () => {
    const page = rendered(await SystemStatusPage());
    expect(text(page)).toContain(
      "Paramètres d’exploitation Durée de validité du cache 600 secondes Rétention du résultat d’une tâche de fond 30 jours Taille maximale d’un avatar 2 mégaoctets",
    );
    expect(text(page)).toContain("Taux d’erreur déclenchant l’alerte 5 %");
  });

  it("present each component, available or not, checked when, and the storage used and available", async () => {
    const page = rendered(await SystemStatusPage());
    const components = rows(page, "Composants");
    expect(components).toHaveLength(8);
    expect(components.slice(0, 2)).toEqual([
      "Composant Disponibilité Dernière vérification Version",
      "Service d’API Disponible 1.0.0",
    ]);
    expect(text(page)).toContain(
      "Espace de stockage Utilisé 39 gigaoctets Disponible 161 gigaoctets",
    );
    expect(text(page)).toContain("Aucune alerte en cours.");
  });

  it("name the component of an alert that names one, and the space of a storage nearly full [WF-OBS-0030-A]", async () => {
    server.answers = { ...server.answers, "GET /system/status": "system_status_backup_failed" };
    let page = rendered(await SystemStatusPage());
    expect(rows(page, "Alertes en cours")).toContain(
      "Alerte Composant indisponible Stockage des fichiers",
    );
    server.answers = { ...server.answers, "GET /system/status": "system_status_storage_full" };
    page = rendered(await SystemStatusPage());
    expect(rows(page, "Alertes en cours")).toEqual([
      "Niveau Alerte Depuis",
      "Vigilance Stockage presque plein 205 gigaoctets employés, 9 gigaoctets libres",
    ]);
  });

  it("signal the failure of a scheduled backup as an alert under way, with its motive [WF-ADM-0170-A]", async () => {
    server.answers = { ...server.answers, "GET /system/status": "system_status_backup_failed" };
    const page = rendered(await SystemStatusPage());
    expect(rows(page, "Alertes en cours")).toEqual([
      "Niveau Alerte Depuis",
      "Alerte Échec de la sauvegarde planifiée",
      "Alerte Composant indisponible Stockage des fichiers",
    ]);
    expect(rows(page, "Dernières opérations")[2]).toBe(
      "Sauvegarde Échouée Un composant du service est indisponible. Composant indisponible : Stockage des fichiers.",
    );
  });

  it("say the storage version is not announced when the storage is unavailable [WF-CMP-0020-A] [US-4400]", async () => {
    server.answers = { ...server.answers, "GET /system/status": "system_status_backup_failed" };
    const page = rendered(await SystemStatusPage());
    expect(rows(page, "Composants")).toContain(
      "Stockage des fichiers Indisponible non annoncée par le stockage",
    );
  });

  it("signal the failure of the external copy of a scheduled backup as an alert under way, with its location and its motive [WF-ADM-0170-A]", async () => {
    // Un échec planifié, de sauvegarde ou de copie, apparaît comme alerte sur l'écran d'état.
    server.answers = { ...server.answers, "GET /system/status": "system_status_copy_failed" };
    const page = rendered(await SystemStatusPage());
    expect(rows(page, "Alertes en cours")).toEqual([
      "Niveau Alerte Depuis",
      "Alerte Échec de la copie externe d’une sauvegarde planifiée secours-lyon : Espace épuisé",
    ]);
    expect(rows(page, "Dernières opérations").slice(2, 4)).toEqual([
      "Sauvegarde Réussie",
      "Copie externe de la sauvegarde Échouée",
    ]);
  });
});

/**
 * The sort the server gives the backups unasked, which the page asks when the address says nothing.
 */

describe("the accounts, the size of the pages", () => {
  it.each([
    ["no preference", {}, "10"],
    ["a page size of 25", { limit: "25" }, "25"],
  ])("sends %s as the limit of its reading [WF-IHM-0060-A]", async (_name, search, limit) => {
    await UsersPage(searched(search));
    const call = server.clients
      .flatMap((client) => client.calls)
      .find((each) => each.route === "GET /users");
    expect(Object.fromEntries(call?.query ?? []).limit).toBe(limit);
  });

  it("reads the page size kept by the account when the address asks none [WF-IHM-0060-A]", async () => {
    kept.grids = { users: { page_size: 25 } };
    await UsersPage(searched({}));
    const call = server.clients
      .flatMap((client) => client.calls)
      .find((each) => each.route === "GET /users");
    expect(Object.fromEntries(call?.query ?? []).limit).toBe("25");
  });
});
