// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { PageSearchParams } from "@/navigation/context";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { text } from "@/test/markup";
import { queryOfCall } from "@/test/queries";

import AuditLogPage, { generateMetadata } from "./page";

type ManagerFixture =
  "audit_events_manager_added" | "audit_events_manager_changed" | "audit_events_manager_removed";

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
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/admin/audit-log",
  useSearchParams: () => new URLSearchParams(),
}));
// The session of the contract, the sizes of pages its account keeps set for a test.
const kept = vi.hoisted((): { grids: Record<string, { page_size: number }> } => ({ grids: {} }));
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
          };
    },
  };
});
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const EVENTS = "GET /audit-events";
const FACETS = "GET /audit-events/facets";
const NEWEST = { sort_by: "occurred_at", sort_order: "desc" };
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const CAMILLE = "01926f3a-7c00-7000-8000-000000000301";
const GRID = "Journal d’audit";

/** Render the page in French. */
function rendered(page: unknown): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {page as ReactNode}
    </NextIntlClientProvider>,
  );
}

/** The page of the journal, as an address asks it. */
async function journal(search: PageSearchParams = {}): Promise<string> {
  return rendered(await AuditLogPage({ searchParams: Promise.resolve(search) }));
}

/** The queries of the calls the page made to an operation. */
function queriesOf(route: string) {
  return server.clients
    .flatMap((client) => client.calls)
    .filter((call) => call.route === route)
    .map((call) => queryOfCall(call.query));
}

/** The grid of the page, by its name. */
function gridOf(markup: string): string {
  const found = [...markup.matchAll(/<table[^>]*aria-label="([^"]*)"[^>]*>(.*?)<\/table>/g)].find(
    (match) => match[1] === GRID,
  );
  expect(found).toBeDefined();
  return found?.[2] ?? "";
}

/** The texts of the rows of the grid. */
function rows(markup: string): string[] {
  return [...gridOf(markup).matchAll(/<tr[^>]*>(.*?)<\/tr>/g)].map((row) => text(row[1] ?? ""));
}

/** The headers of the grid that sort, and how: those whose header holds a button. */
function sorted(markup: string): string[] {
  const head = /<thead[^>]*>(.*?)<\/thead>/.exec(gridOf(markup))?.[1] ?? "";
  return [...head.matchAll(/<th([^>]*)>(.*?)<\/th>/g)]
    .filter((header) => (header[2] ?? "").includes("<button"))
    .map(
      (header) =>
        `${text(header[2] ?? "")} ${/aria-sort="([^"]*)"/.exec(header[1] ?? "")?.[1] ?? ""}`,
    );
}

/** The addresses the links of the grid lead to, and what they say. */
function gridLinks(markup: string): string[] {
  return [...gridOf(markup).matchAll(/<a [^>]*href="([^"]*)"[^>]*>(.*?)<\/a>/g)].map(
    (match) => `${text(match[2] ?? "") || "∅"} → ${(match[1] ?? "").replace(/&amp;/g, "&")}`,
  );
}

beforeEach(() => {
  kept.grids = {};
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    [EVENTS]: "audit_events",
    [FACETS]: "audit_facets",
  };
});

