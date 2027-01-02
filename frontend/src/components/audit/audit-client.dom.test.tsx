// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The client of the contract in the journal of audit (FBS-1.5, WF-SEC-0030, US-5310): its column,
 * its sort and its filter, apart from the rest of the screen (`audit.dom.test.tsx`).
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { ROW_REM } from "@/components/grid/grid-floor";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

import { readAuditFilters } from "./audit-address";
import { type AuditEvent, auditReach, type AuditSort, NEWEST_FIRST } from "./audit-columns";
import { AuditFilterPanel } from "./audit-filters";
import { AuditGrid } from "./audit-grid";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/admin/audit-log",
  useSearchParams: () => new URLSearchParams(page.search),
}));

interface Journal {
  items: AuditEvent[];
  meta: components["schemas"]["PaginationMeta"];
}

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const CAMILLE = "01926f3a-7c00-7000-8000-000000000301";
const byClient = example("audit_events_by_client") as Journal;
const facets = example("audit_facets_clients") as components["schemas"]["AuditFacets"];
const permissions = (example("me") as components["schemas"]["UserSelf"]).permissions;

/** The grid of the journal of the clients and its filters, in French, as the address asks. */
function journal({
  shown = byClient,
  clients = facets.clients,
  sort = NEWEST_FIRST,
}: {
  shown?: Journal;
  clients?: readonly string[];
  sort?: { column: AuditSort; order: "asc" | "desc" };
} = {}): ReactNode {
  const filters = readAuditFilters(new URLSearchParams(page.search));
  const names = {
    users: facets.actors.map((actor) => ({ id: actor.user_id, name: actor.display_name })),
    clients,
    projects: facets.projects.map(({ project_id, code, label }) => ({
      id: project_id,
      code,
      label,
    })),
    named: { user: undefined, project: undefined, object: undefined },
  };
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <AuditGrid
          events={shown.items}
          page={shown.meta}
          query={{ sort, search: undefined, size: undefined }}
          preferences={{ filters_open: true }}
          reach={auditReach(permissions)}
          filters={filters}
          names={names}
          panel={<AuditFilterPanel filters={filters} {...names} />}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

const grid = () => screen.getByRole("grid", { name: "Journal d’audit" });
const lastAddress = (): unknown => router.push.mock.calls.at(-1)?.[0];
const list = () => screen.getByRole("combobox", { name: "Client" });
const options = () =>
  within(list())
    .getAllByRole("option")
    .map((option) => option.textContent);

beforeEach(() => {
  // A window of two rows, which each gesture renders anew (EP-02/L46).
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(2 * ROW_REM * 16);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  page.search = "";
});

afterEach(() => {
  vi.restoreAllMocks();
  router.push.mockClear();
});

describe("the column of the clients", () => {
  it("gives the identifier each inscription keeps, and leaves the cell empty where it carries none, never a client supposed [WF-SEC-0030-A] [US-5310]", () => {
    const [kept] = byClient.items;
    if (kept === undefined) {
      throw new Error("the journal of the clients holds an inscription");
    }
    const none: AuditEvent = {
      ...kept,
      audit_event_id: "01926f3a-7c00-7000-8000-000700000097",
      client: null,
    };
    render(journal({ shown: { ...byClient, items: [kept, none] } }));
    const at = within(grid())
      .getAllByRole("columnheader")
      .findIndex((cell) => cell.textContent === "Client");
    const cells = within(grid())
      .getAllByRole("row")
      .slice(1, 3)
      .map((row) => row.children.item(at)?.textContent);
    expect(cells).toEqual(["assistant-planning", ""]);
  });

  it.each([
    ["asc", "ascending", "desc"],
    ["desc", "descending", "asc"],
  ] as const)(
    "asks the server for the clients the other way, their sort %s [WF-IHM-0060-A] [US-5310] #7782",
    async (order, shown, asked) => {
      page.search = `sort_by=client&sort_order=${order}`;
      render(journal({ sort: { column: "client", order } }));
      const header = within(grid()).getByRole("columnheader", { name: "Client" });
      expect(header).toHaveAttribute("aria-sort", shown);
      await userEvent.click(within(header).getByRole("button"));
      expect(lastAddress()).toBe(`/admin/audit-log?sort_by=client&sort_order=${asked}`);
    },
  );
});

describe("the filter by client", () => {
  it("offers the clients the whole journal carries, and keeps the other filters, back to the first page [WF-SEC-0030-A] [US-5310]", async () => {
    page.search = `user_id=${CAMILLE}&actions=import_apply&project_id=${PROJECT}&offset=50`;
    render(journal());
    expect(options()).toEqual([
      "Tous les clients",
      "assistant-planning",
      "suivi-engagements",
      "waterfall-front",
    ]);
    await userEvent.selectOptions(list(), "suivi-engagements");
    expect(lastAddress()).toBe(
      `/admin/audit-log?user_id=${CAMILLE}&actions=import_apply&project_id=${PROJECT}&client=suivi-engagements`,
    );
  });

  it("is told by a chip, which a cross lifts, the other filters and the sort kept [WF-SEC-0030-A] [US-5310]", async () => {
    page.search = "sort_by=client&offset=50&actions=import_apply&client=suivi-engagements";
    render(journal());
    await userEvent.click(
      screen.getByRole("button", { name: /^Retirer le filtre Client\s: suivi-engagements$/ }),
    );
    expect(lastAddress()).toBe("/admin/audit-log?sort_by=client&actions=import_apply");
  });

  it("keeps a client no choice offers chosen by its identifier, to be cleared [WF-SEC-0030-A] [US-5310]", async () => {
    page.search = "client=outil-retire&offset=50";
    render(journal());
    expect(list()).toHaveValue("outil-retire");
    await userEvent.selectOptions(list(), "");
    expect(lastAddress()).toBe("/admin/audit-log");
  });

  it("is not offered when the journal carries no client and none is chosen [US-5310]", () => {
    render(journal({ clients: [] }));
    expect(screen.queryByRole("combobox", { name: "Client" })).toBeNull();
  });

  it("offers no client the query cannot name, its identifier holding a comma [US-5310]", () => {
    render(journal({ clients: ["outil,ancien", "waterfall-front"] }));
    expect(options()).toEqual(["Tous les clients", "waterfall-front"]);
  });
});