describe("the journal of audit", () => {
  it("titles the tab with the function", async () => {
    expect((await generateMetadata()).title).toBe("Journal d’audit — Waterfall");
  });

  it("presents each inscription with its author, its action, its object and its project as it keeps them, and how many the server retained", async () => {
    const page = await journal();
    const shown = rows(page);
    expect(shown[0]).toBe("Date Auteur Client Action Nature de l’objet Objet Projet Corrélation");
    expect(shown[1]).toBe(
      "CM Camille Martin waterfall-front Application d’un import Import : Coûts réels Import couts-reels-2026-05.xlsx PRJ-001 · Modernisation du poste de commande 01926f3a-7c00-7000-8000-000800000041",
    );
    // A backup of the platform: no label, named by its nature, never by its identifier; no project.
    expect(shown[2]).toBe(
      "La plateforme Sauvegarde Sauvegarde Sauvegarde Hors projet 01926f3a-7c00-7000-8000-000800000040",
    );
    expect(shown.at(-1)).toBe("43 inscriptions");
    // Each date, an instant the browser writes in its local time; the history, an icon named.
    expect(page).toContain('<time dateTime="2026-06-03T08:30:00Z">');
    expect(page).toContain('aria-label="Histoire de l’objet"');
  });

  it("sets the table in a card without a title of section, and tells the count in the totals row alone, not under the title [US-2100]", async () => {
    const page = await journal();
    // The card is bare: the title of the screen names the journal, no section of the card does.
    expect(page).toContain('data-slot="grid-card"');
    expect(page).not.toContain('data-slot="section-card"');
    expect(page).not.toContain('data-slot="card-header"');
    expect(page).not.toContain('data-slot="card-title"');
    // The grid is in the card, with its pages; the count stands once, in the totals row of the
    // grid.
    const card = /<div data-slot="grid-card"[^>]*>(.*)$/s.exec(page)?.[1] ?? "";
    expect(card).toContain('role="grid"');
    expect(card).toContain("sur 43");
    expect(text(page)).not.toContain("Aide 43 inscriptions");
    expect(text(page).match(/43 inscriptions/g)).toHaveLength(1);
  });

  it("asks the newest inscriptions first, and the other direction when the address asks it [WF-IHM-0060-A]", async () => {
    expect(sorted(await journal())).toContain("Date descending");
    expect(queriesOf(EVENTS)).toEqual([NEWEST]);
    server.clients = [];
    expect(sorted(await journal({ sort_by: "occurred_at", sort_order: "asc" }))).toContain(
      "Date ascending",
    );
    expect(queriesOf(EVENTS)).toEqual([{ sort_by: "occurred_at", sort_order: "asc" }]);
  });

  it("asks the server for the column of the contract the address sorts by, each both ways [WF-IHM-0060-A]", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_by_actor" };
    const page = await journal({ sort_by: "actor", sort_order: "asc" });
    // Every column the contract sorts offers its sort, the one asked said sorted.
    expect(sorted(page).map((header) => header.trim())).toEqual([
      "Date",
      "Auteur ascending",
      "Client",
      "Action",
      "Nature de l’objet",
      "Objet",
      "Projet",
      "Corrélation",
    ]);
    expect(queriesOf(EVENTS)).toEqual([{ sort_by: "actor", sort_order: "asc" }]);
    server.clients = [];
    await journal({ sort_by: "project", sort_order: "desc" });
    await journal({ sort_by: "object_kind" });
    await journal({ sort_by: "correlation_id", sort_order: "desc" });
    expect(queriesOf(EVENTS)).toEqual([
      { sort_by: "project", sort_order: "desc" },
      { sort_by: "object_kind", sort_order: "asc" },
      { sort_by: "correlation_id", sort_order: "desc" },
    ]);
  });

  it.each([["asc", "ascending"] as const, ["desc", "descending"] as const])(
    "asks the server for the journal sorted by client, %s, and shows it in the order it answers [WF-IHM-0060-A] [US-5310] #7782",
    async (order, shown) => {
      server.answers = { ...server.answers, [EVENTS]: "audit_events_sorted_by_client" };
      const page = await journal({ sort_by: "client", sort_order: order });
      expect(sorted(page)).toContain(`Client ${shown}`);
      expect(queriesOf(EVENTS)).toEqual([{ sort_by: "client", sort_order: order }]);
      const answered = (
        example("audit_events_sorted_by_client") as { items: { client: string | null }[] }
      ).items;
      const clients = [...gridOf(page).matchAll(/<tr[^>]*>(.*?)<\/tr>/g)]
        .slice(1, -1)
        .map((row) => [...(row[1] ?? "").matchAll(/<td[^>]*>(.*?)<\/td>/g)][2]?.[1])
        .filter((cell) => cell !== undefined)
        .map((cell) => text(cell));
      // The first rows of the answer, in its order: the window renders no more.
      expect(clients.length).toBeGreaterThan(1);
      expect(clients).toEqual(answered.slice(0, clients.length).map((event) => event.client ?? ""));
    },
  );

  it("asks the server for the client the address names, combined with the other filters, offers those the whole journal carries and tells the one on [WF-SEC-0030-A] [US-5310]", async () => {
    server.answers = {
      ...server.answers,
      [EVENTS]: "audit_events_by_client",
      [FACETS]: "audit_facets_clients",
    };
    const page = await journal({ client: "suivi-engagements", actions: "import_apply" });
    expect(queriesOf(EVENTS)).toEqual([
      { client: "suivi-engagements", actions: "import_apply", ...NEWEST },
    ]);
    expect(page).toContain(
      '<option value="suivi-engagements" selected="">suivi-engagements</option>',
    );
    expect(text(page)).toContain(
      "Tous les clients assistant-planning suivi-engagements waterfall-front",
    );
    expect(text(page)).toContain("Client : suivi-engagements");
  });

  it("asks the server for the journal of the platform without a client, and shows an empty cell [WF-SEC-0030-A] [US-5310]", async () => {
    const page = await journal();
    const backup = [...gridOf(page).matchAll(/<tr[^>]*>(.*?)<\/tr>/g)]
      .map((row) => [...(row[1] ?? "").matchAll(/<td[^>]*>(.*?)<\/td>/g)].map((td) => td[1] ?? ""))
      .find((cells) => text(cells[1] ?? "") === "La plateforme");
    expect(backup).toBeDefined();
    expect(text(backup?.[2] ?? "absent")).toBe("");
  });

  it("asks nothing of a client the contract cannot name [US-5310]", async () => {
    await journal({ client: "a,b" });
    await journal({ client: "x".repeat(256) });
    await journal({ client: "" });
    expect(queriesOf(EVENTS)).toEqual([NEWEST, NEWEST, NEWEST]);
  });

  it("asks the server for the journal sorted by the label of the object, and shows it in the order it answers [WF-IHM-0060-A]", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_by_object_label" };
    const page = await journal({ sort_by: "object_label", sort_order: "asc" });
    expect(sorted(page)).toContain("Objet ascending");
    expect(queriesOf(EVENTS)).toEqual([{ sort_by: "object_label", sort_order: "asc" }]);
    // The rows as the server ordered them: the backups, which have no label, last; the empty row
    // that holds the place of the rows the window does not render is not one of them.
    const labels = rows(page)
      .slice(1, -1)
      .filter((row) => row !== "");
    expect(labels.at(-1)).toContain("Sauvegarde Sauvegarde Sauvegarde");
    expect(
      labels.findIndex((row) => row.includes("Retard de livraison des armoires")),
    ).toBeLessThan(labels.findIndex((row) => row.includes(" Référence ")));
  });

  it("reads the hidden columns and the sort the account keeps for the grid, the address saying nothing of the sort", async () => {
    // An auditor contributes to no project: none he may open.
    server.answers = {
      ...server.answers,
      "GET /me": "me_auditor",
    };
    const page = await journal();
    expect(sorted(page)[0]).toBe("Date ascending");
    expect(queriesOf(EVENTS)).toEqual([{ sort_by: "occurred_at", sort_order: "asc" }]);
    expect(rows(page)[0]).toBe("Date Auteur Client Action Nature de l’objet Objet Projet");
    // The address is the truth: a sort it asks wins over the one kept.
    server.clients = [];
    await journal({ sort_by: "occurred_at", sort_order: "desc" });
    expect(queriesOf(EVENTS)).toEqual([NEWEST]);
  });

  it("offers an auditor who may not read the accounts nor open any project the authors and the projects of the whole journal to filter by", async () => {
    // An auditor contributes to no project: none he may open; the consultation of the journal
    // alone reads its facets.
    server.answers = {
      ...server.answers,
      "GET /me": "me_auditor",
    };
    const page = await journal();
    expect(rows(page).at(-1)).toBe("43 inscriptions");
    expect(queriesOf(FACETS)).toEqual([{}]);
    expect(queriesOf("GET /users")).toEqual([]);
    expect(text(page)).toContain("Auteur Tous les comptes Camille Martin");
    expect(text(page)).toContain(
      "Projet Tous les projets PRJ-001 · Modernisation du poste de commande",
    );
  });

  it("asks the server for the filters and the page the address names, under the names of the contract", async () => {
    await journal({
      from: "2026-05-01T00:00:00.000Z",
      to: "2026-06-01T00:00:00Z",
      user_id: CAMILLE,
      actor_kind: "user",
      actions: "backup,import_apply,nothing",
      project_id: PROJECT,
      object_kind: "import",
      object_id: "01926f3a-7c00-7000-8000-000000000a14",
      correlation_id: "01926f3a-7c00-7000-8000-000800000034",
      search: "couts",
      sort_by: "action",
      sort_order: "desc",
      offset: "50",
    });
    expect(queriesOf(EVENTS)).toEqual([
      {
        offset: "50",
        search: "couts",
        from: "2026-05-01T00:00:00.000Z",
        to: "2026-06-01T00:00:00Z",
        user_id: CAMILLE,
        actor_kind: "user",
        actions: "import_apply,backup",
        project_id: PROJECT,
        object_kind: "import",
        object_id: "01926f3a-7c00-7000-8000-000000000a14",
        correlation_id: "01926f3a-7c00-7000-8000-000800000034",
        sort_by: "action",
        sort_order: "desc",
      },
    ]);
  });

  it("asks nothing of an address whose values no server could take, and both kinds of author as none", async () => {
    await journal({
      from: "yesterday",
      to: "2026-13-45T25:00Z",
      user_id: "camille",
      actor_kind: "user,platform",
      actions: "erase",
      project_id: "a.b",
      object_kind: "planet",
      object_id: "-",
      correlation_id: "a request",
      sort_by: "label",
      offset: "-3",
    });
    expect(queriesOf(EVENTS)).toEqual([NEWEST]);
  });

  it("offers the authors and the projects the whole journal names, and reads no list of projects for its links, whatever it would answer (a 404 posed): the server says which it may open [WF-ADM-0110-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const markup = await journal();
    const page = text(markup);
    expect(page).toContain(
      "Auteur Tous les comptes Camille Martin Client Tous les clients waterfall-front Action Toutes les actions",
    );
    expect(page).toContain("Projet Tous les projets PRJ-001 · Modernisation du poste de commande");
    expect(queriesOf(FACETS)).toEqual([{}]);
    expect(queriesOf("GET /users")).toEqual([]);
    expect(queriesOf("GET /projects")).toEqual([]);
    expect(gridLinks(markup)).toContain(
      `PRJ-001 · Modernisation du poste de commande → /projects/${PROJECT}`,
    );
  });

  it("names the object and the project with a link where the session may open the project, its revision and the revision an object lives in too", async () => {
    const links = gridLinks(await journal());
    expect(links).toContain(`PRJ-001 · Modernisation du poste de commande → /projects/${PROJECT}`);
    expect(links).toContain(
      `Référence → /projects/${PROJECT}/revisions/01926f3a-7c00-7000-8000-000000000101`,
    );
    expect(links).toContain(
      `Retard de livraison des armoires → /projects/${PROJECT}/revisions/01926f3a-7c00-7000-8000-000000000102/risks?risk=01926f3a-7c00-7000-8000-000000000752`,
    );
    // An import of actual costs, a backup, an account live in no revision: their names alone.
    expect(links.filter((link) => link.startsWith("couts-reels"))).toEqual([]);
  });

  it("names the project and its objects without a link where the server says the session may not open the project [WF-ADM-0190-A]", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_auditor" };
    const page = await journal();
    // Only the links of the journal itself remain: the correlations.
    expect(
      gridLinks(page).filter((link) => !link.startsWith("∅") && !link.includes("correlation_id=")),
    ).toEqual([]);
    expect(text(gridOf(page))).toContain("PRJ-001 · Modernisation du poste de commande");
  });

  it("reads the journal of a project after its exit from the lifecycle as before it [WF-SEC-0030-A]", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_exited" };
    const page = await journal({ project_id: PROJECT });
    expect(rows(page)[1]).toContain(
      "Camille Martin waterfall-front Sortie du cycle de vie Sortie vers : Terminé Projet Modernisation du poste de commande",
    );
    expect(rows(page).at(-1)).toBe("15 inscriptions");
    expect(queriesOf(EVENTS)).toEqual([{ project_id: PROJECT, ...NEWEST }]);
  });

  it.each<[ManagerFixture, string, string]>([
    ["audit_events_manager_added", "Ajout d’un chef de projet", "Sacha Lefèvre"],
    ["audit_events_manager_changed", "Changement de la qualité de chef de projet", "Inès Roux"],
    ["audit_events_manager_removed", "Retrait d’un chef de projet", "Inès Roux"],
  ])(
    "reads the inscription of a project manager in %s by its action, its contributor and no link of its own [WF-SEC-0030-A]",
    async (fixture, action, account) => {
      server.answers = { ...server.answers, [EVENTS]: fixture };
      const page = await journal({ project_id: PROJECT });
      const row = [...gridOf(page).matchAll(/<tr[^>]*>(.*?)<\/tr>/g)]
        .map((line) => line[1] ?? "")
        .find((line) => text(line).includes(action));
      expect(row).toBeDefined();
      expect(text(row ?? "")).toContain(`${action} Contributeur ${account}`);
      // The contributor is an account: no page of its own. Beyond the filters of the journal, the
      // row leads only to its project, by the Project column.
      const links = [...(row ?? "").matchAll(/<a [^>]*href="([^"]*)"/g)].map((m) => m[1] ?? "");
      const elsewhere = links.filter((link) => !link.startsWith("/admin/audit-log?"));
      expect(elsewhere).toEqual([`/projects/${PROJECT}`]);
      expect(links.some((link) => link.includes("object_kind=contributor"))).toBe(true);
    },
  );

  it("offers no command: nothing modifies nor deletes an inscription [WF-SEC-0030-A] [WF-ADM-0190-A]", async () => {
    const page = await journal();
    // No cell of the grid takes an entry, nor holds a control: its links lead elsewhere.
    const body = /<tbody[^>]*>(.*?)<\/tbody>/.exec(gridOf(page))?.[1];
    expect(body).toBeDefined();
    expect(body?.match(/<tr\b/g)?.length).toBeGreaterThan(1);
    expect(body).not.toMatch(/<(button|input|select|textarea|form)\b|contenteditable/);
    // The controls of the page are those of its filters, its columns, its sorts and its pages: each
    // by its whole name — its text, and its `aria-label` or `title`, an icon alone having no text.
    const controls = [...page.matchAll(/<button([^>]*)>(.*?)<\/button>/g)].map(
      ([button, attributes]) =>
        [
          text(button),
          ...[...(attributes ?? "").matchAll(/\b(?:aria-label|title)="([^"]*)"/g)].map(
            ([, name]) => name,
          ),
        ].join(" "),
    );
    expect(controls.length).toBeGreaterThan(0);
    expect(controls.some((control) => /Colonnes|Trier/i.test(control))).toBe(true);
    for (const control of controls) {
      expect(control).not.toMatch(/Modifier|Supprimer|Effacer|Créer|Retirer|Annuler/);
    }
    expect(page).not.toMatch(/<form[^>]*method="post"/i);
  });

  it("is not found by a session that may not consult the journal, as an address that leads nowhere [WF-ADM-0110-A] [WF-ADM-0190-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    await expect(journal()).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
    // The session alone is read: nothing of the journal, its facets or the projects.
    expect(server.clients.flatMap((client) => client.calls).map((call) => call.route)).toEqual([
      "GET /me",
    ]);
  });

  it("is not found when the API does not find the journal", async () => {
    server.answers = {
      ...server.answers,
      [EVENTS]: { problem: { code: "NOT_FOUND", status: 404 } },
    };
    await expect(journal()).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
  });

  it("says a period the API refuses in place of the inscriptions, and at the field of its end, the filters kept to be changed", async () => {
    server.answers = {
      ...server.answers,
      [EVENTS]: {
        problem: example("audit_events_period_inverted") as Problem & { status: 422 },
      },
    };
    const page = await journal({ from: "2026-06-03T14:00:00Z", to: "2026-06-01T00:00:00Z" });
    expect(text(page)).toContain("La période finit avant de commencer");
    expect(page).not.toContain("<table");
    // The filters stay above the sentence, to be changed.
    expect(text(page)).toContain("Période Depuis le Avant le");
    // The end refused, said at its field; the start the API names is said in the local time once
    // hydrated, which only the browser knows (`audit.dom.test.tsx`).
    const fields = page.match(/<input[^>]*type="datetime-local"[^>]*>/g) ?? [];
    expect(fields.map((field) => field.includes('aria-invalid="true"'))).toEqual([false, true]);
    expect(text(page)).toContain("La fin de la période ne peut précéder son début.");
  });

  it("says another refusal of the filters by its envelope, never as a period inverted", async () => {
    server.answers = {
      ...server.answers,
      [EVENTS]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [{ pointer: "/query/object_id", code: "VALUE_OUT_OF_RANGE" }],
        },
      },
    };
    const page = text(await journal({ object_id: "01926f3a-7c00-7000-8000-000000000a14" }));
    expect(page).not.toContain("La période finit avant de commencer");
    expect(page).toContain(CATALOGUES.fr.errors.VALIDATION_FAILED);
  });

  it("asks no instant whose fields are out of their bounds", async () => {
    await journal({
      from: "2026-02-30T08:00:00Z",
      to: "2026-05-01T24:00:00Z",
    });
    await journal({ from: "2026-13-01T08:00:00Z", to: "2026-05-01T08:60:00+01:00" });
    await journal({ from: "2028-02-29T23:59:59.5+02:00", to: "2026-05-01T08:00:00Z" });
    expect(queriesOf(EVENTS)).toEqual([
      NEWEST,
      NEWEST,
      { from: "2028-02-29T23:59:59.5+02:00", to: "2026-05-01T08:00:00Z", ...NEWEST },
    ]);
  });

  it("presents nothing of a month without any action, which it asks the server for [WF-ADM-0190-A]", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_empty" };
    const month = { from: "2026-07-01T00:00:00Z", to: "2026-08-01T00:00:00Z" };
    const page = await journal(month);
    expect(queriesOf(EVENTS)).toEqual([{ ...month, ...NEWEST }]);
    // The grid holds no inscription — it says no row answers —, and the filters are kept.
    expect(rows(page)).toEqual([
      "Date Auteur Client Action Nature de l’objet Objet Projet Corrélation",
      "Aucune ligne ne répond à la demande.",
      "Aucune inscription",
    ]);
    expect(text(page)).not.toContain("Le journal ne tient aucune inscription.");
    expect(page).toContain('role="group" aria-label="Filtres"');
  });

  it("says the journal holds nothing only when nothing narrows it", async () => {
    server.answers = { ...server.answers, [EVENTS]: "audit_events_empty" };
    expect(text(await journal())).toContain("Le journal ne tient aucune inscription.");
    for (const narrowing of [
      { actions: "restore" },
      { search: "avenant 9" },
      { correlation_id: "r-1" },
      { client: "suivi-engagements" },
    ]) {
      const narrowed = await journal(narrowing);
      expect(text(narrowed)).not.toContain("Le journal ne tient aucune inscription.");
      expect(rows(narrowed).at(-1)).toBe("Aucune inscription");
    }
  });

  it("offers a project the address asks that the session may not open, and names an object by what the inscriptions say", async () => {
    const page = await journal({
      project_id: PROJECT,
      object_id: "01926f3a-7c00-7000-8000-000000000a14",
    });
    expect(page).toContain(
      `<option value="${PROJECT}" selected="">PRJ-001 · Modernisation du poste de commande</option>`,
    );
    expect(text(page)).toContain("Objet : couts-reels-2026-05.xlsx Effacer les filtres");
  });

  it("names a backup whose history the address asks by its nature, never by its identifier", async () => {
    const backup = "01926f3a-7c00-7000-8000-000000000907";
    const page = text(await journal({ object_kind: "backup", object_id: backup }));
    expect(page).toContain("Objet : Sauvegarde");
    expect(page).not.toContain(`Objet : ${backup}`);
  });
});

describe("an anonymised author in the journal", () => {
  const ALIX = "01926f3a-7c00-7000-8000-000000000303";

  it("chooses the author the address asks among those the journal names, by the neutral label alone [WF-ADM-0060-A]", async () => {
    server.answers = {
      ...server.answers,
      [EVENTS]: "audit_events_anonymized_actor",
      [FACETS]: "audit_facets_anonymized",
    };
    const page = await journal({ user_id: ALIX });
    expect(queriesOf(EVENTS)).toEqual([{ ...NEWEST, user_id: ALIX }]);
    expect(page).toContain(`<option value="${ALIX}" selected="">Compte anonymisé</option>`);
    expect(rows(page)[1]).toMatch(/^Compte anonymisé waterfall-front Application d’un import/);
    expect(page).not.toMatch(/Alix|Moreau/);
  });
});

describe("the audit log, the author chosen", () => {
  const VIDAL = "01926f3a-7c00-7000-8000-000000000307";

  it("names an author chosen that no facet nor line names by its names, read once, never by its identifier [WF-ADM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /users/{user_id}": "user_deactivated" };
    const page = await journal({ user_id: VIDAL });
    expect(text(page)).toContain("Auteur Tous les comptes Camille Martin Noé Vidal");
    expect(text(page)).not.toContain(VIDAL);
    expect(queriesOf("GET /users/{user_id}")).toHaveLength(1);
  });

  it("names a technical account chosen that no facet nor line names by its label [WF-ADM-0210-A] [US-5290] #7783", async () => {
    server.answers = { ...server.answers, "GET /users/{user_id}": "user_technical" };
    const page = await journal({ user_id: "01926f3a-7c00-7000-8000-000000000390" });
    expect(text(page)).toContain("Suivi des engagements");
    expect(text(page)).not.toContain("Compte anonymisé");
  });

  it("reads no account for an author the journal names [WF-ADM-0060-A]", async () => {
    server.answers = { ...server.answers, "GET /users/{user_id}": "user_deactivated" };
    await journal({ user_id: CAMILLE });
    expect(queriesOf("GET /users/{user_id}")).toEqual([]);
  });

  it("leaves an author the API does not find chosen by its identifier [WF-ADM-0060-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /users/{user_id}": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = await journal({ user_id: VIDAL });
    expect(queriesOf("GET /users/{user_id}")).toHaveLength(1);
    expect(page).toContain(`<option value="${VIDAL}" selected="">${VIDAL}</option>`);
  });
});

describe("the audit log, the size of the pages", () => {
  it.each([
    ["no preference", {}, "10"],
    ["a page size of 25", { limit: "25" }, "25"],
  ])("sends %s as the limit of its reading [WF-IHM-0060-A]", async (_name, search, limit) => {
    await journal(search);
    const call = server.clients
      .flatMap((client) => client.calls)
      .find((each) => each.route === EVENTS);
    expect(Object.fromEntries(call?.query ?? []).limit).toBe(limit);
  });

  it("reads the page size kept by the account when the address asks none [WF-IHM-0060-A]", async () => {
    kept.grids = { audit_log: { page_size: 25 } };
    await journal({});
    const call = server.clients
      .flatMap((client) => client.calls)
      .find((each) => each.route === EVENTS);
    expect(Object.fromEntries(call?.query ?? []).limit).toBe("25");
  });
});
